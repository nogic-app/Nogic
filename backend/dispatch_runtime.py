import base64
import binascii
import html
import json
import logging
import math
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import ollama

import la_retriever
import librarian
import log_setup
import session_logger
import subconscious
from auto_backup import check_auto_backup
from chat_engine import generate_title_async
from chat_modes import get_chat_modes
from chat_pipeline import run_chat
from db import (
    DB_PATH,
    add_chat_to_project,
    build_active_branch,
    clear_chat_context,
    clear_semantic_cache,
    count_law_articles,
    create_database_backup,
    delete_all_prompts,
    delete_law,
    delete_plant,
    delete_prompt,
    get_all_cache_embeddings,
    get_connection,
    get_laws_metadata,
    get_messages,
    get_plants_metadata,
    get_prompts,
    get_settings,
    init_db,
    insert_cache_entry,
    insert_message,
    rebuild_law_index,
    rename_chat,
    rename_project,
    restore_database_from,
    save_message,
    save_prompt,
    save_setting,
    set_chat_pinned,
    set_project_pinned,
)
from db import (
    create_chat as persist_chat,
)
from db import (
    create_project as persist_project,
)
from db import (
    delete_project as remove_project,
)
from db_learning import (
    auto_save_prompt_if_needed,
)
from db_learning import (
    cosine_similarity as _cosine_similarity,
)
from document_processor import process_attachments
from errors import classify
from export_engine import export_chat_docx, export_chat_excel, export_chat_pdf
from gbif_api import fetch_plant_species
from gbif_request import extract_gbif_species
from intent import classify_intent
from law_ingest import backfill_recueil_sub_laws
from law_pdf import get_law_pdf_path
from law_prompts import build_law_system_prompt
from law_query import get_law_sources
from law_upload import NO_EXTRACTABLE_LAW_TEXT, add_law
from memo_templates import get_template_type
from model_actions import handle_model_action, start_speed_test
from ollama_errors import ollama_generation_error_payload, ollama_offline_error
from pdf_extraction import (
    TESSERACT_DLL_ERROR_MESSAGE,
    TesseractDependencyError,
    warn_if_tesseract_missing,
)
from plant_search import search_plants
from plant_upload import add_plant
from runtime_paths import (
    APP_DATA_ROOT,
    BUNDLED_DATA_DIR,
    DATA_DIR,
    IS_FROZEN,
    prepare_runtime_data,
)
from site_search import fetch_site_context, search_location
from system_actions import (
    check_tesseract,
    download_portable_tesseract,
    remove_tesseract,
)
from tier_config import budget_for_hardware
from weather_api import fetch_weather
from weather_request import extract_weather_location
from whisper_actions import handle_whisper_action

__all__ = [
    "APP_DATA_ROOT",
    "BUNDLED_DATA_DIR",
    "DATA_DIR",
    "DB_PATH",
    "IS_FROZEN",
    "NO_EXTRACTABLE_LAW_TEXT",
    "TESSERACT_DLL_ERROR_MESSAGE",
    "Path",
    "TesseractDependencyError",
    "_cosine_similarity",
    "add_chat_to_project",
    "add_law",
    "add_plant",
    "auto_save_prompt_if_needed",
    "backfill_recueil_sub_laws",
    "base64",
    "binascii",
    "budget_for_hardware",
    "build_active_branch",
    "build_law_system_prompt",
    "check_auto_backup",
    "check_tesseract",
    "classify",
    "classify_intent",
    "clear_chat_context",
    "clear_semantic_cache",
    "count_law_articles",
    "create_database_backup",
    "datetime",
    "delete_all_prompts",
    "delete_law",
    "delete_plant",
    "delete_prompt",
    "download_portable_tesseract",
    "emit_error",
    "export_chat_docx",
    "export_chat_excel",
    "export_chat_pdf",
    "extract_gbif_species",
    "extract_weather_location",
    "fetch_plant_species",
    "fetch_site_context",
    "fetch_weather",
    "generate_title_async",
    "get_all_cache_embeddings",
    "get_chat_modes",
    "get_connection",
    "get_law_pdf_path",
    "get_law_sources",
    "get_laws_metadata",
    "get_messages",
    "get_plants_metadata",
    "get_prompts",
    "get_settings",
    "get_template_type",
    "handle_model_action",
    "handle_whisper_action",
    "html",
    "init_db",
    "insert_cache_entry",
    "insert_message",
    "json",
    "la_retriever",
    "librarian",
    "log_setup",
    "logger",
    "logging",
    "math",
    "ollama",
    "ollama_offline_error",
    "os",
    "persist_chat",
    "persist_project",
    "prepare_runtime_data",
    "process_attachments",
    "re",
    "rebuild_law_index",
    "remove_project",
    "remove_tesseract",
    "rename_chat",
    "rename_project",
    "restore_database_from",
    "run_chat",
    "save_message",
    "save_prompt",
    "save_setting",
    "search_location",
    "search_plants",
    "session_logger",
    "set_chat_pinned",
    "set_project_pinned",
    "shutil",
    "sqlite3",
    "start_speed_test",
    "subconscious",
    "sys",
    "tempfile",
    "threading",
    "uuid4",
    "warn_if_tesseract_missing",
]

logger = logging.getLogger("main")


def emit_error(
    request_id: object,
    error: Exception,
    send_response=None,
    generation_error: bool = False,
) -> dict[str, object]:
    if generation_error:
        logger.error(
            "Chat response generation failed: %s",
            error,
            exc_info=(type(error), error, error.__traceback__),
        )
        payload = ollama_generation_error_payload(error)
    elif isinstance(error, ConnectionError):
        logger.warning("Ollama is offline: %s", error)
        payload = ollama_offline_error()
    else:
        logger.error(
            "Sidecar request failed: %s",
            error,
            exc_info=(type(error), error, error.__traceback__),
        )
        payload = classify(error)
    error_message = {
        "type": "error",
        "id": request_id,
        "error": payload.get("message", str(error)),
        "payload": payload,
    }
    if isinstance(error, ValueError) and str(error) == NO_EXTRACTABLE_LAW_TEXT:
        error_message["userMessage"] = NO_EXTRACTABLE_LAW_TEXT
    elif isinstance(error, TesseractDependencyError):
        payload["message"] = TESSERACT_DLL_ERROR_MESSAGE
        error_message["error"] = TESSERACT_DLL_ERROR_MESSAGE
        error_message["userMessage"] = TESSERACT_DLL_ERROR_MESSAGE
    elif isinstance(error, ValueError) and (
        str(error) == "Could not find a user prompt to regenerate from."
        or "already exists in the library." in str(error)
    ):
        payload["message"] = str(error)
        error_message["error"] = str(error)
        error_message["userMessage"] = str(error)
    send_response(error_message)
    return payload
