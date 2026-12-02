from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from auth_store import AuthStore, SESSION_LIFETIME
from routing_model import canonicalize_label, predict_record, train_router


ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KESTREL_DATA_DIR", ROOT / "data"))
AUTH_DB_PATH = Path(
    os.environ.get("KESTREL_AUTH_DB", ROOT / "instance" / "users.sqlite3")
)
SESSION_COOKIE = "kestrel_session"
SESSION_COOKIE_SECURE = os.environ.get("KESTREL_AUTH_COOKIE_SECURE", "").lower() in {
    "1",
    "true",
    "yes",
}
EMAIL_PATTERN = re.compile(r"^[^@\s]{1,64}@[^@\s.]+(?:\.[^@\s.]+)+$")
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


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("display_name")
    @classmethod
    def display_name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("display_name cannot be blank")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("Enter a valid email address.")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("Enter a valid email address.")
        return value


def create_app() -> FastAPI:
    api = FastAPI(
        title="Kestrel Service Routing API",
        description="Local user authentication and service-request routing.",
        version="1.0.0",
    )
    api.state.auth_store = AuthStore(AUTH_DB_PATH)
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
            content={
                "error": (
                    "Invalid service request."
                    if request.url.path == "/predict"
                    else "Invalid account request."
                ),
                "details": details,
            },
        )

    def require_user(request: Request) -> dict[str, int | str]:
        token = request.cookies.get(SESSION_COOKIE)
        user = api.state.auth_store.get_user_for_session(token) if token else None
        if user is None:
            raise HTTPException(status_code=401, detail="Please sign in to continue.")
        return user

    def set_session_cookie(response: Response, token: str) -> None:
        response.set_cookie(
            key=SESSION_COOKIE,
            value=token,
            max_age=int(SESSION_LIFETIME.total_seconds()),
            httponly=True,
            secure=SESSION_COOKIE_SECURE,
            samesite="strict",
            path="/",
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

    @api.post("/auth/signup", status_code=201)
    def signup(record: SignupRequest, response: Response) -> dict[str, Any]:
        try:
            user = api.state.auth_store.create_user(
                record.email, record.display_name, record.password
            )
        except sqlite3.IntegrityError as exc:
            if "users.email" in str(exc):
                raise HTTPException(
                    status_code=409, detail="An account with this email already exists."
                ) from exc
            raise

        token = api.state.auth_store.create_session(int(user["id"]))
        set_session_cookie(response, token)
        return {"user": user}

    @api.post("/auth/login")
    def login(record: LoginRequest, response: Response) -> dict[str, Any]:
        user = api.state.auth_store.authenticate_password(record.email, record.password)
        if user is None:
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        token = api.state.auth_store.create_session(int(user["id"]))
        set_session_cookie(response, token)
        return {"user": user}

    @api.post("/auth/logout")
    def logout(request: Request, response: Response) -> dict[str, bool]:
        token = request.cookies.get(SESSION_COOKIE)
        if token:
            api.state.auth_store.revoke_session(token)
        response.delete_cookie(
            key=SESSION_COOKIE,
            path="/",
            httponly=True,
            secure=SESSION_COOKIE_SECURE,
            samesite="strict",
        )
        return {"ok": True}

    @api.get("/auth/me")
    def current_user(user: dict[str, int | str] = Depends(require_user)) -> dict[str, Any]:
        return {"user": user}

    @api.get("/metrics")
    def metrics(
        _: dict[str, int | str] = Depends(require_user),
    ) -> dict[str, Any]:
        metrics_path = ROOT / "validation_metrics.json"
        try:
            validation = json.loads(metrics_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            logger.error("Validation metrics file is missing: %s", metrics_path)
            return JSONResponse(
                status_code=503,
                content={
                    "error": (
                        "Run `python evaluate.py` to generate dashboard metrics."
                    )
                },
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
    def predict(
        record: ServiceRequest,
        _: dict[str, int | str] = Depends(require_user),
    ) -> dict[str, Any]:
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
