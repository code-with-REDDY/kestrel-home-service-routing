from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import app
from routing_model import (
    load_team_metadata,
    policy_conflict,
    predict_record,
    train_router,
)


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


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


def test_metrics_endpoint_reports_historical_scope(client):
    response = client.get("/metrics")
    crm_rows = pd.read_csv(DATA / "train.csv").query("source == 'crm'")

    assert response.status_code == 200
    assert response.json()["training_requests"] == len(crm_rows)
    assert response.json()["metrics_scope"].startswith("Historical validation")
    assert len(response.json()["teams"]) == 7


def test_predict_endpoint_returns_single_record_route(client):
    response = client.post(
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


@pytest.mark.parametrize(
    "body",
    [
        {"product_family": "Water Purifier"},
        {"request_text": " "},
        {"request_text": "help", "unexpected": "field"},
        {"request_text": 123},
    ],
)
def test_predict_endpoint_returns_helpful_validation_error(client, body):
    response = client.post("/predict", json=body)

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
