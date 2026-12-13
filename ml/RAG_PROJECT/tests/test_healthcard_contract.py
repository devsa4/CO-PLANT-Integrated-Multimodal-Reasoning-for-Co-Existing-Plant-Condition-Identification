"""Contract and deterministic healthcard builder tests; no model or vector DB needed."""
import unittest
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import ValidationError

from RAG_PROJECT.healthcard import HealthcardBuilder, LabelMapper
from RAG_PROJECT.healthcard.schema import HealthcardInput
from RAG_PROJECT.healthcard.render import to_markdown


class EmptyRAG:
    def __init__(self, response=None):
        self.llm = SimpleNamespace(generate_text=lambda prompt, system=None: response or "")

    def list_documents(self):
        return []


class FailingLLM:
    def generate_text(self, prompt, system=None):
        raise ConnectionError("cloud request failed")


class EvidenceRAG:
    def __init__(self):
        self.chunk = SimpleNamespace(
            text="Early blight causes dark leaf lesions.",
            metadata=SimpleNamespace(
                disease="early_blight",
                topic="symptoms",
                doc_name="tomato_guidance.pdf",
                page_number=12,
                organisation="Agriculture Department",
                year=2020,
                source_url="https://example.org/tomato-guidance",
            ),
            similarity_score=0.9,
        )
        self.retriever = SimpleNamespace(
            retrieve=lambda *args, **kwargs: [self.chunk]
        )
        self.llm = FailingLLM()

    def list_documents(self):
        return [{
            "doc_name": "tomato_guidance.pdf",
            "crop": "tomato",
            "topic_tags": "symptoms|disease_management",
        }]


