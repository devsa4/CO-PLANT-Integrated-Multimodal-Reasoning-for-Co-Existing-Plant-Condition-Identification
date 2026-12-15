"""Private HTTP bridge from CO-PLANT's Express API to the healthcard builder."""
from __future__ import annotations

import hmac
import os

from flask import Flask, jsonify, request
from pydantic import ValidationError

from RAG_PROJECT.healthcard import HealthcardBuilder, HealthcardInput
from RAG_PROJECT.pipeline import RAGPipeline

app = Flask(__name__)
print("Loading CO-PLANT RAG index and local embedder…")
rag = RAGPipeline()
builder = HealthcardBuilder(rag)
print("CO-PLANT RAG service is ready.")


@app.get("/health")
def health():
    return jsonify({"status": "ready", "collection": rag.config.vector_store.collection_name})


@app.post("/report")
def create_report():
    configured_token = os.getenv("CPLANT_RAG_TOKEN", "")
    supplied_token = request.headers.get("X-CPLANT-RAG-Token", "")
    if not configured_token:
        return jsonify({"error": "CPLANT_RAG_TOKEN is not configured."}), 503
    if not hmac.compare_digest(supplied_token, configured_token):
        return jsonify({"error": "Unauthorized RAG service request."}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400
    try:
        report = HealthcardInput.model_validate(payload)
    except ValidationError as exc:
        return jsonify({"error": "Invalid model report.", "details": exc.errors()}), 422
    try:
        return jsonify(builder.build(report))
    except Exception:
        app.logger.exception("Healthcard generation failed for report %s", payload.get("report_id"))
        return jsonify({"error": "Healthcard generation failed."}), 502
