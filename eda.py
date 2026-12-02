from __future__ import annotations

import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from routing_model import canonicalize_label, load_team_metadata


ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KESTREL_DATA_DIR", ROOT / "data"))
REPORT_DIR = ROOT / "reports"
FIGURE_DIR = REPORT_DIR / "figures"


def markdown_table(series: pd.Series, heading: str) -> list[str]:
    lines = [f"### {heading}", "", "| Value | Rows |", "|---|---:|"]
    lines.extend(f"| {key} | {value:,} |" for key, value in series.items())
    return lines + [""]


def main() -> None:
    REPORT_DIR.mkdir(exist_ok=True)
    FIGURE_DIR.mkdir(exist_ok=True)
    teams, aliases, _ = load_team_metadata(DATA_DIR / "teams.csv")
    train = pd.read_csv(DATA_DIR / "train.csv")
    test = pd.read_csv(DATA_DIR / "test_unlabelled.csv")
    resolution = pd.read_csv(DATA_DIR / "resolution_log.csv")

    train["canonical_team"] = train["team_label"].map(
        lambda value: canonicalize_label(str(value), aliases)
    )
    train["month"] = pd.to_datetime(train["created_at_ist"]).dt.to_period("M").astype(str)
    test_dates = pd.to_datetime(test["created_at_ist"])
    text_lengths = train["request_text"].fillna("").str.len()
    exact_duplicates = int(train.duplicated().sum())
    repeated_text_rows = int(train["request_text"].duplicated(keep=False).sum())
    duplicate_ids = int(train["request_id"].duplicated().sum())
    missing = train.isna().sum()
    crm = train.loc[train["source"].eq("crm")]
    crm_resolutions = crm[["request_id"]].merge(
        resolution, on="request_id", validate="one_to_one"
    )
    first = crm_resolutions["first_team"].map(
        lambda value: canonicalize_label(str(value), aliases)
    )
    final = crm_resolutions["final_team"].map(
        lambda value: canonicalize_label(str(value), aliases)
    )
    crm_recent = crm.loc[crm["created_at_ist"].ge("2026-04-01")]
    recent_ids = set(crm_recent["request_id"])
    recent_resolutions = crm_resolutions.loc[
        crm_resolutions["request_id"].isin(recent_ids)
    ]
    recent_first = recent_resolutions["first_team"].map(
        lambda value: canonicalize_label(str(value), aliases)
    )
    recent_final = recent_resolutions["final_team"].map(
        lambda value: canonicalize_label(str(value), aliases)
    )

    team_counts = train["canonical_team"].value_counts().reindex(teams, fill_value=0)
    fig, axis = plt.subplots(figsize=(10, 5.2))
    team_counts.sort_values().plot.barh(ax=axis, color="#3472df")
    axis.set_title("Initial bot labels by stable team")
    axis.set_xlabel("Training requests")
    axis.set_ylabel("")
    axis.grid(axis="x", alpha=0.2)
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "team_distribution.png", dpi=150)
    plt.close(fig)

    monthly = train.pivot_table(
        index="month", columns="canonical_team", values="request_id", aggfunc="count", fill_value=0
    ).reindex(columns=teams, fill_value=0)
    fig, axis = plt.subplots(figsize=(11, 5.6))
    monthly.plot(ax=axis, linewidth=1.7)
    axis.set_title("Monthly initial queue volume")
    axis.set_xlabel("Request month (IST)")
    axis.set_ylabel("Requests")
    axis.tick_params(axis="x", rotation=45)
    axis.grid(alpha=0.2)
    axis.legend(title="Team", fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "monthly_queue_volume.png", dpi=150)
    plt.close(fig)

    channel_counts = train["channel"].value_counts()
    product_counts = train["product_family"].value_counts()
    warranty_counts = train["warranty_status"].value_counts()
    source_counts = train["source"].value_counts()
    missing_nonzero = missing[missing.gt(0)]
    lines = [
        "# Exploratory data analysis",
        "",
        "## Dataset shape and quality",
        "",
        f"- Labelled requests: **{len(train):,}**; unlabelled requests: **{len(test):,}**; resolution rows: **{len(resolution):,}**.",
        f"- Labelled date range: {train['created_at_ist'].min()} to {train['created_at_ist'].max()} IST; test date range: {test_dates.min()} to {test_dates.max()} IST.",
        f"- Exact duplicate training rows: **{exact_duplicates}**; duplicate request IDs: **{duplicate_ids}**; rows with repeated request text: **{repeated_text_rows:,}** (repeated template wording is retained).",
        f"- Median request-text length: **{text_lengths.median():.0f} characters**; 95th percentile: **{text_lengths.quantile(.95):.0f} characters**.",
        f"- Training missing values: **none**." if missing_nonzero.empty else f"- Training missing values: {missing_nonzero.to_dict()}.",
        "- Resolution log joins one-to-one to all training request IDs; it contains the initial team, final team, transfer count, and close time.",
        "",
        "## Routing labels and input mix",
        "",
        "Two renamed teams are mapped to their stable names: Installs & Demo → Installations and Filters & Consumables → Consumables. The target is the vendor bot's initial queue (`team_label`), not the final closing team.",
        "",
        "![Training label counts](figures/team_distribution.png)",
        "",
        "![Monthly queue volume](figures/monthly_queue_volume.png)",
        "",
    ]
    lines.extend(markdown_table(team_counts, "Initial queue by canonical team"))
    lines.extend(markdown_table(channel_counts, "Channel"))
    lines.extend(markdown_table(product_counts, "Product family"))
    lines.extend(markdown_table(warranty_counts, "Warranty status"))
    lines.extend(markdown_table(source_counts, "Source system"))
    lines.extend(
        [
            "## Operational and leakage notes",
            "",
            f"- In CRM rows from April–June 2026, first and final teams differ for **{int(recent_first.ne(recent_final).sum()):,}/{len(recent_resolutions):,} ({recent_first.ne(recent_final).mean():.2%})** requests. This outcome is reported as operational context only, not treated as the target.",
            f"- In that same recent group, **{int(recent_resolutions['transfers'].gt(0).sum()):,}/{len(recent_resolutions):,} ({recent_resolutions['transfers'].gt(0).mean():.2%})** requests have at least one recorded transfer.",
            "- Request IDs, timestamps, source system, and resolution outcomes are excluded from model features. Request IDs and dates are strongly tied to export order; source and resolution fields would not be available in the same form at new-request intake.",
            "- The test set contains CRM records from July–September 2026; validation therefore uses a chronological CRM holdout rather than a random split. Legacy Zoho records are not used to fit the production classifier due to the documented text and event-time migration issues.",
            "- Repeated message text is common (likely recurring templates); exact row and request-ID duplicates are not observed. Deduplicating text would discard legitimate repeated requests and distort the routing distribution.",
            "- Billing is appropriate only when the payment itself is the problem. A mention of payment alone is not sufficient. Consumables cover replacement parts, not product faults. The model exposes policy conflicts for human review rather than silently overriding its learned label.",
            "- The transfer cost proxy and all source data are internal. Operations Policy v4.1 prohibits public sharing of customer/operational records; generated reports and predictions stay local.",
            "",
        ]
    )
    (REPORT_DIR / "eda_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(
        f"EDA written: {len(train)} train, {len(test)} test, "
        f"{exact_duplicates} exact duplicates, {repeated_text_rows} repeated-text rows."
    )


if __name__ == "__main__":
    main()