class HealthcardContractTests(unittest.TestCase):
    def setUp(self):
        self.builder = HealthcardBuilder(EmptyRAG())

    def test_input_accepts_optional_soil_and_maps_plantvillage_label(self):
        data = HealthcardInput.model_validate({
            "report_id": "rep-1",
            "crop": "Tomatoes",
            "visual": {"predictions": [
                {"disease": "Tomato___Early_blight", "confidence": 0.88}
            ]},
        })
        card = self.builder.build(data)
        self.assertEqual(card["crop"], "tomato")
        self.assertEqual(card["diagnosis"]["disease"], "Early Blight")
        self.assertEqual(card["diagnosis"]["interpretation"], "suspected")
        self.assertIn("measurements were provided", card["assessment"]["coexistence"])

    def test_confidence_below_threshold_requests_new_photo(self):
        card = self.builder.build({
            "report_id": "rep-2",
            "crop": "tomato",
            "visual": {"predictions": [{"disease": "early_blight", "confidence": 0.49}]},
        })
        self.assertEqual(card["status"], "retake_photo")
        self.assertEqual(card["diagnosis"]["interpretation"], "photo_needed")

    def test_healthy_prediction_and_soil_limitations_are_separate(self):
        card = self.builder.build({
            "report_id": "rep-3",
            "crop": "tomato",
            "visual": {"predictions": [{"disease": "healthy", "confidence": 0.95}]},
            "soil": {"fertility_class": "fertile", "parameters": [
                {"name": "nitrogen", "value": 12, "unit": "mg/kg", "status": "low"}
            ]},
        })
        self.assertEqual(card["diagnosis"]["interpretation"], "healthy")
        self.assertEqual(card["soil_results"][0]["name"], "nitrogen")
        self.assertEqual(card["status"], "needs_attention")
        self.assertEqual(card["assessment"]["soil_limitations"], ["nitrogen: low"])
        self.assertIn("do not establish", card["assessment"]["coexistence"])

    def test_no_retrieval_still_generates_all_sections_and_labels_general_guidance(self):
        prompt_seen = []
        response = json.dumps({
            "assessment_disease": "The scan flags possible Early Blight; it is not confirmed.",
            "assessment_coexistence": "No soil measurements were supplied, so soil status cannot be assessed.",
            "concerns": [{"title": "Possible Early Blight", "note": "Model screening result only."}],
            "disease_management": ["Inspect several leaves and record visible changes."],
            "soil_nutrient_management": ["Consider a soil test before changing fertilizer use."],
            "follow_up": "Photograph the same plants again in a few days.",
        })
        rag = EmptyRAG(response)
        call_seen = []
        rag.llm = SimpleNamespace(generate_text=lambda prompt, system=None: (prompt_seen.append(prompt), call_seen.append(system), response)[-1])
        card = HealthcardBuilder(rag).build({
            "report_id": "rep-4",
            "crop": "tomato",
            "visual": {"predictions": [{"disease": "early_blight", "confidence": 0.9}]},
        })
        self.assertEqual(card["sources"], [])
        self.assertTrue(card["concerns"])
        self.assertTrue(card["actions"]["disease_management"])
        self.assertTrue(card["actions"]["soil_nutrient_management"])
        self.assertTrue(card["follow_up"])
        self.assertIn("not source-verified", card["guidance_note"])
        self.assertIn('"predicted_disease": "Early Blight"', prompt_seen[0])
        self.assertIn("when no passages are available", call_seen[0])

    def test_llm_failure_uses_safe_fallback_and_keeps_sections_nonempty(self):
        class FailingRAG(EmptyRAG):
            def __init__(self):
                self.llm = FailingLLM()

        builder = HealthcardBuilder(FailingRAG())
        with self.assertLogs("RAG_PROJECT.healthcard.builder", level="ERROR"):
            card = builder.build({
                "report_id": "rep-fallback",
                "crop": "tomato",
                "visual": {"predictions": [{"disease": "early_blight", "confidence": 0.91}]},
            })
        self.assertTrue(card["concerns"])
        self.assertTrue(card["actions"]["disease_management"])
        self.assertTrue(card["actions"]["soil_nutrient_management"])
        self.assertTrue(card["follow_up"])
        self.assertIn("LLM did not return usable content", card["guidance_note"])

    def test_empty_llm_response_uses_safe_fallback(self):
        builder = HealthcardBuilder(EmptyRAG(response="  "))
        card = builder.build({
            "report_id": "rep-empty-llm",
            "crop": "tomato",
            "visual": {"predictions": [{"disease": "early_blight", "confidence": 0.9}]},
        })
        self.assertTrue(card["concerns"])
        self.assertTrue(card["actions"]["disease_management"])
        self.assertTrue(card["actions"]["soil_nutrient_management"])
        self.assertTrue(card["follow_up"])

    def test_missing_soil_explained_without_inventing_soil_findings(self):
        prompt_seen = []
        response = json.dumps({
            "assessment_disease": "The scan flagged possible Early Blight; this is not confirmed.",
            "assessment_coexistence": "No soil measurements were supplied, so no soil assessment is possible.",
            "concerns": [{"title": "Possible Early Blight", "note": "Screening result only."}],
            "disease_management": ["Inspect leaves and record changes."],
            "soil_nutrient_management": ["Consider a soil test before changing fertilizer use."],
            "follow_up": "Recheck and photograph the plants in a few days.",
        })
        rag = EmptyRAG(response)
        rag.llm = SimpleNamespace(generate_text=lambda prompt, system=None: (prompt_seen.append(prompt) or response))
        card = HealthcardBuilder(rag).build({
            "report_id": "rep-no-soil",
            "crop": "tomato",
            "visual": {"predictions": [{"disease": "early_blight", "confidence": 0.9}]},
        })
        self.assertIn("No soil measurements were supplied", card["assessment"]["coexistence"])
        self.assertTrue(card["actions"]["soil_nutrient_management"])
        self.assertIn('"soil": {"fertility_class": null, "parameters": []}', prompt_seen[0])

    def test_normal_llm_response_populates_every_section_and_receives_direct_inputs(self):
        response = json.dumps({
            "assessment_disease": "The scan flags possible Early Blight with screening confidence 0.90; this is not confirmation.",
            "assessment_coexistence": "Soil values are included separately and do not establish a cause for the leaf result.",
            "concerns": [{"title": "Possible Early Blight", "note": "The image screening result needs field confirmation."}],
            "disease_management": ["Inspect several leaves and record any similar patterns."],
            "soil_nutrient_management": ["Use the reported pH and nutrient statuses with the laboratory recommendation."],
            "follow_up": "Photograph the same plants again in several days and compare changes.",
        })
        seen = []
        rag = EmptyRAG()
        rag.llm = SimpleNamespace(generate_text=lambda prompt, system=None: (seen.append(prompt) or response))
        card = HealthcardBuilder(rag).build({
            "report_id": "rep-normal",
            "crop": "tomato",
            "visual": {"predictions": [{"disease": "early_blight", "confidence": 0.9}]},
            "soil": {"fertility_class": "moderate", "parameters": [
                {"name": "pH", "value": 6.8, "unit": "", "status": "adequate"},
            ]},
        })
        self.assertIn("Possible Early Blight", card["concerns"][0]["title"])
        self.assertIn("laboratory recommendation", card["actions"]["soil_nutrient_management"][0])
        self.assertIn('"predicted_disease": "Early Blight"', seen[0])
        self.assertIn('"value": 6.8', seen[0])
        self.assertTrue(card["follow_up"])

    def test_retrieved_sources_remain_visible_when_cloud_generation_fails(self):
        builder = HealthcardBuilder(EvidenceRAG())
        with self.assertLogs("RAG_PROJECT.healthcard.builder", level="ERROR"):
            card = builder.build({
                "report_id": "rep-cloud-error",
                "crop": "tomato",
                "visual": {"predictions": [
                    {"disease": "early_blight", "confidence": 0.9}
                ]},
            })

        self.assertEqual(len(card["sources"]), 1)
        self.assertEqual(card["sources"][0]["document"], "tomato_guidance.pdf")
        self.assertTrue(card["actions"]["disease_management"])
        self.assertTrue(card["actions"]["soil_nutrient_management"])

    def test_healthcard_shows_at_most_three_best_unique_sources(self):
        builder = self.builder

        def chunk(document, page, passage, score):
            return SimpleNamespace(
                text=passage,
                similarity_score=score,
                metadata=SimpleNamespace(
                    doc_name=document,
                    page_number=page,
                    organisation=None,
                    organization=None,
                    year=None,
                    source_url=None,
                ),
            )

        sources = builder._sources([
            chunk("a.pdf", 1, "same passage", 0.95),
            chunk("a.pdf", 1, "same passage", 0.90),
            chunk("b.pdf", 2, "second passage", 0.85),
            chunk("c.pdf", 3, "third passage", 0.80),
            chunk("d.pdf", 4, "fourth passage", 0.75),
        ])

        self.assertEqual(len(sources), 3)
        self.assertEqual(
            [(source.document, source.passage) for source in sources],
            [
                ("a.pdf", "same passage"),
                ("b.pdf", "second passage"),
                ("c.pdf", "third passage"),
            ],
        )

    def test_exact_disease_topic_passages_beat_higher_scoring_untagged_chunks(self):
        tagged = SimpleNamespace(
            text="Early blight guidance: remove infected leaves.",
            metadata=SimpleNamespace(
                disease="early_blight",
                topic="disease_management",
            ),
            similarity_score=0.69,
        )
        untagged = SimpleNamespace(
            text="Unrelated tomato pest management passage.",
            metadata=SimpleNamespace(disease="", topic=""),
            similarity_score=0.90,
        )

        class TaggedRetriever:
            def retrieve(self, query, top_k, filter_doc_name):
                return [tagged if filter_doc_name == "reviewed" else untagged]

        class TaggedRAG:
            retriever = TaggedRetriever()

            def list_documents(self):
                return [
                    {
                        "doc_name": "reviewed",
                        "crop": "tomato",
                        "topic_tags": "disease_management",
                    },
                    {
                        "doc_name": "full_pdf",
                        "crop": "tomato",
                        "topic_tags": "disease_management",
                    },
                ]

        builder = HealthcardBuilder(TaggedRAG())
        hits = builder._search(
            "management of Early Blight",
            "tomato",
            disease="early_blight",
            topic="disease_management",
        )

        self.assertEqual(hits, [tagged])

    def test_limited_sources_cover_disease_and_soil_guidance(self):
        def chunk(document, topic, score):
            return SimpleNamespace(
                text=f"{topic} evidence",
                similarity_score=score,
                metadata=SimpleNamespace(
                    doc_name=document,
                    page_number=1,
                    organisation=None,
                    organization=None,
                    year=None,
                    source_url=None,
                    topic=topic,
                ),
            )

        sources = self.builder._sources([
            chunk("symptoms.pdf", "symptoms", 0.95),
            chunk("symptoms2.pdf", "symptoms", 0.94),
            chunk("disease.pdf", "disease_management", 0.7),
            chunk("soil.pdf", "soil_management", 0.6),
        ])

        self.assertEqual(len(sources), 3)
        self.assertEqual(
            {source.document for source in sources},
            {"symptoms.pdf", "disease.pdf", "soil.pdf"},
        )

    def test_action_parser_accepts_bullets_numbered_lists_and_plain_prose(self):
        builder = self.builder
        evidence = [object()]

        with patch.object(
            builder, "_ask",
            return_value="<think>internal reasoning</think>\n"
                         "1. Remove infected leaves.\n"
                         "2. Keep the canopy ventilated.",
        ):
            numbered = builder._bullets(
                "actions", evidence, [], "disease management", []
            )
        self.assertEqual(
            numbered,
            ["Remove infected leaves.", "Keep the canopy ventilated."],
        )

        with patch.object(
            builder, "_ask",
            return_value="Remove infected leaves and crop debris.",
        ):
            prose = builder._bullets(
                "actions", evidence, [], "disease management", []
            )
        self.assertEqual(prose, ["Remove infected leaves and crop debris."])

    def test_actions_fall_back_to_tagged_rag_evidence_when_llm_returns_none(self):
        builder = self.builder
        evidence = [SimpleNamespace(
            text=(
                "Crop rotation with a non-solanaceous host can reduce inoculum. "
                "Collect healthy seeds only from disease-free fruits. "
                "Summer ploughing helps desiccate infected plant parts."
            ),
            metadata=SimpleNamespace(topic="disease_management"),
        )]
        fallback_topics = []
        missing = []

        with patch.object(builder, "_ask", return_value="NONE"):
            actions = builder._bullets(
                "actions",
                evidence,
                missing,
                "disease management: Early Blight",
                fallback_topics,
            )

        self.assertEqual(len(actions), 3)
        self.assertIn("Collect healthy seeds", actions[1])
        self.assertEqual(fallback_topics, ["disease management: Early Blight"])
        self.assertEqual(missing, [])

    def test_invalid_confidence_and_soil_status_are_rejected(self):
        with self.assertRaises(ValidationError):
            HealthcardInput.model_validate({
                "report_id": "bad", "crop": "tomato",
                "visual": {"predictions": [{"disease": "x", "confidence": 1.1}]},
            })
        with self.assertRaises(ValidationError):
            HealthcardInput.model_validate({
                "report_id": "bad", "crop": "tomato",
                "visual": {"predictions": [{"disease": "x", "confidence": 0.9}]},
                "soil": {"fertility_class": "unknown", "parameters": [
                    {"name": "nitrogen", "value": 1, "status": "unknown"}
                ]},
            })

    def test_plantvillage_38_labels_all_map_to_canonical_crop_and_condition(self):
        root = Path(__file__).resolve().parents[1]
        coverage = json.loads((root / "knowledge_base" / "plantvillage_coverage.json").read_text(encoding="utf-8"))
        mapper = LabelMapper(root / "healthcard" / "label_mapping.json")
        labels = coverage["labels"]
        self.assertEqual(len(labels), 38)
        self.assertEqual(len({item["class_label"] for item in labels}), 38)
        for item in labels:
            with self.subTest(label=item["class_label"]):
                self.assertEqual(mapper.crop(item["class_label"].split("___", 1)[0]), item["crop"])
                self.assertEqual(mapper.disease(item["class_label"]), item["disease"])

    def test_active_manifest_has_local_sources_and_cited_passages(self):
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads((root / "knowledge_base" / "manifest.json").read_text(encoding="utf-8"))
        self.assertIn("PlantVillage", manifest["knowledge_scope"])
        self.assertIn("kstate_gray_leaf_spot_corn", {source["id"] for source in manifest["documents"]})
        soil_sources = [source for source in manifest["documents"] if source["crop"] == "soil"]
        self.assertGreaterEqual(len(soil_sources), 4)
        for source in manifest["documents"]:
            with self.subTest(document=source["id"]):
                self.assertTrue((root / "knowledge_base" / source["local_file"]).is_file())
                self.assertTrue(source["passages"])
                for passage in source["passages"]:
                    if passage["page"] is None:
                        self.assertNotEqual(Path(source["local_file"]).suffix.lower(), ".pdf")
                    else:
                        self.assertGreater(passage["page"], 0)

    def test_full_pdf_index_covers_every_local_pdf(self):
        root = Path(__file__).resolve().parents[1]
        kb = root / "knowledge_base"
        catalog = json.loads((kb / "source_catalog.json").read_text(encoding="utf-8"))
        full_index = json.loads((kb / "full_pdf_index.json").read_text(encoding="utf-8"))
        local_paths = {
            Path(source.get("local_pdf") or source.get("local_file", "")).as_posix().casefold()
            for source in catalog["documents"]
        }
        pdf_paths = {path.relative_to(kb).as_posix().casefold() for path in kb.rglob("*.pdf")}
        indexed_paths = {entry["file"].casefold() for entry in full_index["documents"]}
        self.assertEqual(pdf_paths, indexed_paths)
        self.assertTrue(pdf_paths.issubset(local_paths))
        self.assertEqual(full_index["pdf_count"], len(pdf_paths))
        self.assertEqual(full_index["chunks_stored"], sum(item["chunks"] for item in full_index["documents"]))
        self.assertEqual(full_index["pages_ocr_attempted"], 48)
        self.assertEqual(full_index["pages_ocr"], 11)
        self.assertEqual(len(full_index["pages_without_text"]), 37)

    def test_healthcard_preserves_soil_values_and_farmer_concern_titles(self):
        card = self.builder.build({
            "report_id": "rep-soil",
            "crop": "tomato",
            "visual": {"predictions": [{"disease": "healthy", "confidence": 0.95}]},
            "soil": {"fertility_class": "fertile", "parameters": [
                {"name": "Nitrogen", "value": 180, "unit": "kg/ha", "status": "low"},
                {"name": "pH", "value": 8.1, "unit": "", "status": "alkaline"},
            ]},
        })
        self.assertEqual(card["soil_results"][0]["value"], 180)
        self.assertEqual(card["soil_results"][0]["status"], "low")
        self.assertEqual(card["concerns"][0]["title"], "Low Nitrogen availability")
        self.assertEqual(card["concerns"][1]["title"], "Alkaline soil conditions")
        preview = to_markdown(card)
        self.assertIn("## 1. Soil test results", preview)
        self.assertIn("| Nitrogen | 180 kg/ha | Low |", preview)
        self.assertIn("## 2. Integrated AI assessment", preview)

    def test_future_crop_disease_aliases_use_crop_context(self):
        root = Path(__file__).resolve().parents[1]
        mapper = LabelMapper(root / "healthcard" / "label_mapping.json")
        self.assertEqual(mapper.disease("rust", "soybean"), "soybean_rust")
        self.assertEqual(mapper.disease("anthracnose", "blueberry"), "blueberry_anthracnose")


if __name__ == "__main__":
    unittest.main()
