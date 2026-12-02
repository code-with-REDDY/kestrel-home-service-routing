from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, f1_score

from routing_model import (
    REVIEW_MARGIN,
    TEXT_FIELDS,
    canonicalize_label,
    load_team_metadata,
    policy_conflict,
)
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC


ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KESTREL_DATA_DIR", ROOT / "data"))
VALIDATION_START = "2026-04-01"


def main() -> None:
    canonical_teams, aliases, _ = load_team_metadata(DATA_DIR / "teams.csv")
    all_rows = pd.read_csv(DATA_DIR / "train.csv")
    crm = all_rows.loc[all_rows["source"].eq("crm")].copy()
    crm["created_at_ist"] = pd.to_datetime(crm["created_at_ist"])
    boundary = pd.Timestamp(VALIDATION_START)
    fitting = crm.loc[crm["created_at_ist"] < boundary].copy()
    validation = crm.loc[crm["created_at_ist"] >= boundary]
    if fitting.empty or validation.empty:
        raise ValueError("Chronological CRM validation split is empty.")

    fitting["target"] = fitting["team_label"].map(
        lambda label: canonicalize_label(str(label), aliases)
    )
    validation_targets = validation["team_label"].map(
        lambda label: canonicalize_label(str(label), aliases)
    )
    variants = [
        ("Word n-grams, message only", ["request_text"], "word", (1, 2), 1),
        ("Character n-grams, message only", ["request_text"], "char", (2, 5), 2),
        ("Word n-grams, plus metadata", list(TEXT_FIELDS), "word", (1, 2), 1),
        ("Character n-grams, plus metadata", list(TEXT_FIELDS), "char", (2, 5), 2),
    ]
    variant_results = []
    model = None
    for name, fields, analyzer, ngram_range, min_df in variants:
        x_fit = fitting[fields].fillna("").astype(str).agg(" ".join, axis=1)
        x_validation = validation[fields].fillna("").astype(str).agg(" ".join, axis=1)
        candidate = Pipeline(
            [
                (
                    "tfidf",
                    TfidfVectorizer(
                        analyzer=analyzer,
                        ngram_range=ngram_range,
                        min_df=min_df,
                        sublinear_tf=True,
                    ),
                ),
                ("classifier", LinearSVC(C=1.5)),
            ]
        ).fit(x_fit, fitting["target"])
        candidate_predictions = candidate.predict(x_validation)
        variant_results.append(
            {
                "name": name,
                "accuracy": float(accuracy_score(validation_targets, candidate_predictions)),
                "macro_f1": float(f1_score(validation_targets, candidate_predictions, average="macro")),
            }
        )
        if name == "Character n-grams, plus metadata":
            model = candidate
            predictions = candidate_predictions
    if model is None:
        raise RuntimeError("The selected evaluation model was not trained.")
    x_validation = validation[list(TEXT_FIELDS)].fillna("").astype(str).agg(" ".join, axis=1)
    decision = model.decision_function(x_validation)
    sorted_scores = pd.DataFrame(decision).apply(lambda row: sorted(row, reverse=True), axis=1)
    margins = [float(scores[0] - scores[1]) for scores in sorted_scores]
    accuracy = float(accuracy_score(validation_targets, predictions))
    macro_f1 = float(f1_score(validation_targets, predictions, average="macro"))
    report = classification_report(
        validation_targets, predictions, labels=canonical_teams, output_dict=True, zero_division=0
    )
    conflicts = [
        policy_conflict(str(predicted), str(text)) is not None
        for predicted, text in zip(predictions, validation["request_text"])
    ]
    selected = [
        margin >= REVIEW_MARGIN and not conflict
        for margin, conflict in zip(margins, conflicts)
    ]
    covered = sum(selected)
    covered_accuracy = (
        float(accuracy_score(validation_targets.iloc[selected], predictions[selected]))
        if covered
        else None
    )
    errors = pd.DataFrame(
        {"actual": validation_targets.to_numpy(), "predicted": predictions}
    )
    confusions = (
        errors.loc[errors["actual"] != errors["predicted"]]
        .value_counts()
        .head(8)
        .items()
    )
    outcomes = validation[["request_id"]].merge(
        pd.read_csv(DATA_DIR / "resolution_log.csv"), on="request_id", validate="one_to_one"
    )
    first_teams = outcomes["first_team"].map(
        lambda label: canonicalize_label(str(label), aliases)
    )
    final_teams = outcomes["final_team"].map(
        lambda label: canonicalize_label(str(label), aliases)
    )
    transfer_events = int(outcomes["transfers"].sum())
    transferred_requests = int(outcomes["transfers"].gt(0).sum())
    different_final = int(first_teams.ne(final_teams).sum())
    metrics = {
        "validation_start": VALIDATION_START,
        "validation_end": validation["created_at_ist"].max().strftime("%Y-%m-%d"),
        "train_rows": int(len(fitting)),
        "validation_rows": int(len(validation)),
        "accuracy": accuracy,
        "macro_f1": macro_f1,
        "model_comparisons": variant_results,
        "errors": int((predictions != validation_targets.to_numpy()).sum()),
        "review_margin_threshold": REVIEW_MARGIN,
        "auto_route_coverage": covered / len(validation),
        "accuracy_on_auto_route": covered_accuracy,
        "policy_conflict_rows": int(sum(conflicts)),
        "resolution_context": {
            "first_final_team_differences": different_final,
            "first_final_difference_rate": different_final / len(validation),
            "requests_with_transfers": transferred_requests,
            "requests_with_transfers_rate": transferred_requests / len(validation),
            "transfer_events": transfer_events,
            "policy_transfer_cost_rs": transfer_events * 305,
        },
        "per_team": {
            team: {
                "precision": report[team]["precision"],
                "recall": report[team]["recall"],
                "f1": report[team]["f1-score"],
                "support": int(report[team]["support"]),
            }
            for team in canonical_teams
        },
        "common_error_pairs": [
            {"actual": actual, "predicted": predicted, "count": int(count)}
            for (actual, predicted), count in confusions
        ],
    }
    (ROOT / "validation_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    lines = [
        "# Validation evidence",
        "",
        "## Protocol",
        "",
        f"- Source: {len(all_rows):,} labelled requests; CRM rows only for this check.",
        f"- Time-ordered split: fit on CRM requests before {VALIDATION_START}; validate on all CRM requests from {VALIDATION_START} onward.",
        f"- Fit rows: {len(fitting):,}; held-out rows: {len(validation):,} ({validation['created_at_ist'].min():%Y-%m-%d} to {validation['created_at_ist'].max():%Y-%m-%d}).",
        "- Target: `team_label`, normalized to the seven stable team names; this measures agreement with the bot's initial queue, not operational correctness.",
        "- Metrics: exact-match accuracy is the client's stated 90% criterion; macro-F1 checks that small queues are not hidden by the largest class.",
        "- Word-only, character-only, and metadata-augmented models were compared on the same split; the selected model uses character n-grams plus product, channel, and warranty status.",
        "",
        "## Results",
        "",
        f"- Exact-match accuracy: **{accuracy:.2%}** ({len(validation) - metrics['errors']:,}/{len(validation):,}); {metrics['errors']} mismatches.",
        f"- Macro-F1: **{macro_f1:.2%}**.",
        f"- At the review margin threshold of {REVIEW_MARGIN:.2f}, with policy conflicts also sent to review: auto-route coverage **{covered / len(validation):.2%}** and exact-match accuracy among auto-routed requests **{covered_accuracy:.2%}**; {sum(conflicts)} requests triggered the explicit fault/Billing policy guard.",
        "- Decision margins are not calibrated probabilities.",
        "",
        "## Model comparisons on this same holdout",
        "",
        "| Model input/features | Accuracy | Macro-F1 |",
        "|---|---:|---:|",
    ]
    for result in variant_results:
        lines.append(
            f"| {result['name']} | {result['accuracy']:.2%} | {result['macro_f1']:.2%} |"
        )
    lines.extend(
        [
            "",
            "## Operational context (not a model-savings estimate)",
            "",
            f"- First and final team differ on {different_final}/{len(validation)} requests ({different_final / len(validation):.2%}).",
            f"- {transferred_requests}/{len(validation)} requests have at least one transfer ({transferred_requests / len(validation):.2%}); the log records {transfer_events} transfer events.",
            f"- At the policy's ₹305 per transfer, that is ₹{transfer_events * 305:,.0f} in handling-cost proxy for this quarter, before customer-contact cost. No portion is claimed as avoidable by this model.",
            "",
        ]
    )
    lines.extend(
        [
            "## Per-team results",
            "",
            "| Team | Precision | Recall | F1 | Held-out rows |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for team in canonical_teams:
        values = report[team]
        lines.append(
            f"| {team} | {values['precision']:.2%} | {values['recall']:.2%} | {values['f1-score']:.2%} | {int(values['support'])} |"
        )
    lines.extend(["", "## Most common error pairs", "", "| Actual bot queue | Predicted queue | Count |", "|---|---|---:|"])
    for item in metrics["common_error_pairs"]:
        lines.append(f"| {item['actual']} | {item['predicted']} | {item['count']} |")
    lines.extend(
        [
            "",
            "## Known limitations",
            "",
            "- This is one recent, contiguous validation period from the same CRM label process, not a randomized sample or an independent operational audit.",
            "- The benchmark target is the vendor bot's first team. In the recent validation period, the resolution log shows the final team differed from the initial team for about one request in four. Therefore this score does not establish fewer transfers, lower costs, or safe autonomous routing.",
            "- Validation is for requests through June 2026; the unlabelled set runs July-September 2026. A future change in policy, labels, or request mix can reduce accuracy.",
            "- The training data is internal operational data and must not be uploaded to a public repository.",
            "",
        ]
    )
    (ROOT / "validation_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Accuracy {accuracy:.4%}; macro-F1 {macro_f1:.4%}; errors {metrics['errors']}/{len(validation)}")


if __name__ == "__main__":
    main()
