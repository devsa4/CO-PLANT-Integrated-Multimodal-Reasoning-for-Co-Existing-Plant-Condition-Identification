"""Turn model JSON into a structured healthcard backed by retrieved passages."""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import date
from pathlib import Path

from .schema import (
    Actions,
    Assessment,
    Concern,
    Diagnosis,
    HealthcardInput,
    HealthcardOutput,
    Source,
)


_DEFAULT_LABELS = Path(__file__).with_name("label_mapping.json")
_LOGGER = logging.getLogger(__name__)
_MAX_HEALTHCARD_SOURCES = 3


def _display(value: str) -> str:
    return " ".join(value.replace("_", " ").split()).strip()


class LabelMapper:
    """Map model-specific names to stable crop and disease labels."""

    def __init__(self, path: Path = _DEFAULT_LABELS):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            data = {}
        self.crops = self._normalise_map(data.get("crops", {}))
        self.diseases = self._normalise_map(data.get("diseases", {}))
        self.diseases_by_crop = {
            self.crop(str(crop)): self._normalise_map(mapping)
            for crop, mapping in data.get("diseases_by_crop", {}).items()
        }

    @staticmethod
    def _normalise_map(mapping: dict) -> dict[str, str]:
        return {
            str(alias).strip().casefold(): str(canonical).strip().casefold()
            for alias, canonical in mapping.items()
        }

    def crop(self, value: str) -> str:
        key = value.strip().casefold()
        return self.crops.get(key, key.replace(" ", "_"))

    def disease(self, value: str, crop: str | None = None) -> str:
        key = value.strip().casefold()
        if crop:
            crop_key = self.crop(crop)
            contextual = self.diseases_by_crop.get(crop_key, {})
            if key in contextual:
                return contextual[key]
        return self.diseases.get(key, key.replace(" ", "_"))


