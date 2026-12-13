"""
webapp/app.py — Local Flask GUI for the RAG pipeline.

Run with:
    python -X utf8 -m RAG_PROJECT.webapp.app

Opens at http://127.0.0.1:5000. Cloud LLM features require GROQ_API_KEY.

Provides three actions on one page:
  - Ingest a PDF (upload + process)
  - Ask a question (query + see answer, sources, tables, images inline)
  - Submit model report JSON and view a generated healthcard
"""
from __future__ import annotations

# Keep Hugging Face model loading offline; this does not disable Groq API calls.
import os
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

from pathlib import Path
from typing import List, Tuple

from flask import (
    Flask, render_template, request, redirect,
    url_for, send_from_directory, flash, jsonify,
)
from markupsafe import Markup, escape
from pydantic import ValidationError

from ..pipeline import RAGPipeline
from ..healthcard import HealthcardBuilder, HealthcardInput

# ─── Setup ──────────────────────────────────────────────────────────────────

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploaded_docs"
UPLOAD_DIR.mkdir(exist_ok=True)
SAMPLE_INPUT_PATH = Path(__file__).resolve().parents[1] / "healthcard" / "sample_input.json"

app = Flask(__name__)
app.secret_key = "rag-local-dev"   # local-only app, no real secret needed

print("⏳ Loading RAG pipeline for the web UI (this can take a moment)…")
rag = RAGPipeline()
print("✅ Ready — open http://127.0.0.1:5000 in your browser")


# ─── Helpers ────────────────────────────────────────────────────────────────

def parse_markdown_table(text: str) -> Tuple[str, str]:
    """
    Pull the Markdown table portion out of a table-chunk's text and
    convert it into an HTML <table>. Any surrounding caption/context
    text is returned separately so it can be shown above/below the table.
    """
    lines = text.splitlines()
    table_lines = [l for l in lines if l.strip().startswith("|")]
    other_lines = [l for l in lines if not l.strip().startswith("|")]

    html = ""
    if table_lines:
        rows: List[List[str]] = []
        for i, line in enumerate(table_lines):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            # Skip the Markdown separator row, e.g. | --- | --- |
            if i == 1 and all(set(c) <= set("-: ") for c in cells):
                continue
            rows.append(cells)

        if rows:
            html += "<table class='md-table'><thead><tr>"
            html += "".join(f"<th>{c}</th>" for c in rows[0])
            html += "</tr></thead><tbody>"
            for row in rows[1:]:
                html += "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>"
            html += "</tbody></table>"

    other_text = "\n".join(l for l in other_lines if l.strip())
    return html, other_text


def render_answer_with_tables(text: str) -> Markup:
    """
    The LLM sometimes copies retrieved Markdown table syntax verbatim into
    its answer (raw '| a | b |' text) instead of describing it in words.
    This converts any such table block in the answer into a real HTML
    table, so the raw pipe syntax is never shown to the user. Non-table
    text is escaped and line breaks are preserved.
    """
    lines = text.splitlines()
    html_parts: List[str] = []
    text_buffer: List[str] = []
    table_buffer: List[str] = []

    def flush_text():
        if not text_buffer:
            return
        escaped_lines = [str(escape(l)) for l in text_buffer]
        joined = "<br>".join(escaped_lines).strip()
        if joined:
            html_parts.append(f"<p>{joined}</p>")
        text_buffer.clear()

    def flush_table():
        if not table_buffer:
            return
        rows: List[List[str]] = []
        for i, line in enumerate(table_buffer):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            # Skip the Markdown separator row, e.g. | --- | --- |
            if i == 1 and all(set(c) <= set("-: ") for c in cells):
                continue
            rows.append(cells)

        if rows:
            html = "<table class='md-table'><thead><tr>"
            html += "".join(f"<th>{escape(c)}</th>" for c in rows[0])
            html += "</tr></thead><tbody>"
            for row in rows[1:]:
                html += "<tr>" + "".join(f"<td>{escape(c)}</td>" for c in row) + "</tr>"
            html += "</tbody></table>"
            html_parts.append(html)
        table_buffer.clear()

    for line in lines:
        if line.strip().startswith("|"):
            flush_text()
            table_buffer.append(line)
        else:
            flush_table()
            text_buffer.append(line)

    flush_text()
    flush_table()

    return Markup("".join(html_parts))


