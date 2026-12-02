import sqlite3
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import app
from auth_store import AuthStore
from routing_model import (
    load_team_metadata,
    policy_conflict,
    predict_record,
    train_router,
)


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_store(tmp_path):
    previous_store = app.state.auth_store
    test_store = AuthStore(tmp_path / "users.sqlite3")
    app.state.auth_store = test_store
    try:
        yield test_store
    finally:
        app.state.auth_store = previous_store


@pytest.fixture
def authenticated_client(client, auth_store):
    response = client.post(
        "/auth/signup",
        json={
            "display_name": "Test Desk User",
            "email": "desk-user@example.test",
            "password": "Route-me-Safely-123!",
        },
    )
    assert response.status_code == 201
    return client


def test_renamed_teams_collapse_to_seven_stable_names():
    teams, aliases, _ = load_team_metadata(DATA / "teams.csv")

    assert len(teams) == 7
    assert aliases["Filters & Consumables"] == "Consumables"
    assert aliases["Installs & Demo"] == "Installations"


def test_fault_policy_conflict_is_flagged_for_review():
    assert policy_conflict("Consumables", "Filter cartridge leaking") == "Repairs"
    assert policy_conflict("Repairs", "Water purifier leaking") is None


def test_model_prediction_contains_team_confidence_and_reasons():
    model, teams, aliases, handles = train_router(DATA / "train.csv", DATA / "teams.csv")
    output = predict_record(
        model,
        {
            "request_text": "Water purifier leaking water from bottom and not working",
            "product_family": "Water Purifier",
            "channel": "chat",
            "warranty_status": "in_warranty",
        },
        aliases,
        handles,
    )

    assert output["team"] in teams
    assert output["reasons"]
    assert output["review_recommended"]
    assert any(reason["type"] == "policy_conflict" for reason in output["reasons"])
    assert "not a probability" in output["confidence"]["interpretation"].lower()


def test_health_endpoint_reports_loaded_model(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["model_loaded"] is True


def test_metrics_endpoint_reports_historical_scope(authenticated_client):
    response = authenticated_client.get("/metrics")
    crm_rows = pd.read_csv(DATA / "train.csv").query("source == 'crm'")

    assert response.status_code == 200
    assert response.json()["training_requests"] == len(crm_rows)
    assert response.json()["metrics_scope"].startswith("Historical validation")
    assert len(response.json()["teams"]) == 7


def test_predict_endpoint_returns_single_record_route(authenticated_client):
    response = authenticated_client.post(
        "/predict",
        json={
            "request_text": "Water purifier leaking from the base",
            "product_family": "Water Purifier",
            "channel": "chat",
            "warranty_status": "in_warranty",
        },
    )

    assert response.status_code == 200
    assert response.json()["team"] in {
        "Installations",
        "Repairs",
        "Consumables",
        "Billing",
        "Returns & Replacement",
        "Warranty Claims",
        "Product Advice",
    }
    assert response.json()["reasons"]
    assert response.json()["review_recommended"]


def test_authentication_protects_metrics_and_prediction(client):
    assert client.get("/health").status_code == 200
    assert client.get("/metrics").status_code == 401
    response = client.post("/predict", json={"request_text": "The fan stopped."})
    assert response.status_code == 401


def test_signup_login_and_logout_use_hashed_database_sessions(client, auth_store):
    signup = client.post(
        "/auth/signup",
        json={
            "display_name": "Service Desk",
            "email": "Desk.User@example.test",
            "password": "Route-me-Safely-123!",
        },
    )
    assert signup.status_code == 201
    assert signup.json()["user"]["email"] == "desk.user@example.test"
    assert client.get("/auth/me").json()["user"]["display_name"] == "Service Desk"
    assert client.get("/metrics").status_code == 200

    raw_token = client.cookies.get("kestrel_session")
    assert raw_token
    with sqlite3.connect(auth_store.path) as connection:
        password_hash, password_salt = connection.execute(
            "SELECT password_hash, password_salt FROM users WHERE email = ?",
            ("desk.user@example.test",),
        ).fetchone()
        stored_token_hash = connection.execute(
            "SELECT token_hash FROM sessions WHERE revoked_at IS NULL"
        ).fetchone()[0]
    assert password_hash != "Route-me-Safely-123!"
    assert password_salt
    assert stored_token_hash != raw_token

    assert client.post("/auth/logout").json() == {"ok": True}
    assert client.get("/auth/me").status_code == 401
    assert client.get("/metrics").status_code == 401

    login = client.post(
        "/auth/login",
        json={"email": "DESK.USER@example.test", "password": "Route-me-Safely-123!"},
    )
    assert login.status_code == 200
    assert client.get("/auth/me").status_code == 200


def test_signup_duplicate_and_login_invalid_credentials(client, auth_store):
    account = {
        "display_name": "Service Desk",
        "email": "duplicate@example.test",
        "password": "Route-me-Safely-123!",
    }
    assert client.post("/auth/signup", json=account).status_code == 201
    duplicate = client.post(
        "/auth/signup", json={**account, "email": "DUPLICATE@example.test"}
    )
    assert duplicate.status_code == 409
    assert (
        client.post(
            "/auth/login",
            json={"email": account["email"], "password": "not-the-right-password"},
        ).status_code
        == 401
    )
    short_password = client.post(
        "/auth/signup",
        json={
            "display_name": "New User",
            "email": "short-password@example.test",
            "password": "too-short",
        },
    )
    assert short_password.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {"product_family": "Water Purifier"},
        {"request_text": " "},
        {"request_text": "help", "unexpected": "field"},
        {"request_text": 123},
    ],
)
def test_predict_endpoint_returns_helpful_validation_error(authenticated_client, body):
    response = authenticated_client.post("/predict", json=body)

    assert response.status_code == 422
    assert response.json()["error"] == "Invalid service request."


def test_predictions_csv_matches_unlabelled_input_order_and_valid_teams():
    source = pd.read_csv(DATA / "test_unlabelled.csv")
    predictions = pd.read_csv(ROOT / "predictions.csv")
    teams, _, _ = load_team_metadata(DATA / "teams.csv")

    assert predictions.columns.tolist() == ["request_id", "team"]
    assert len(predictions) == len(source)
    assert predictions["request_id"].astype(str).equals(source["request_id"].astype(str))
    assert set(predictions["team"]).issubset(set(teams))
