"""Audio transcription helpers for the Scribe worker."""

import logging
from pathlib import Path
from typing import Any

from db import get_settings
from worker_events import Emit, emit_worker_step

logger = logging.getLogger(__name__)

AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg"}
TRANSCRIPTION_ERROR = "I couldn't transcribe this audio file."


def transcribe_audio(file_path: str, model_name: str) -> str:
    """Transcribe one audio file on CPU and return its recognized speech."""
    try:
        from faster_whisper import WhisperModel

        from whisper_actions import WHISPER_CACHE_DIR

        model = WhisperModel(
            model_name,
            device="cpu",
            compute_type="int8",
            download_root=str(WHISPER_CACHE_DIR),
        )
        segments, _ = model.transcribe(file_path, beam_size=5)
        transcript = "".join(segment.text for segment in segments).strip()
        if not transcript:
            logger.info("No speech was recognized in audio file %s.", file_path)
            return TRANSCRIPTION_ERROR
        return transcript
    except Exception:
        logger.exception("Could not transcribe audio file %s.", file_path)
        return TRANSCRIPTION_ERROR


def _is_audio_attachment(attachment: dict[str, object]) -> bool:
    path = attachment.get("path")
    file_type = attachment.get("type")
    extension = Path(path).suffix.lower() if isinstance(path, str) else ""
    typed_extension = (
        file_type.lower().strip()
        if isinstance(file_type, str)
        else ""
    )
    return extension in AUDIO_EXTENSIONS or typed_extension in {
        extension.removeprefix(".") for extension in AUDIO_EXTENSIONS
    }


def transcribe_attachments(
    attachments: list[dict[str, object]],
    emit: Emit,
    req_id: Any,
) -> tuple[str | None, str | None]:
    """Transcribe routed audio attachments, returning text or a calm error."""
    audio_attachments = [
        attachment
        for attachment in attachments
        if _is_audio_attachment(attachment)
    ]
    if not audio_attachments:
        return None, None

    try:
        settings = get_settings()
    except Exception:
        logger.exception("Could not read the Scribe worker settings.")
        return None, TRANSCRIPTION_ERROR

    if settings.get("enable_worker_routing", "true") != "true":
        return None, "Audio transcription is unavailable while worker routing is disabled."

    configured_model = settings.get("worker_scribe_model", "base")
    model_name = (
        configured_model.strip()
        if isinstance(configured_model, str) and configured_model.strip()
        else "base"
    )
    emit_worker_step(emit, req_id, "Scribe", "Transcribing audio...")

    transcripts: list[str] = []
    for attachment in audio_attachments:
        file_path = attachment.get("path")
        if not isinstance(file_path, str) or not file_path:
            logger.error("An audio attachment is missing its saved file path.")
            return None, TRANSCRIPTION_ERROR
        transcript = transcribe_audio(file_path, model_name)
        if transcript == TRANSCRIPTION_ERROR:
            return None, TRANSCRIPTION_ERROR
        name = attachment.get("name")
        label = name.strip() if isinstance(name, str) and name.strip() else "Audio"
        transcripts.append(f"{label}:\n{transcript}")

    return "\n\n".join(transcripts), None
