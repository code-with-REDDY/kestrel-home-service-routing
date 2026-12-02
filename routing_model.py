from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC


REVIEW_MARGIN = 0.35
STANDARD_MARGIN = 0.75
TEXT_FIELDS = ("request_text", "product_family", "channel", "warranty_status")

CUE_PATTERNS = {
    "Billing": (
        r"\binvoice\b",
        r"\bgst\b",
        r"\bdouble charge(?:d)?\b",
        r"\brefund\b",
        r"\bemi conversion\b",
        r"\bcoupon\b",
    ),
    "Consumables": (
        r"\bfilters?\b",
        r"\bcandles?\b",
        r"\bmembranes?\b",
        r"\bjars?\b",
        r"\bbrush(?:es)?\b",
        r"\bblades?\b",
        r"\bamc\b",
    ),
    "Installations": (
        r"\binstall(?:ation|er|ing)?\b",
        r"\bdemo(?:nstration)?\b",
        r"\bwall[- ]mount(?:ing)?\b",
    ),
    "Product Advice": (
        r"\bhow to\b",
        r"\bhow do i\b",
        r"\bhow can i\b",
        r"\busage\b",
        r"\bclean(?:ing)?\b",
        r"\binstructions?\b",
    ),
    "Repairs": (
        r"\bleak(?:ing)?\b",
        r"\bbroken\b",
        r"\bnot working\b",
        r"\bnot work\b",
        r"\bfault\b",
        r"\berror\b",
        r"\bnoise\b",
        r"\bblank\b",
        r"\bstopped\b",
    ),
    "Returns & Replacement": (
        r"\bdamaged\b",
        r"\bwrong\b",
        r"\bmissing\b",
        r"\bincomplete\b",
        r"\breturn\b",
        r"\bexchange\b",
        r"\bdelivery\b",
    ),
    "Warranty Claims": (
        r"\bwarranty\b",
        r"\bshield\b",
        r"\bclaim\b",
        r"\bcoverage\b",
        r"\bregister(?:ation)?\b",
    ),
}

BILLING_CUES = re.compile(
    r"\b(invoice|gst|double charge(?:d)?|refund|emi conversion|coupon)\b",
    re.IGNORECASE,
)


def canonicalize_label(label: str, aliases: dict[str, str]) -> str:
    """Map dated team names back to the seven stable team identifiers."""
    return aliases.get(label, label)


def load_team_metadata(teams_path: str | Path) -> tuple[list[str], dict[str, str], dict[str, str]]:
    teams = pd.read_csv(teams_path).fillna("")
    canonical_teams = teams["team"].astype(str).tolist()
    aliases: dict[str, str] = {}
    handles: dict[str, str] = {}
    for row in teams.to_dict(orient="records"):
        canonical = str(row["team"])
        aliases[canonical] = canonical
        renamed = str(row.get("renamed_to", "")).strip()
        if renamed:
            aliases[renamed.split(" (from ", 1)[0]] = canonical
        handles[canonical] = str(row["handles"])
    return canonical_teams, aliases, handles


def model_text(record: dict[str, Any]) -> str:
    return " ".join(str(record.get(field, "") or "") for field in TEXT_FIELDS)


def make_router_model() -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    analyzer="char",
                    ngram_range=(2, 5),
                    min_df=2,
                    sublinear_tf=True,
                ),
            ),
            ("classifier", LinearSVC(C=1.5)),
        ]
    )


def train_router(
    train_path: str | Path, teams_path: str | Path
) -> tuple[Pipeline, list[str], dict[str, str], dict[str, str]]:
    canonical_teams, aliases, handles = load_team_metadata(teams_path)
    training = pd.read_csv(train_path)
    training = training.loc[training["source"].eq("crm")].copy()
    if training.empty:
        raise ValueError("No CRM training requests were found.")

    training["target"] = training["team_label"].map(
        lambda label: canonicalize_label(str(label), aliases)
    )
    unexpected = sorted(set(training["target"]) - set(canonical_teams))
    if unexpected:
        raise ValueError(f"Training labels are not in teams.csv: {unexpected}")

    texts = training[list(TEXT_FIELDS)].fillna("").astype(str).agg(" ".join, axis=1)
    model = make_router_model()
    model.fit(texts, training["target"])
    return model, canonical_teams, aliases, handles


def _request_cues(team: str, text: str) -> list[str]:
    cues = []
    for pattern in CUE_PATTERNS.get(team, ()):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            cue = match.group(0).strip()
            if cue.lower() not in {item.lower() for item in cues}:
                cues.append(cue)
        if len(cues) == 2:
            break
    return cues


def policy_conflict(team: str, request_text: str) -> str | None:
    if team != "Repairs" and _request_cues("Repairs", request_text):
        return "Repairs"
    if (
        team == "Billing"
        and re.search(r"\bpaid\b", request_text, re.IGNORECASE)
        and not BILLING_CUES.search(request_text)
    ):
        return "Billing"
    return None


def predict_record(
    model: Pipeline,
    record: dict[str, Any],
    aliases: dict[str, str],
    handles: dict[str, str],
) -> dict[str, Any]:
    text = model_text(record)
    decision = model.decision_function([text])[0]
    ordered = sorted(
        zip(model.named_steps["classifier"].classes_, decision),
        key=lambda item: float(item[1]),
        reverse=True,
    )
    team = canonicalize_label(str(model.predict([text])[0]), aliases)
    margin = float(ordered[0][1] - ordered[1][1])
    request_text = str(record.get("request_text", ""))
    conflict = policy_conflict(team, request_text)
    review = margin < REVIEW_MARGIN or conflict is not None
    tier = "review" if review else ("standard" if margin < STANDARD_MARGIN else "high")

    reasons = [
        {
            "type": "team_responsibility",
            "text": f"{team} handles {handles[team]}",
        }
    ]
    cues = _request_cues("Repairs", request_text) or _request_cues(team, request_text)
    if cues:
        reasons.append(
            {
                "type": "request_cue",
                "text": "The message mentions "
                + " and ".join(f'"{cue}"' for cue in cues)
                + ("; this is a product-fault signal." if _request_cues("Repairs", request_text) else "."),
            }
        )
    else:
        reasons.append(
            {
                "type": "model_match",
                "text": "The wording and request details match historical CRM requests routed to this team.",
            }
        )

    if conflict == "Repairs":
        reasons.append(
            {
                "type": "policy_conflict",
                "text": "Operations policy routes product faults to Repairs, but the historical-label model chose a different queue. Review before routing.",
            }
        )
    elif conflict == "Billing":
        reasons.append(
            {
                "type": "policy_caution",
                "text": "The message mentions payment but no invoice, charge, refund, EMI-conversion, or coupon issue is explicit; confirm before routing to Billing.",
            }
        )

    return {
        "request_id": record.get("request_id"),
        "team": team,
        "confidence": {
            "tier": tier,
            "decision_margin": round(margin, 4),
            "interpretation": "Relative LinearSVC margin, not a probability.",
        },
        "review_recommended": review,
        "reasons": reasons,
    }
