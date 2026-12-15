"""
llm_client.py — LLM generation with source-tagged context injection.

Supported providers:
  - Groq: hosted gpt-oss-120b; set GROQ_API_KEY
  - OpenRouter: hosted model routing; set OPENROUTER_API_KEY
  - Ollama: optional local inference

The prompt explicitly embeds [Source: …] tags inside each context block so
the LLM can reference provenance in its answer. Whether it does so is model-
dependent, but the metadata is always returned in the RAGResponse regardless.
"""
from __future__ import annotations

import json
import urllib.request
import urllib.error
import base64
from pathlib import Path
from typing import List

from ..config import LLMConfig
from ..ingestion.metadata import RetrievedChunk


# ─── Prompt construction ──────────────────────────────────────────────────────

_SYSTEM = (
    "You are a precise, factual question-answering assistant. "
    "You answer questions based strictly on the provided context excerpts. "
    "When you use information from a specific source, reference it naturally "
    "using the [Source] label given. "
    "If the context does not contain enough information to answer confidently, "
    "say so explicitly — do not invent facts."
)


def _build_prompt(query: str, chunks: List[RetrievedChunk]) -> str:
    context_blocks = []
    for chunk in chunks:
        m = chunk.metadata

        # Build a concise source tag
        tag_parts = [m.doc_name]
        if m.content_type:
            tag_parts.append(f"type {m.content_type}")
        if m.page_number:
            tag_parts.append(f"page {m.page_number}")
        if m.table_id:
            tag_parts.append(m.table_id)
        if m.image_id:
            tag_parts.append(m.image_id)
        if m.start_line:
            tag_parts.append(f"lines {m.start_line}–{m.end_line}")
        if m.section_heading:
            tag_parts.append(f"§ {m.section_heading[:50]}")
        if m.caption:
            tag_parts.append(f"caption {m.caption[:80]}")
        if m.file_path:
            tag_parts.append(f"file {m.file_path}")

        source_tag = "[Source: " + ", ".join(tag_parts) + f" | score={chunk.similarity_score:.2f}]"
        context_blocks.append(f"{source_tag}\n{chunk.text}")

    context = "\n\n---\n\n".join(context_blocks)

    return (
        f"CONTEXT (retrieved document excerpts):\n\n"
        f"{context}\n\n"
        f"{'─' * 60}\n\n"
        f"QUESTION: {query}\n\n"
        f"INSTRUCTIONS: Answer using ONLY the context above. "
        f"Reference specific pages, tables, and images where relevant. "
        f"If the context does not contain the answer, say what is missing.\n\n"
        f"ANSWER:"
    )


# ─── LLM client ───────────────────────────────────────────────────────────────

