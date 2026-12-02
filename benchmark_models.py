from __future__ import annotations

import os
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    f1_score,
)
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from routing_model import (
    TEXT_FIELDS,
    canonicalize_label,
    load_team_metadata,
    make_router_model,
)


ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KESTREL_DATA_DIR", ROOT / "data"))
REPORT_DIR = ROOT / "reports"
VALIDATION_START = "2026-04-01"
HYBRID_FIELDS = ["product_family", "channel", "warranty_status"]


def main() -> None:
    REPORT_DIR.mkdir(exist_ok=True)
    teams, aliases, _ = load_team_metadata(DATA_DIR / "teams.csv")
    rows = pd.read_csv(DATA_DIR / "train.csv")
    crm = rows.loc[rows["source"].eq("crm")].copy()
    crm["created_at_ist"] = pd.to_datetime(crm["created_at_ist"])
    fitting = crm.loc[crm["created_at_ist"] < VALIDATION_START].copy()
    validation = crm.loc[crm["created_at_ist"] >= VALIDATION_START].copy()
    fitting["target"] = fitting["team_label"].map(
        lambda label: canonicalize_label(str(label), aliases)
    )
    actual = validation["team_label"].map(
        lambda label: canonicalize_label(str(label), aliases)
    )

    word_vectorizer = TfidfVectorizer(
        analyzer="word", ngram_range=(1, 2), min_df=1, sublinear_tf=True
    )
    models = [
        (
            "Word TF-IDF + Logistic Regression",
            Pipeline(
                [
                    ("tfidf", word_vectorizer),
                    ("classifier", LogisticRegression(C=4, max_iter=1200)),
                ]
            ),
            fitting["request_text"].fillna(""),
            validation["request_text"].fillna(""),
        ),
        (
            "Word TF-IDF + Multinomial Naive Bayes",
            Pipeline(
                [
                    (
                        "tfidf",
                        TfidfVectorizer(
                            analyzer="word",
                            ngram_range=(1, 2),
                            min_df=1,
                            sublinear_tf=True,
                        ),
                    ),
                    ("classifier", MultinomialNB(alpha=0.25)),
                ]
            ),
            fitting["request_text"].fillna(""),
            validation["request_text"].fillna(""),
        ),
        (
            "Hybrid char TF-IDF + metadata + Logistic Regression",
            Pipeline(
                [
                    (
                        "features",
                        ColumnTransformer(
                            [
                                (
                                    "message",
                                    TfidfVectorizer(
                                        analyzer="char",
                                        ngram_range=(2, 5),
                                        min_df=2,
                                        sublinear_tf=True,
                                    ),
                                    "request_text",
                                ),
                                (
                                    "context",
                                    OneHotEncoder(handle_unknown="ignore"),
                                    HYBRID_FIELDS,
                                ),
                            ],
                            remainder="drop",
                        ),
                    ),
                    ("classifier", LogisticRegression(C=3, max_iter=1200)),
                ]
            ),
            fitting,
            validation,
        ),
        (
            "Selected char TF-IDF + metadata + LinearSVC",
            make_router_model(),
            fitting[list(TEXT_FIELDS)].fillna("").astype(str).agg(" ".join, axis=1),
            validation[list(TEXT_FIELDS)].fillna("").astype(str).agg(" ".join, axis=1),
        ),
    ]

    results = []
    selected_actual = None
    selected_predictions = None
    for name, model, x_fit, x_validation in models:
        model.fit(x_fit, fitting["target"])
        predicted = model.predict(x_validation)
        results.append(
            {
                "model": name,
                "accuracy": float(accuracy_score(actual, predicted)),
                "macro_f1": float(f1_score(actual, predicted, average="macro")),
                "weighted_f1": float(f1_score(actual, predicted, average="weighted")),
            }
        )
        if name.startswith("Selected"):
            selected_actual = actual
            selected_predictions = predicted

    if selected_predictions is None or selected_actual is None:
        raise RuntimeError("The selected model benchmark did not run.")

    pd.DataFrame(results).to_csv(REPORT_DIR / "model_comparison.csv", index=False)
    report = classification_report(
        selected_actual,
        selected_predictions,
        labels=teams,
        output_dict=True,
        zero_division=0,
    )
    matrix_path = REPORT_DIR / "confusion_matrix.png"
    fig, axis = plt.subplots(figsize=(9, 8))
    ConfusionMatrixDisplay.from_predictions(
        selected_actual,
        selected_predictions,
        labels=teams,
        xticks_rotation=45,
        cmap="Blues",
        values_format="d",
        ax=axis,
        colorbar=False,
    )
    axis.set_title("Selected model — chronological holdout confusion matrix")
    fig.tight_layout()
    fig.savefig(matrix_path, dpi=160)
    plt.close(fig)

    errors = validation.copy()
    errors["actual"] = selected_actual.to_numpy()
    errors["predicted"] = selected_predictions
    errors = errors.loc[errors["actual"].ne(errors["predicted"])].copy()
    examples = []
    for _, row in errors.head(12).iterrows():
        snippet = str(row["request_text"])
        snippet = re.sub(r"\b(?:SR\d+|KO\d{4,})\b", "[reference]", snippet, flags=re.I)
        snippet = re.sub(r"\s+", " ", snippet).strip()
        examples.append(
            {
                "actual": row["actual"],
                "predicted": row["predicted"],
                "text": snippet[:180],
            }
        )

    lines = [
        "# Model comparison and error analysis",
        "",
        "## Validation protocol",
        "",
        f"- Fit: CRM requests before {VALIDATION_START} (n={len(fitting):,}).",
        f"- Holdout: CRM requests from {VALIDATION_START} onward (n={len(validation):,}, through {validation['created_at_ist'].max():%Y-%m-%d}).",
        "- Target is the initial bot queue, normalized to the seven stable team names.",
        "- All model preprocessing is fitted on the earlier partition only. No request ID, timestamp, source, resolution outcome, or final team is a feature.",
        "- Exact-match accuracy reflects the client's label-agreement criterion. Macro-F1 and weighted-F1 provide class-aware context; they do not establish true routing quality.",
        "",
        "## Candidate models",
        "",
        "| Model | Accuracy | Macro-F1 | Weighted-F1 |",
        "|---|---:|---:|---:|",
    ]
    for item in results:
        lines.append(
            f"| {item['model']} | {item['accuracy']:.2%} | {item['macro_f1']:.2%} | {item['weighted_f1']:.2%} |"
        )
    lines.extend(
        [
            "",
            "The selected model is character TF-IDF (2–5 grams) plus product/channel/warranty context with LinearSVC. It is local, compact, and avoids a paid API. The structured hybrid is a distinct Logistic Regression baseline. No class weighting was needed for the observed support sizes; per-team results are shown below.",
            "",
            f"![Confusion matrix](confusion_matrix.png)",
            "",
            "## Selected model per-team metrics",
            "",
            "| Team | Precision | Recall | F1 | Support |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for team in teams:
        item = report[team]
        lines.append(
            f"| {team} | {item['precision']:.2%} | {item['recall']:.2%} | {item['f1-score']:.2%} | {int(item['support'])} |"
        )
    lines.extend(["", "## Example holdout errors", ""])
    for index, item in enumerate(examples, start=1):
        lines.append(
            f"{index}. **Actual:** {item['actual']} → **predicted:** {item['predicted']}. “{item['text']}”"
        )
    lines.extend(
        [
            "",
            "Common error themes are overlapping repair/consumable/warranty language and cases where the same product terms appear in different intents. Several false routes can still carry a high historical-label score because the model is trained to imitate initial queue labels. The API therefore flags clear policy conflicts and low decision margins for review.",
            "",
            "The held-out final-team/transfer analysis is reported separately in `../validation_report.md`. No hidden test labels are available, and no hidden score is claimed.",
            "",
        ]
    )
    (REPORT_DIR / "model_evaluation.md").write_text("\n".join(lines), encoding="utf-8")
    print(
        "Model comparison written; selected holdout accuracy "
        f"{results[-1]['accuracy']:.4%}; examples={len(examples)}."
    )


if __name__ == "__main__":
    main()
