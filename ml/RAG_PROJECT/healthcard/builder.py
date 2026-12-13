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
    """Build a healthcard from model results, with optional retrieved context."""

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

    @staticmethod
    def _clean_text(value, default: str) -> str:
        if not isinstance(value, str):
            return default
        cleaned = re.sub(r"<think>.*?</think>", "", value, flags=re.DOTALL)
        cleaned = " ".join(cleaned.split()).strip()
        if not cleaned or cleaned.upper() in {"NONE", "NULL", "N/A"}:
            return default
        return cleaned

    @classmethod
    def _clean_items(cls, value, default: list[str], limit: int = 4) -> list[str]:
        if isinstance(value, str):
            value = [line.strip(" -*•\t") for line in value.splitlines() if line.strip()]
        if not isinstance(value, list):
            return default
        items = [cls._clean_text(item, "") for item in value if isinstance(item, str)]
        items = [item for item in items if item]
        return items[:limit] if items else default

    @staticmethod
    def _fallback_sections(
        crop: str, disease_name: str, confidence: float, interpretation: str,
        parameters: list, soil_fertility_class: str | None,
    ) -> dict:
        """Conservative input-grounded copy used only if the LLM fails or omits fields."""
        if interpretation == "photo_needed":
            disease_text = (
                "The image model score is below the configured screening threshold, so it "
                "cannot support a useful disease interpretation. Retake a clear close-up "
                "of one affected leaf in daylight."
            )
            disease_concerns = [{
                "title": "A clearer photo is needed",
                "note": "The model returned a low-confidence screening result; this is not a diagnosis.",
            }]
            disease_actions = [
                "Retake a well-lit close-up photo of one representative leaf.",
                "Compare several plants and note whether the same visible pattern appears.",
            ]
        elif interpretation == "healthy":
            disease_text = (
                f"The image model classified the {crop} leaf as healthy "
                f"(screening confidence {confidence:.2f}); this does not rule out a plant problem."
            )
            disease_concerns = []
            disease_actions = [
                "Continue routine field checks and photograph any new or changing leaf symptoms.",
            ]
        else:
            qualifier = "suspected" if interpretation == "suspected" else "possible"
            disease_text = (
                f"The image model flagged {disease_name} as a {qualifier} screening result "
                f"(confidence {confidence:.2f}); it is not a confirmed diagnosis."
            )
            disease_concerns = [{
                "title": f"{qualifier.title()} {disease_name}",
                "note": f"The image model returned confidence {confidence:.2f}; confirm by checking the plant and seeking local expert advice if symptoms persist.",
            }]
            disease_actions = [
                "Inspect several leaves and nearby plants for the same visible symptoms; record where and when they appear.",
                "Avoid applying a pesticide based only on this model screening; seek local agricultural advice before treatment.",
            ]

        soil_concerns = []
        soil_actions = []
        if parameters:
            for parameter in parameters:
                if parameter.status != "unassessed":
                    soil_actions.append(
                        f"Use the reported {parameter.name} result ({parameter.value:g} {parameter.unit}, "
                        f"status: {parameter.status}) as recorded, and follow the laboratory or local extension recommendation for this crop."
                    )
                if parameter.status in {"low", "marginal", "acidic", "alkaline", "critical", "injurious", "deficient"}:
                    soil_concerns.append({
                        "title": HealthcardBuilder._soil_concern_title(parameter.name, parameter.status),
                        "note": f"Reported soil result: {parameter.value:g} {parameter.unit}; status {parameter.status}. This soil result alone does not establish a cause for leaf symptoms.".strip(),
                    })
            if not soil_actions:
                soil_actions.append(
                    "Soil measurements are present, but their statuses are unassessed; ask the testing laboratory or local extension service how to interpret them before changing inputs."
                )
        else:
            soil_actions = [
                "No soil test was provided, so nutrient status cannot be assessed; consider a soil test and follow its crop-specific recommendations before changing fertilizer use."
            ]

        concerns = disease_concerns + soil_concerns
        if not concerns:
            concerns = [{
                "title": "Continue routine monitoring",
                "note": "No disease concern was identified by this model screening; the result is not a guarantee that the crop is disease-free.",
            }]
        if not parameters:
            coexistence = "No soil measurements were provided; soil status cannot be assessed, and no soil-related cause can be inferred."
        else:
            fertility = f" The soil model reported overall fertility as {soil_fertility_class}." if soil_fertility_class else ""
            coexistence = (
                "Leaf screening and soil measurements are presented together for review. "
                "The available data do not establish that soil conditions caused the leaf result."
                + fertility
            )
        return {
            "assessment_disease": disease_text,
            "assessment_coexistence": coexistence,
            "concerns": concerns,
            "disease_management": disease_actions,
            "soil_nutrient_management": soil_actions,
            "follow_up": (
                f"Recheck the {crop} plants over the next few days. Record the date, field area, "
                "and clear photos of any change; compare like-for-like leaves and consult a local "
                "agricultural expert if symptoms worsen or spread."
            ),
        }

    def _generate_sections(
        self, *, crop: str, disease_name: str, confidence: float,
        interpretation: str, fertility_class: str | None, parameters: list,
        passages: list, fallback: dict,
    ) -> tuple[dict, bool]:
        soil_data = {
            "fertility_class": fertility_class,
            "parameters": [
                {"name": item.name, "value": item.value, "unit": item.unit, "status": item.status}
                for item in parameters
            ],
        }
        context = [
            {
                "source": getattr(chunk.metadata, "doc_name", "reviewed passage"),
                "page": getattr(chunk.metadata, "page_number", None),
                "topic": getattr(chunk.metadata, "topic", None),
                "text": chunk.text,
            }
            for chunk in passages
        ]
        prompt = (
            "Create farmer-facing healthcard content as a single valid JSON object only. "
            "The direct report data below is authoritative for the model outputs and soil values. "
            "Retrieved passages are optional supporting context and may be empty. Generate every "
            "requested section even when passages are empty; without supporting passages, keep "
            "advice general and do not imply it was source-verified. Do not invent citations, "
            "sources, measurements, symptoms, diagnoses, treatment doses, or certainty. The leaf "
            "prediction is screening only, not a confirmed diagnosis. Never claim soil caused or "
            "worsened the leaf condition. Use soil values and statuses exactly as supplied; "
            "unassessed means do not interpret that measurement. If soil data is absent, state that "
            "limitation and give only safe general advice. Avoid prescribing chemicals or fertilizer "
            "rates. Return keys: assessment_disease (string), assessment_coexistence (string), "
            "concerns (array of {title, note}), disease_management (array of short strings), "
            "soil_nutrient_management (array of short strings), follow_up (string). Ensure every "
            "array has at least one useful item. Do not include inline citations; source records are "
            "shown separately by the application. Keep recommendations cautious and actionable.\n\n"
            f"REPORT DATA:\n{json.dumps({'crop': crop, 'predicted_disease': disease_name, 'confidence': confidence, 'interpretation': interpretation, 'soil': soil_data}, ensure_ascii=False)}\n\n"
            f"OPTIONAL RETRIEVED PASSAGES (may be empty):\n{json.dumps(context, ensure_ascii=False)}"
        )
        failed = False
        parsed = {}
        try:
            raw = self.rag.llm.generate_text(
                prompt,
                system=(
                    "You write cautious agricultural healthcard guidance. The supplied scan and soil report "
                    "are valid inputs even when retrieved context is empty. Generate useful, conservative "
                    "general recommendations from those inputs when no passages are available; do not refuse "
                    "or leave sections blank just because retrieval found nothing. Clearly distinguish model "
                    "screening from confirmed diagnosis. Never invent sources, citations, measurements, or "
                    "certainty, and never claim soil caused a leaf condition. Do not prescribe chemical products "
                    "or application rates."
                ),
            )
            raw = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.DOTALL).strip()
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE)
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                parsed = {}
        except Exception:
            failed = True
            _LOGGER.exception("Healthcard section generation failed; using safe report-grounded wording")

        sections = {
            "assessment_disease": self._clean_text(parsed.get("assessment_disease"), fallback["assessment_disease"]),
            "assessment_coexistence": self._clean_text(parsed.get("assessment_coexistence"), fallback["assessment_coexistence"]),
            "concerns": [],
            "disease_management": self._clean_items(parsed.get("disease_management"), fallback["disease_management"]),
            "soil_nutrient_management": self._clean_items(parsed.get("soil_nutrient_management"), fallback["soil_nutrient_management"]),
            "follow_up": self._clean_text(parsed.get("follow_up"), fallback["follow_up"]),
        }
        raw_concerns = parsed.get("concerns")
        if isinstance(raw_concerns, list):
            for item in raw_concerns:
                if isinstance(item, dict):
                    title = self._clean_text(item.get("title"), "")
                    note = self._clean_text(item.get("note"), "")
                    if title and note:
                        sections["concerns"].append({"title": title, "note": note})
        if not sections["concerns"]:
            sections["concerns"] = fallback["concerns"]
        sections["concerns"] = sections["concerns"][:6]
        return sections, failed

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
            "low", "marginal", "acidic", "alkaline", "critical", "injurious"
        }]
        soil_limitations = [
            f"{_display(parameter.name)}: {parameter.status}"
            for parameter in limited
        ]
        retrieved: list = []
        # Preserve the existing topic-specific retrieval behavior and source
        # selection; these passages enrich generation but never gate it.
        if interpretation in {"suspected", "possible"}:
            retrieved.extend(self._search(
                f"symptoms of {disease_name} in {_display(crop)}", crop,
                disease=disease, topic="symptoms",
            ))
            retrieved.extend(self._search(
                f"management of {disease_name} in {_display(crop)}", crop,
                disease=disease, topic="disease_management",
            ))
        for parameter in limited:
            topic = f"{_display(parameter.name)} {parameter.status} in {_display(crop)} soil"
            retrieved.extend(self._search(
                f"{topic} management", crop, k=3, topic="soil_management",
                include_shared_soil=True,
            ))
        # Keep each retrieved chunk once; source selection and ordering stay stable.
        unique_retrieved = []
        seen_chunks = set()
        for chunk in retrieved:
            key = (getattr(chunk.metadata, "doc_name", ""), getattr(chunk.metadata, "page_number", None), chunk.text)
            if key not in seen_chunks:
                seen_chunks.add(key)
                unique_retrieved.append(chunk)
        retrieved = unique_retrieved

        fallback = self._fallback_sections(
            _display(crop), disease_name, top.confidence, interpretation,
            parameters, data.soil.fertility_class if data.soil else None,
        )
        generated, generation_failed = self._generate_sections(
            crop=_display(crop), disease_name=disease_name,
            confidence=top.confidence, interpretation=interpretation,
            fertility_class=data.soil.fertility_class if data.soil else None,
            parameters=parameters, passages=retrieved, fallback=fallback,
        )
        concerns = [Concern(**item) for item in generated["concerns"]]

        status = (
            "retake_photo" if interpretation == "photo_needed" else
            "needs_attention" if interpretation in {"suspected", "possible"} or limited else
            "looks_healthy"
        )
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
                disease=generated["assessment_disease"],
                soil_limitations=soil_limitations,
                coexistence=generated["assessment_coexistence"],
            ),
            concerns=concerns,
            actions=Actions(
                disease_management=generated["disease_management"],
                soil_nutrient_management=generated["soil_nutrient_management"],
            ),
            soil_fertility_class=data.soil.fertility_class if data.soil else None,
            soil_results=parameters,
            follow_up=generated["follow_up"],
            sources=self._sources(retrieved),
            missing_guidance=[],
            guidance_note=(
                (
                    "The LLM did not return usable content; conservative general guidance is shown and is not source-verified because no matching passages were retrieved."
                    if generation_failed else
                    "Guidance is general and not source-verified because no matching passages were retrieved."
                ) if not retrieved else
                "The LLM did not return usable content; conservative general guidance is shown."
                if generation_failed else
                "Retrieved passages are listed as supporting context; model screening is not a confirmed diagnosis."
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
        if parameter.casefold() in {"ec", "electrical conductivity"}:
            return f"{status.title()} soil salinity"
        if status in {"low", "marginal"}:
            return f"{status.title()} {parameter} availability"
        return f"{parameter} marked {status}"
