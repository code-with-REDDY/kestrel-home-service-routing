from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from routing_model import predict_record, train_router


ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KESTREL_DATA_DIR", ROOT / "data"))
MAX_REQUEST_TEXT = 3000
ALLOWED_FIELDS = {
    "request_id",
    "created_at_ist",
    "channel",
    "product_family",
    "warranty_status",
    "request_text",
    "source",
}


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 32 * 1024
    model, canonical_teams, aliases, handles = train_router(
        DATA_DIR / "train.csv", DATA_DIR / "teams.csv"
    )
    app.config["router"] = (model, canonical_teams, aliases, handles)

    @app.get("/")
    def index():
        return render_template("index.html", teams=canonical_teams)

    @app.post("/api/predict")
    def predict():
        if not request.is_json:
            return jsonify({"error": "Send one request as application/json."}), 415
        record = request.get_json()
        if not isinstance(record, dict):
            return jsonify({"error": "The JSON body must be a single request object."}), 400
        unknown = sorted(set(record) - ALLOWED_FIELDS)
        if unknown:
            return jsonify({"error": f"Unsupported field(s): {', '.join(unknown)}"}), 400
        for field in ALLOWED_FIELDS - {"request_id", "created_at_ist", "source"}:
            if field in record and not isinstance(record[field], str):
                return jsonify({"error": f"{field} must be a string."}), 400
        if not record.get("request_text", "").strip():
            return jsonify({"error": "request_text is required and cannot be blank."}), 400
        if len(record["request_text"]) > MAX_REQUEST_TEXT:
            return jsonify({"error": f"request_text must be at most {MAX_REQUEST_TEXT} characters."}), 400

        model, _, aliases, team_handles = app.config["router"]
        return jsonify(predict_record(model, record, aliases, team_handles))

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)