class HealthcardBuilder:
    """Build code-determined findings; use the LLM only to word retrieved guidance."""

    def __init__(self, rag, label_mapping: str | Path | None = None):
        self.rag = rag
        self.labels = LabelMapper(Path(label_mapping) if label_mapping else _DEFAULT_LABELS)
        self.suspected_threshold = float(os.getenv("CONFIDENCE_SUSPECTED", "0.80"))
        self.possible_threshold = float(os.getenv("CONFIDENCE_POSSIBLE", "0.50"))
        if not 0 <= self.possible_threshold <= self.suspected_threshold <= 1:
            raise ValueError("Confidence thresholds must satisfy 0 <= possible <= suspected <= 1")

    def _search(
        self, query: str, crop: str, k: int = 3, disease: str = "",
        topic: str = "", include_shared_soil: bool = False,
    ):
        """Filter by manifest tags before searching each eligible source document."""
        tagged_hits = []
        fallback_hits = []
        crop_tag = crop.replace(" ", "_").casefold()
        eligible_crops = {crop_tag}
        if include_shared_soil:
            eligible_crops.add("soil")
        try:
            documents = self.rag.list_documents()
            for doc in documents:
                if doc.get("crop", "").casefold() not in eligible_crops:
                    continue
                if topic:
                    tags = {tag.strip().casefold() for tag in doc.get("topic_tags", "").split("|")}
                    if topic.casefold() not in tags:
                        continue
                candidates = self.rag.retriever.retrieve(
                    query, top_k=max(k * 3, k), filter_doc_name=doc["doc_name"]
                )
                for candidate in candidates:
                    chunk_disease = getattr(candidate.metadata, "disease", "")
                    chunk_topic = getattr(candidate.metadata, "topic", "")
                    if disease and chunk_disease and chunk_disease.casefold() != disease.casefold():
                        continue
                    if topic and chunk_topic and chunk_topic.casefold() != topic.casefold():
                        continue
                    has_required_tags = (
                        (not disease or chunk_disease.casefold() == disease.casefold())
                        and (not topic or chunk_topic.casefold() == topic.casefold())
                    )
                    if has_required_tags:
                        tagged_hits.append(candidate)
                    else:
                        fallback_hits.append(candidate)
        except Exception:
            _LOGGER.exception("Healthcard retrieval failed for %s", topic or query)
            return []
        # Prefer reviewed chunks tagged for this exact disease/topic. Full-PDF
        # chunks lack those tags and are only a fallback when no tagged passage
        # matches, so unrelated high-scoring pages cannot crowd out verified advice.
        hits = tagged_hits or fallback_hits
        return sorted(hits, key=lambda chunk: chunk.similarity_score, reverse=True)[:k]

    def _ask(self, task: str, chunks: list) -> str:
        context = "\n\n---\n\n".join(chunk.text for chunk in chunks)
        prompt = (
            "The supplied passages have already been retrieved from the local "
            "knowledge base using RAG. Do not browse or claim to perform retrieval. "
            "Use only these passages. Chemical names and doses may be included "
            "only when the passages explicitly support them; preserve their crop, "
            "timing, safety, and other qualifiers. Do not extrapolate or add facts. "
            "Write simple, actionable guidance for a farmer. For action tasks, return "
            "only one action per line, each prefixed with '- '. If no passage supports "
            "an actionable recommendation for the task, reply exactly NONE. Do not "
            "include analysis or an introduction.\n\n"
            f"PASSAGES:\n{context}\n\nTASK: {task}"
        )
        return self.rag.llm.generate_text(prompt).strip()

    def _word(self, task: str, chunks: list, missing: list, topic: str) -> str:
        if not chunks:
            missing.append(topic)
            return ""
        try:
            answer = self._ask(task, chunks)
        except Exception:
            _LOGGER.exception("Healthcard language-model request failed for %s", topic)
            missing.append(topic)
            return ""
        if not answer or answer.upper().startswith("NONE"):
            missing.append(topic)
            return ""
        return " ".join(answer.split())

    @staticmethod
    def _passage_actions(chunks: list) -> list[str]:
        action_pattern = re.compile(
            r"\b(?:should|must|can reduce|collect|remove|destroy|maintain|"
            r"minimi[sz]e|rotate|avoid|follow|provide|review|consult|help(?:s)?|"
            r"recommend|keep|ensure|plough|prune|sanitize|sanitation)\b",
            re.IGNORECASE,
        )
        actions = []
        for chunk in chunks:
            if not getattr(chunk.metadata, "topic", ""):
                continue
            for sentence in re.split(r"(?<=[.!?])\s+", chunk.text):
                sentence = re.sub(r"^\s*[-*•]+\s*", "", sentence).strip()
                if sentence and action_pattern.search(sentence) and sentence not in actions:
                    actions.append(sentence)
                if len(actions) == 4:
                    return actions
        return actions

    def _bullets(
        self, task: str, chunks: list, missing: list, topic: str,
        fallback_topics: list[str],
    ) -> list[str]:
        if not chunks:
            missing.append(topic)
            return []
        try:
            answer = self._ask(
                task + " Give up to 4 short actions, one per line, each starting with '- '.",
                chunks,
            )
        except Exception:
            _LOGGER.exception("Healthcard language-model request failed for %s", topic)
            answer = ""

        answer = re.sub(r"<think>.*?</think>", "", answer, flags=re.DOTALL).strip()
        items = []
        if answer and not answer.upper().startswith("NONE"):
            items = [
                match.group(1).strip()
                for line in answer.splitlines()
                if (match := re.match(r"\s*(?:[-*•]|\d+[.)])\s+(.+?)\s*$", line))
            ]
            if not items:
                prose_lines = [
                    line.strip()
                    for line in answer.splitlines()
                    if line.strip()
                    and not re.match(r"^\s*(?:#{1,6}\s+|recommendations?:?\s*$)", line, re.I)
                    and not line.strip().startswith("```")
                ]
                prose = " ".join(prose_lines).strip()
                if prose and not prose.upper().startswith(("NONE", "NO ACTION", "NO SPECIFIC")):
                    items = [prose]
        if not items:
            items = self._passage_actions(chunks)
            if items:
                fallback_topics.append(topic)
                _LOGGER.warning(
                    "Using reviewed RAG passage wording because Groq returned no usable actions for %s",
                    topic,
                )
            else:
                missing.append(topic)
                if answer:
                    _LOGGER.warning(
                        "Could not parse Groq recommendation for %s; response starts with %r",
                        topic,
                        answer[:300],
                    )
        return items[:4]

    @staticmethod
    def _source(chunk) -> Source:
        meta = chunk.metadata
        organisation = getattr(meta, "organisation", None) or getattr(meta, "organization", None)
        year = getattr(meta, "year", None)
        return Source(
            document=meta.doc_name,
            organisation=organisation,
            year=int(year) if year not in (None, "", 0, "0") else None,
            page=int(meta.page_number) if meta.page_number else None,
            url=getattr(meta, "source_url", None) or None,
            passage=" ".join(chunk.text.split()),
        )

    @classmethod
    def _sources(cls, chunks: list) -> list[Source]:
        sources: dict[tuple, Source] = {}
        ranked_chunks = sorted(
            chunks, key=lambda chunk: chunk.similarity_score, reverse=True
        )
        for topic in ("symptoms", "disease_management", "soil_management"):
            chunk = next(
                (
                    candidate for candidate in ranked_chunks
                    if getattr(candidate.metadata, "topic", "").casefold() == topic
                ),
                None,
            )
            if chunk is not None:
                source = cls._source(chunk)
                key = (source.document, source.page, source.passage)
                sources.setdefault(key, source)
                if len(sources) >= _MAX_HEALTHCARD_SOURCES:
                    return list(sources.values())

        for chunk in ranked_chunks:
            source = cls._source(chunk)
            key = (source.document, source.page, source.passage)
            sources.setdefault(key, source)
            if len(sources) >= _MAX_HEALTHCARD_SOURCES:
                break
        return list(sources.values())

    def build(self, data: HealthcardInput | dict) -> dict:
        """Return the healthcard as JSON-ready data matching ``HealthcardOutput``."""
        if not isinstance(data, HealthcardInput):
            data = HealthcardInput.model_validate(data)

        crop = self.labels.crop(data.crop)
        top = max(data.visual.predictions, key=lambda prediction: prediction.confidence)
        disease = self.labels.disease(top.disease, crop)
        disease_name = _display(disease).title()
        healthy_label = disease.casefold() == "healthy"

        if top.confidence < self.possible_threshold:
            interpretation = "photo_needed"
        elif healthy_label:
            interpretation = "healthy"
        elif top.confidence >= self.suspected_threshold:
            interpretation = "suspected"
        else:
            interpretation = "possible"

        parameters = data.soil.parameters if data.soil else []
        limited = [parameter for parameter in parameters if parameter.status in {
            "low", "marginal", "acidic", "alkaline"
        }]
        soil_limitations = [
            f"{_display(parameter.name)}: {parameter.status}"
            for parameter in limited
        ]
        retrieved: list = []
        missing: list[str] = []
        fallback_topics: list[str] = []

        if interpretation == "photo_needed":
            disease_assessment = (
                "The model confidence is below the configured threshold. "
                "Please submit a clear, close photo of one affected leaf in daylight."
            )
            missing.append(f"clearer photo for {crop}")
        elif interpretation == "healthy":
            disease_assessment = "The model classified the submitted leaf as healthy."
        else:
            label = disease_name
            qualifier = "Suspected" if interpretation == "suspected" else "Possible"
            disease_assessment = f"{qualifier} {label} (model confidence {top.confidence:.2f})."
            symptom_passages = self._search(
                f"symptoms of {label} in {_display(crop)}", crop,
                disease=disease, topic="symptoms",
            )
            retrieved.extend(symptom_passages)
            wording = self._word(
                f"In one short sentence, describe the symptoms of {label}.",
                symptom_passages, missing, f"symptoms: {label}",
            )
            if wording:
                disease_assessment += " " + wording

        if data.soil:
            coexistence = (
                "The reported soil results and leaf assessment are included together. "
                "These results do not establish that soil conditions caused the disease."
            )
        else:
            coexistence = "Soil results were not provided, so soil limitations could not be assessed."

        concerns: list[Concern] = []
        if interpretation in {"suspected", "possible"}:
            title_prefix = "Suspected" if interpretation == "suspected" else "Possible"
            concerns.append(Concern(
                title=f"{title_prefix} {disease_name}",
                note=f"The model returned confidence {top.confidence:.2f}.",
            ))
        elif interpretation == "photo_needed":
            concerns.append(Concern(
                title="Photo needed",
                note="The model confidence is below the configured threshold.",
            ))
        for parameter in limited:
            concerns.append(Concern(
                title=self._soil_concern_title(parameter.name, parameter.status),
                note=f"The soil model reported {parameter.value:g} {parameter.unit}".strip(),
            ))

        disease_actions: list[str] = []
        if interpretation in {"suspected", "possible"}:
            label = disease_name
            disease_passages = self._search(
                f"management of {label} in {_display(crop)}", crop,
                disease=disease, topic="disease_management",
            )
            retrieved.extend(disease_passages)
            disease_actions = self._bullets(
                f"Non-chemical management guidance for {label} in {_display(crop)}.",
                disease_passages, missing, f"disease management: {label}",
                fallback_topics,
            )

        soil_actions: list[str] = []
        for parameter in limited:
            topic = f"{_display(parameter.name)} {parameter.status} in {_display(crop)} soil"
            soil_passages = self._search(
                f"{topic} management", crop, k=3, topic="soil_management",
                include_shared_soil=True,
            )
            retrieved.extend(soil_passages)
            soil_actions.extend(self._bullets(
                f"Evidence-based guidance for {topic}.",
                soil_passages, missing, f"soil guidance: {_display(parameter.name)} {parameter.status}",
                fallback_topics,
            )[:2])

        if interpretation in {"suspected", "possible"}:
            follow_up = (
                f"Monitor leaves for changes related to {disease_name}. "
                "Record the date, affected plant area, and new photos in the plant journal."
            )
        else:
            follow_up = (
                "Monitor the plant for new or changing symptoms. "
                "Record the date, affected plant area, and photos in the plant journal."
            )

        status = (
            "retake_photo" if interpretation == "photo_needed" else
            "needs_attention" if interpretation in {"suspected", "possible"} or limited else
            "looks_healthy"
        )
        unique_missing = list(dict.fromkeys(missing))

        output = HealthcardOutput(
            report_id=data.report_id,
            date=date.today().isoformat(),
            crop=_display(crop),
            status=status,
            diagnosis=Diagnosis(
                disease=disease_name,
                confidence=top.confidence,
                interpretation=interpretation,
            ),
            assessment=Assessment(
                disease=disease_assessment,
                soil_limitations=soil_limitations,
                coexistence=coexistence,
            ),
            concerns=concerns,
            actions=Actions(
                disease_management=disease_actions,
                soil_nutrient_management=list(dict.fromkeys(soil_actions)),
            ),
            soil_fertility_class=data.soil.fertility_class if data.soil else None,
            soil_results=parameters,
            follow_up=follow_up,
            sources=self._sources(retrieved),
            missing_guidance=unique_missing,
            guidance_note=(
                "Some actions are stated directly from reviewed source passages "
                "because the cloud model did not return usable wording."
                if fallback_topics else None
            ),
        )
        return output.model_dump(mode="json")

    @staticmethod
    def _soil_concern_title(name: str, status: str) -> str:
        """Give soil concerns short farmer-facing labels without changing model facts."""
        parameter = _display(name)
        if parameter.casefold() in {"ph", "soil ph"}:
            if status in {"acidic", "alkaline"}:
                return f"{status.title()} soil conditions"
            return f"Soil pH marked {status}"
        if status in {"low", "marginal"}:
            return f"{status.title()} {parameter} availability"
        return f"{parameter} marked {status}"