class LLMClient:

    def __init__(self, config: LLMConfig):
        self.cfg = config

    def generate(self, query: str, chunks: List[RetrievedChunk]) -> str:
        """Generate an answer given a query and retrieved context chunks."""
        prompt = _build_prompt(query, chunks)

        if self.cfg.provider == "ollama":
            image_paths = [
                chunk.metadata.file_path
                for chunk in chunks
                if chunk.metadata.content_type in {"image", "figure", "diagram"}
                and chunk.metadata.file_path
            ]
            return self._ollama(prompt, image_paths=image_paths)
        if self.cfg.provider in {"groq", "openrouter"}:
            return self.generate_text(prompt)
        raise ValueError(
            f"Unknown LLM provider '{self.cfg.provider}'. "
            "Choose 'groq', 'openrouter', or 'ollama'."
        )

    def generate_text(self, prompt: str, system: str | None = None) -> str:
        """Generate from a prompt using the configured cloud or local provider."""
        if self.cfg.provider == "groq":
            return self._openai_compatible(
                base_url=self.cfg.groq_base_url,
                model=self.cfg.groq_model,
                api_key=self.cfg.get_api_key(),
                prompt=prompt,
                system=system or _SYSTEM,
                provider_name="Groq",
                key_name="GROQ_API_KEY",
                reasoning_format=(
                    "hidden"
                    if self.cfg.groq_model.startswith("openai/gpt-oss")
                    else None
                ),
            )
        if self.cfg.provider == "openrouter":
            return self._openai_compatible(
                base_url=self.cfg.openrouter_base_url,
                model=self.cfg.openrouter_model,
                api_key=self.cfg.get_api_key(),
                prompt=prompt,
                system=system or _SYSTEM,
                provider_name="OpenRouter",
                key_name="OPENROUTER_API_KEY",
            )
        if self.cfg.provider == "ollama":
            return self._ollama(prompt)
        raise ValueError(f"Unknown LLM provider '{self.cfg.provider}'.")

    def _openai_compatible(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str,
        prompt: str,
        system: str,
        provider_name: str,
        key_name: str,
        reasoning_format: str | None = None,
    ) -> str:
        if not api_key:
            raise ConnectionError(
                f"{provider_name} API key is missing. Set the {key_name} environment variable."
            )

        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": self.cfg.temperature,
            "max_tokens": self.cfg.max_tokens,
        }
        if reasoning_format:
            body["reasoning_format"] = reasoning_format
        payload = json.dumps(body).encode("utf-8")
        endpoint = base_url.rstrip("/") + "/chat/completions"
        req = urllib.request.Request(
            url=endpoint,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "CO-PLANT/1.0",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ConnectionError(
                f"{provider_name} returned HTTP {exc.code}: {detail}"
            ) from exc
        except OSError as exc:
            raise ConnectionError(
                f"Could not reach {provider_name} at {base_url}. "
                "Check internet access and the API key."
            ) from exc

        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"{provider_name} returned no completion choices.")
        message = choices[0].get("message") or {}
        content = message.get("content")
        if not isinstance(content, str):
            raise RuntimeError(f"{provider_name} returned an invalid completion.")
        if not content.strip():
            raise RuntimeError(
                f"{provider_name} returned no final answer text. "
                f"Finish reason: {choices[0].get('finish_reason', 'unknown')}."
            )
        return content.strip()


    # ── Ollama ────────────────────────────────────────────────────────────

    def _ollama(self, prompt: str, image_paths: List[str] | None = None) -> str:
        """
        Local Ollama inference.
        Install:  https://ollama.com
        Pull:     ollama pull gpt-oss:120b
        """
        body = {
            "model":   self.cfg.ollama_model,
            "prompt":  _SYSTEM + "\n\n" + prompt,
            "stream":  False,
            "options": {
                "temperature": self.cfg.temperature,
                "num_predict": self.cfg.max_tokens,
            },
        }

        images = self._encode_images(image_paths or [])
        if images and self._model_supports_images():
            body["images"] = images

        payload = json.dumps(body).encode()

        req = urllib.request.Request(
            url     = f"{self.cfg.ollama_base_url}/api/generate",
            data    = payload,
            headers = {"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode())
        except OSError as exc:
            raise ConnectionError(
                f"Could not reach Ollama at {self.cfg.ollama_base_url}. "
                "Is it running?  Start with:  ollama serve"
            ) from exc

        return data.get("response", "").strip()

    @property
    def model_name(self) -> str:
        if self.cfg.provider == "groq":
            return f"groq/{self.cfg.groq_model}"
        if self.cfg.provider == "openrouter":
            return f"openrouter/{self.cfg.openrouter_model}"
        return f"ollama/{self.cfg.ollama_model}"

    def _model_supports_images(self) -> bool:
        name = self.cfg.ollama_model.lower()
        vision_markers = ("llava", "bakllava", "vision", "moondream", "minicpm-v")
        return any(marker in name for marker in vision_markers)

    @staticmethod
    def _encode_images(image_paths: List[str]) -> List[str]:
        encoded: List[str] = []
        for path in image_paths:
            try:
                data = Path(path).read_bytes()
            except OSError:
                continue
            encoded.append(base64.b64encode(data).decode("ascii"))
        return encoded

