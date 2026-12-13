"""Usage: python -m RAG_PROJECT.healthcard <input.json>"""
import json
import os
import re
import sys
from pathlib import Path

# The BGE model is downloaded during initial indexing; report generation then
# runs against the local cache without requiring Hugging Face network access.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from ..pipeline import RAGPipeline
from . import HealthcardBuilder, HealthcardInput
from .render import to_markdown

if len(sys.argv) != 2:
    sys.exit(__doc__)
data = HealthcardInput.model_validate_json(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
card = HealthcardBuilder(RAGPipeline()).build(data)

out = Path(__file__).resolve().parents[1] / "healthcards"
out.mkdir(exist_ok=True)
safe_report_id = re.sub(r"[^A-Za-z0-9_-]", "_", data.report_id).strip("._") or "report"
(out / f"{safe_report_id}.json").write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
(out / f"{safe_report_id}.md").write_text(to_markdown(card), encoding="utf-8")
print(f"Saved healthcards/{safe_report_id}.json and .md")
