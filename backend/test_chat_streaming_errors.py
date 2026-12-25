import unittest
from unittest.mock import patch

from ollama._types import ResponseError

from chat_streaming import stream_answer
from chat_engine import run_deep_think
from dispatch_chat_generation import run_chat_generation
from document_qa import _supervisor_attachment_call
from document_vision import LOCAL_MODEL_FAILURE, scout_image_call
from ollama_errors import (
    OLLAMA_MEMORY_MESSAGE,
    OLLAMA_OFFLINE_MESSAGE,
    OLLAMA_UNEXPECTED_MESSAGE,
)


class ChatStreamingErrorTests(unittest.TestCase):
    def test_failed_ollama_stream_emits_structured_error(self):
        events = []
        with patch(
            "chat_streaming.ollama.chat",
            side_effect=RuntimeError("model not found"),
        ):
            answer = stream_answer(
                model="missing-model",
                messages=[],
                think=False,
                emit=events.append,
                req_id="request-1",
            )

        self.assertEqual(answer, OLLAMA_UNEXPECTED_MESSAGE)
        error_event = next(event for event in events if event["type"] == "error")
        self.assertEqual(error_event["id"], "request-1")
        self.assertEqual(error_event["payload"]["bucket"], "file")
        self.assertEqual(error_event["payload"]["message"], OLLAMA_UNEXPECTED_MESSAGE)

    def test_connection_refused_uses_offline_message(self):
        events = []
        with patch(
            "chat_streaming.ollama.chat",
            side_effect=ConnectionError("connection refused"),
        ):
            answer = stream_answer(
                model="local-model",
                messages=[],
                think=False,
                emit=events.append,
                req_id="offline-request",
            )

        self.assertEqual(answer, OLLAMA_OFFLINE_MESSAGE)
        error_event = next(event for event in events if event["type"] == "error")
        self.assertEqual(error_event["payload"]["message"], OLLAMA_OFFLINE_MESSAGE)

    def test_response_error_oom_uses_memory_message(self):
        events = []
        with patch(
            "chat_streaming.ollama.chat",
            side_effect=ResponseError("out of memory", 500),
        ):
            answer = stream_answer(
                model="local-model",
                messages=[],
                think=False,
                emit=events.append,
                req_id="oom-request",
            )

        self.assertEqual(answer, OLLAMA_MEMORY_MESSAGE)
        error_event = next(event for event in events if event["type"] == "error")
        self.assertEqual(error_event["payload"]["bucket"], "gpu")
        self.assertEqual(error_event["payload"]["message"], OLLAMA_MEMORY_MESSAGE)

    def test_deep_think_offline_uses_offline_message(self):
        events = []
        with (
            patch(
                "chat_engine._stream_call",
                side_effect=ConnectionError("connection refused"),
            ),
            patch(
                "chat_streaming.ollama.chat",
                side_effect=ConnectionError("connection refused"),
            ),
        ):
            answer = run_deep_think(
                model="local-model",
                messages=[{"role": "system", "content": "system prompt"}],
                emit=events.append,
                req_id="deep-think-offline",
            )

        self.assertEqual(answer, OLLAMA_OFFLINE_MESSAGE)
        error_event = next(event for event in events if event["type"] == "error")
        self.assertEqual(error_event["payload"]["message"], OLLAMA_OFFLINE_MESSAGE)

    def test_failed_document_call_emits_structured_error(self):
        events = []
        with patch(
            "document_qa.ollama.chat",
            side_effect=RuntimeError("model not found"),
        ):
            answer = _supervisor_attachment_call(
                model="missing-model",
                question="question",
                context="document",
                image_attachments=[],
                emit=events.append,
                req_id="request-document",
            )

        self.assertEqual(answer, LOCAL_MODEL_FAILURE)
        self.assertEqual(events[0]["type"], "error")
        self.assertEqual(events[0]["id"], "request-document")

    def test_failed_vision_call_emits_structured_error(self):
        events = []
        with patch(
            "document_vision.ollama.chat",
            side_effect=RuntimeError("model not found"),
        ):
            answer = scout_image_call(
                model="missing-model",
                question="question",
                image_attachments=[{"data": "image-data"}],
                emit=events.append,
                req_id="request-vision",
            )

        self.assertEqual(answer, LOCAL_MODEL_FAILURE)
        self.assertEqual(events[0]["type"], "error")
        self.assertEqual(events[0]["id"], "request-vision")

    def test_failed_ollama_stream_emits_error_and_chat_done(self):
        events = []

        def run_chat_with_failed_stream(**kwargs):
            answer = stream_answer(
                model="missing-model",
                messages=[],
                think=False,
                emit=kwargs["emit"],
                req_id=kwargs["req_id"],
            )
            return {
                "answer": answer,
                "sources": [],
                "plant_data": [],
                "site_data": None,
                "thinking": "",
            }

        with (
            patch(
                "dispatch_chat_generation.run_chat",
                side_effect=run_chat_with_failed_stream,
            ),
            patch(
                "chat_streaming.ollama.chat",
                side_effect=RuntimeError("model not found"),
            ),
            patch("dispatch_chat_generation.save_message"),
            patch("dispatch_chat_generation.clear_scratchpad"),
        ):
            run_chat_generation(
                req_id="request-2",
                send_response=events.append,
                chat_id="chat-1",
                messages=[],
                model="missing-model",
                prompt_content="question",
                modes={},
                saved_attachments=[],
                document_chunks=[],
                image_attachments=[],
                skill=None,
                template_type=None,
                template_id=None,
                budget={"max_law_articles": 1, "max_plants": 1, "num_predict": 1, "extractive": False},
                temperature=0.1,
                num_ctx=1024,
                persona="",
                keep_alive="5m",
                assistant_parent_id=None,
                user_message_content="question",
                user_message={},
                chat_title="Chat",
                should_generate_title=False,
                cache_lookup_allowed=False,
                cache_embedding=None,
            )

        self.assertTrue(any(event["type"] == "error" for event in events))
        self.assertEqual(events[-1]["type"], "chat_done")
        self.assertEqual(events[-1]["id"], "request-2")


if __name__ == "__main__":
    unittest.main()