def build_source_entries(chunks) -> List[dict]:
    """Convert RetrievedChunk objects into simple dicts the template can render."""
    entries = []
    for chunk in chunks:
        m = chunk.metadata
        entry = {
            "rank":         chunk.rank,
            "doc_name":     m.doc_name,
            "page":         m.page_number,
            "score":        round(chunk.similarity_score, 3),
            "content_type": m.content_type,
            "caption":      m.section_heading,
            "table_html":   None,
            "other_text":   None,
            "image_url":    None,
        }
        if m.content_type == "table":
            table_html, other = parse_markdown_table(chunk.text)
            entry["table_html"] = table_html
            entry["other_text"] = other
        elif m.content_type == "figure":
            if m.image_path:
                entry["image_url"] = url_for("figure_file", filename=Path(m.image_path).name)
        else:
            entry["other_text"] = chunk.text

        entries.append(entry)
    return entries


# ─── Routes ─────────────────────────────────────────────────────────────────

@app.route("/", methods=["GET"])
def index():
    docs = rag.list_documents()
    sample_json = SAMPLE_INPUT_PATH.read_text(encoding="utf-8")
    return render_template(
        "index.html",
        docs=docs,
        result=None,
        healthcard_json=sample_json,
        healthcard_result=None,
        healthcard_error=None,
    )


@app.route("/ingest", methods=["POST"])
def ingest():
    file = request.files.get("pdf_file")
    if not file or file.filename == "":
        flash("No file selected.")
        return redirect(url_for("index"))

    save_path = UPLOAD_DIR / file.filename
    file.save(save_path)

    force = request.form.get("force_reingest") == "on"
    result = rag.ingest(str(save_path), force_reingest=force)

    flash(
        f"Ingested '{result.get('doc_name')}' — "
        f"{result.get('chunks', 0)} text, "
        f"{result.get('image_chunks', 0)} image, "
        f"{result.get('table_chunks', 0)} table chunks "
        f"(status: {result.get('status')})"
    )
    return redirect(url_for("index"))


@app.route("/query", methods=["POST"])
def query():
    question   = request.form.get("question", "").strip()
    doc_filter = request.form.get("doc_filter") or None
    docs       = rag.list_documents()

    if not question:
        flash("Please enter a question.")
        return redirect(url_for("index"))

    response = rag.query(question, filter_doc_name=doc_filter)

    result = {
        "question":    question,
        "answer":      response.answer,
        "answer_html": render_answer_with_tables(response.answer),
        "model":       response.model_used,
        "sources":     build_source_entries(response.sources),
    }
    sample_json = SAMPLE_INPUT_PATH.read_text(encoding="utf-8")
    return render_template(
        "index.html",
        docs=docs,
        result=result,
        healthcard_json=sample_json,
        healthcard_result=None,
        healthcard_error=None,
    )


@app.route("/healthcard", methods=["POST"])
def generate_healthcard():
    report_json = request.form.get("report_json", "")
    docs = rag.list_documents()

    try:
        report = HealthcardInput.model_validate_json(report_json)
    except ValidationError as exc:
        return render_template(
            "index.html",
            docs=docs,
            result=None,
            healthcard_json=report_json,
            healthcard_result=None,
            healthcard_error=str(exc),
        ), 400

    card = HealthcardBuilder(rag).build(report)
    return render_template(
        "index.html",
        docs=docs,
        result=None,
        healthcard_json=report_json,
        healthcard_result=card,
        healthcard_error=None,
    )


@app.route("/report", methods=["POST"])
def create_report():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400

    try:
        report = HealthcardInput.model_validate(payload)
    except ValidationError as exc:
        return jsonify({
            "error": "Invalid model report.",
            "details": exc.errors(),
        }), 422

    card = HealthcardBuilder(rag).build(report)
    return jsonify(card)


@app.route("/figures/<path:filename>")
def figure_file(filename):
    figures_dir = Path(rag.config.vector_store.figures_dir).resolve()
    return send_from_directory(figures_dir, filename)


def main():
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()