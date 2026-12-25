import re

from httpx import ConnectError as HttpxConnectError
from ollama._types import ResponseError


OLLAMA_OFFLINE_MESSAGE = (
    "Ollama is offline. Please ensure the Ollama app is running and try again."
)
OLLAMA_MEMORY_MESSAGE = (
    "Model crashed due to memory limits. Try switching to Fast mode."
)
OLLAMA_UNEXPECTED_MESSAGE = (
    "An unexpected error occurred while generating the response."
)


def ollama_offline_error() -> dict[str, str]:
    return {
        "error": "ollama_offline",
        "message": OLLAMA_OFFLINE_MESSAGE,
    }


def ollama_generation_error_payload(error: Exception) -> dict[str, object]:
    """Return user-facing details for an Ollama response-generation failure."""
    detail = str(error).lower()
    if (
        isinstance(error, (ConnectionError, HttpxConnectError))
        or "connection refused" in detail
        or "connecterror" in detail
        or "failed to connect" in detail
        or "all connection attempts failed" in detail
    ):
        return {
            "bucket": "network",
            "message": OLLAMA_OFFLINE_MESSAGE,
            "action": {"kind": "retry", "label": "Retry"},
        }
    if isinstance(error, ResponseError) and (
        "out of memory" in detail or re.search(r"\boom\b", detail)
    ):
        return {
            "bucket": "gpu",
            "message": OLLAMA_MEMORY_MESSAGE,
            "action": {"kind": "open_settings", "label": "Open Settings"},
        }
    return {
        "bucket": "file",
        "message": OLLAMA_UNEXPECTED_MESSAGE,
        "action": {"kind": "open_logs", "label": "Open Logs"},
    }
