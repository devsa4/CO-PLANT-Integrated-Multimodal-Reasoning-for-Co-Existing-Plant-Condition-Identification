import unittest
import importlib
from unittest.mock import patch


class EmptyRAG:
    def list_documents(self):
        return []


with patch("RAG_PROJECT.pipeline.RAGPipeline", return_value=EmptyRAG()):
    webapp_module = importlib.import_module("RAG_PROJECT.webapp.app")


class HealthcardEndpointTests(unittest.TestCase):
    def setUp(self):
        self.original_rag = webapp_module.rag
        webapp_module.rag = EmptyRAG()
        self.client = webapp_module.app.test_client()

    def tearDown(self):
        webapp_module.rag = self.original_rag

    def test_report_endpoint_returns_healthcard_json(self):
        response = self.client.post("/report", json={
            "report_id": "api-test",
            "crop": "tomato",
            "visual": {"predictions": [
                {"disease": "early_blight", "confidence": 0.9}
            ]},
        })

        self.assertEqual(response.status_code, 200)
        card = response.get_json()
        self.assertEqual(card["report_id"], "api-test")
        self.assertEqual(card["diagnosis"]["disease"], "Early Blight")

    def test_report_endpoint_rejects_invalid_report(self):
        response = self.client.post("/report", json={"report_id": "incomplete"})

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["error"], "Invalid model report.")

    def test_report_endpoint_rejects_non_json_body(self):
        response = self.client.post(
            "/report",
            data="not json",
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json()["error"],
            "Request body must be a JSON object.",
        )


if __name__ == "__main__":
    unittest.main()
