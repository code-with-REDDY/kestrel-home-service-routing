from pathlib import Path

import pytest

from app import app
from routing_model import load_team_metadata, train_router


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def test_renamed_teams_collapse_to_seven_stable_names():
    teams, aliases, _ = load_team_metadata(DATA / "teams.csv")

    assert len(teams) == 7
    assert aliases["Filters & Consumables"] == "Consumables"
    assert aliases["Installs & Demo"] == "Installations"


def test_router_returns_allowed_team_and_employee_reasons():
    model, teams, aliases, handles = train_router(DATA / "train.csv", DATA / "teams.csv")
    from routing_model import predict_record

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


@pytest.fixture
def client():
    return app.test_client()


def test_predict_endpoint_returns_single_record_route(client):
    response = client.post(
        "/api/predict",
        json={
            "request_text": "Water purifier leaking from the base",
            "product_family": "Water Purifier",
            "channel": "chat",
            "warranty_status": "in_warranty",
        },
    )

    assert response.status_code == 200
    assert response.json["reasons"]
    assert response.json["review_recommended"]
    assert any(reason["type"] == "policy_conflict" for reason in response.json["reasons"])


@pytest.mark.parametrize(
    "body, status",
    [
        ({"product_family": "Water Purifier"}, 400),
        ({"request_text": " ", "channel": "chat"}, 400),
        ({"request_text": "help", "unknown": "value"}, 400),
        ({"request_text": 123}, 400),
    ],
)
def test_predict_endpoint_rejects_bad_records(client, body, status):
    response = client.post("/api/predict", json=body)

    assert response.status_code == status
    assert "error" in response.json


def test_predict_endpoint_requires_json(client):
    response = client.post("/api/predict", data="not json")

    assert response.status_code == 415
    assert "error" in response.json
