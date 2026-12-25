from collections.abc import Callable
import logging

from dispatch_admin_helpers import (
    backup_database,
    get_saved_files,
    memory_files_directory,
    restore_database,
    save_memory_file,
)
from dispatch_runtime import (
    clear_semantic_cache,
    get_connection,
    session_logger,
    shutil,
)
from dispatch_workspace_admin import handle_workspace_admin


def handle_log_frontend_error(
    action: object,
    req: dict[str, object],
    send_response: Callable[[dict[str, object]], None],
) -> bool:
    if action != "log_frontend_error":
        return False

    logger = logging.getLogger("frontend_error")
    error_msg = req.get("message", "Unknown")
    stack = req.get("stack", "No stack")
    component = req.get("componentStack", "No component stack")
    logger.error(
        "[REACT CRASH] %s\nStack:\n%s\nComponent:\n%s",
        error_msg,
        stack,
        component,
    )
    send_response(
        {
            "type": "response",
            "id": req.get("id"),
            "data": {"success": True},
        }
    )
    return True


def handle_admin(
    action: object,
    req: dict[str, object],
    send_response: Callable[[dict[str, object]], None],
) -> bool:
    if not isinstance(action, str):
        return False
    req_id = req.get("id")
    if handle_workspace_admin(action, req, send_response):
        return True
    if action == "ping":
        send_response({"type": "response", "id": req_id, "data": {"message": "pong"}})
        return True
    if action == "get_saved_files":
        send_response({"type": "response", "id": req_id, "data": get_saved_files()})
        return True
    if action == "get_diagnostics":
        app_version = req.get("app_version")
        hardware = req.get("hardware")
        if not isinstance(app_version, str) or not app_version.strip():
            raise ValueError("The app version is required.")
        if not isinstance(hardware, dict):
            raise ValueError("Hardware information is required.")
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": session_logger.get_diagnostics(app_version.strip(), hardware),
            }
        )
        return True
    if action == "clear_semantic_cache":
        clear_semantic_cache()
        send_response({"type": "response", "id": req_id, "data": {"success": True}})
        return True
    if action == "backup_database":
        target_path = req.get("target_path")
        if not isinstance(target_path, str) or not target_path.strip():
            raise ValueError("A backup target path is required.")
        send_response(
            {"type": "response", "id": req_id, "data": backup_database(target_path)}
        )
        return True
    if action == "restore_database":
        source_path = req.get("source_path")
        if not isinstance(source_path, str):
            raise ValueError("The database backup path must be a string.")
        send_response(
            {"type": "response", "id": req_id, "data": restore_database(source_path)}
        )
        return True
    if action == "save_memory_file":
        file_path = req.get("file_path")
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError("The file path is required.")
        send_response(
            {"type": "response", "id": req_id, "data": save_memory_file(file_path)}
        )
        return True
    if action == "delete_memory":
        categories = req.get("categories")
        if not isinstance(categories, list) or not all(
            isinstance(category, str) for category in categories
        ):
            raise ValueError("The categories value must be a list of strings.")
        selected = set(categories)
        unknown = selected - {"files", "chats"}
        if unknown:
            raise ValueError(f"Unknown memory categories: {', '.join(sorted(unknown))}")
        if "files" in selected:
            files_directory = memory_files_directory()
            for path in files_directory.iterdir():
                if path.is_file():
                    path.unlink()
                elif path.is_dir():
                    shutil.rmtree(path)
        if "chats" in selected:
            with get_connection() as conn:
                conn.execute("DELETE FROM messages")
                conn.execute("DELETE FROM chats")
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {"success": True, "categories": sorted(selected)},
            }
        )
        return True
    return False
