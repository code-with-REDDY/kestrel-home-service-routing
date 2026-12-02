from __future__ import annotations

import json
import logging
import os
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from routing_model import canonicalize_label, predict_record, train_router


ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KESTREL_DATA_DIR", ROOT / "data"))
logger = logging.getLogger("kestrel.routing")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


class ServiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str | None = None
    created_at_ist: str | None = None
    channel: str | None = None
    product_family: str | None = None
    warranty_status: str | None = None
    request_text: str = Field(min_length=1, max_length=3000)
    source: str | None = None

    @field_validator("request_text")
    @classmethod
    def request_text_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("request_text cannot be blank")
        return value


def create_app() -> FastAPI:
    api = FastAPI(
        title="Kestrel Service Routing API",
        description="Local service-request classification and review recommendations.",
        version="1.0.0",
    )
    model, teams, aliases, handles = train_router(
        DATA_DIR / "train.csv", DATA_DIR / "teams.csv"
    )
    api.state.router = (model, teams, aliases, handles)
    training = pd.read_csv(DATA_DIR / "train.csv")
    training_counts = Counter(
        canonicalize_label(str(label), aliases)
        for label in training.loc[training["source"].eq("crm"), "team_label"]
    )
    api.state.training_counts = dict(training_counts)

    @api.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(part) for part in error["loc"][1:]),
                "message": error["msg"],
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"error": "Invalid service request.", "details": details},
        )

    @api.middleware("http")
    async def log_request(request: Request, call_next: Any):
        response = await call_next(request)
        if request.url.path in {"/health", "/metrics", "/predict"}:
            logger.info(
                "method=%s path=%s status=%s",
                request.method,
                request.url.path,
                response.status_code,
            )
        return response

    @api.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "model_loaded": api.state.router is not None,
            "model": "TF-IDF character n-grams + LinearSVC",
        }

    @api.get("/metrics")
    def metrics() -> dict[str, Any]:
        metrics_path = ROOT / "validation_metrics.json"
        try:
            validation = json.loads(metrics_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            logger.error("Validation metrics file is missing: %s", metrics_path)
            return JSONResponse(
                status_code=503,
                content={"error": "Run `python evaluate.py` to generate dashboard metrics."},
            )

        validation_rows = validation["validation_rows"]
        coverage = validation["auto_route_coverage"]
        automatic = round(validation_rows * coverage)
        return {
            "training_requests": sum(api.state.training_counts.values()),
            "validation_requests": validation_rows,
            "validation_accuracy": validation["accuracy"],
            "validation_macro_f1": validation["macro_f1"],
            "auto_route_coverage": coverage,
            "auto_route_count_estimate": automatic,
            "human_review_count_estimate": validation_rows - automatic,
            "teams": [
                {"team": team, "count": count}
                for team, count in sorted(
                    api.state.training_counts.items(), key=lambda item: item[1], reverse=True
                )
            ],
            "transfer_context": validation["resolution_context"],
            "annual_bot_license_rs": 320000,
            "metrics_scope": "Historical validation only; not live production traffic.",
        }

    @api.post("/predict")
    def predict(record: ServiceRequest) -> dict[str, Any]:
        model, _, aliases, handles = api.state.router
        result = predict_record(
            model, record.model_dump(exclude_none=True), aliases, handles
        )
        logger.info(
            "request_id=%s predicted_team=%s review=%s",
            record.request_id or "not_provided",
            result["team"],
            result["review_recommended"],
        )
        return result

    return api


app = create_app()
