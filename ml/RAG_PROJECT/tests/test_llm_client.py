import json
import unittest
from unittest.mock import patch

from RAG_PROJECT.config import LLMConfig
from RAG_PROJECT.generation.llm_client import LLMClient


class FakeHTTPResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps({
            "choices": [{
                "message": {"content": "- Remove infected leaves."},
                "finish_reason": "stop",
            }]
        }).encode("utf-8")


class LLMClientTests(unittest.TestCase):
    def test_groq_gpt_oss_requests_final_answer_format(self):
        config = LLMConfig(_api_key="test-key")
        client = LLMClient(config)

        with patch(
            "RAG_PROJECT.generation.llm_client.urllib.request.urlopen",
            return_value=FakeHTTPResponse(),
        ) as urlopen:
            answer = client.generate_text("Use retrieved passages only.")

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(answer, "- Remove infected leaves.")
        self.assertEqual(payload["model"], "openai/gpt-oss-120b")
        self.assertEqual(payload["reasoning_format"], "hidden")

    def test_empty_cloud_completion_is_reported_as_error(self):
        class EmptyResponse(FakeHTTPResponse):
            def read(self):
                return json.dumps({
                    "choices": [{
                        "message": {"content": ""},
                        "finish_reason": "length",
                    }]
                }).encode("utf-8")

        client = LLMClient(LLMConfig(_api_key="test-key"))
        with patch(
            "RAG_PROJECT.generation.llm_client.urllib.request.urlopen",
            return_value=EmptyResponse(),
        ):
            with self.assertRaisesRegex(RuntimeError, "no final answer text"):
                client.generate_text("Use retrieved passages only.")


if __name__ == "__main__":
    unittest.main()
