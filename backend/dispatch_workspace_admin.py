from dispatch_runtime import (
    Path,
    add_chat_to_project,
    get_connection,
    persist_project,
    remove_project,
    rename_chat,
    rename_project,
    set_chat_pinned,
    set_project_pinned,
    shutil,
)


def handle_workspace_admin(action, req, send_response) -> bool:
    if not isinstance(action, str):
        return False
    req_id = req.get("id")
    if action == "get_projects":
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, name, created_at, is_pinned FROM projects ORDER BY is_pinned DESC, created_at DESC"
            ).fetchall()
        projects = [
            {
                "id": row["id"],
                "name": row["name"],
                "date": row["created_at"],
                "is_pinned": bool(row["is_pinned"]),
            }
            for row in rows
        ]
        send_response({"type": "projects", "id": req_id, "data": projects})
        return True
    if action == "get_chats":
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, title, project_id, created_at, is_pinned FROM chats ORDER BY is_pinned DESC, created_at DESC"
            ).fetchall()
        chats = [
            {
                "id": row["id"],
                "title": row["title"],
                "project_id": row["project_id"],
                "created_at": row["created_at"],
                "is_pinned": bool(row["is_pinned"]),
            }
            for row in rows
        ]
        send_response({"type": "chats", "id": req_id, "data": chats})
        return True
    if action == "delete_chat":
        chat_id = req.get("chat_id")
        if not isinstance(chat_id, str):
            raise ValueError("The chat_id must be a string.")
        with get_connection() as conn:
            conn.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
            conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {"success": True, "chat_id": chat_id},
            }
        )
        return True
    if action in ("pin_chat", "pin_project"):
        item_id = req.get("chat_id" if action == "pin_chat" else "project_id")
        is_pinned = req.get("is_pinned")
        if not isinstance(item_id, str) or not item_id.strip():
            raise ValueError("The item id must be a non-empty string.")
        if not isinstance(is_pinned, bool):
            raise ValueError("The is_pinned value must be boolean.")
        updated = (
            set_chat_pinned(item_id, is_pinned)
            if action == "pin_chat"
            else set_project_pinned(item_id, is_pinned)
        )
        if not updated:
            raise ValueError("The requested item was not found.")
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {"success": True, "is_pinned": is_pinned},
            }
        )
        return True
    if action in ("rename_chat", "rename_project"):
        item_id = req.get("chat_id" if action == "rename_chat" else "project_id")
        field_name = "new_title" if action == "rename_chat" else "new_name"
        new_name = req.get(field_name)
        if not isinstance(item_id, str) or not item_id.strip():
            raise ValueError("The item id must be a non-empty string.")
        if not isinstance(new_name, str) or not new_name.strip():
            raise ValueError("The new name must be a non-empty string.")
        renamed = (
            rename_chat(item_id, new_name.strip())
            if action == "rename_chat"
            else rename_project(item_id, new_name.strip())
        )
        if not renamed:
            raise ValueError("The requested item was not found.")
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {
                    "success": True,
                    "chat_id" if action == "rename_chat" else "project_id": item_id,
                    "new_title"
                    if action == "rename_chat"
                    else "new_name": new_name.strip(),
                },
            }
        )
        return True
    if action == "delete_project":
        project_id = req.get("project_id")
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("The project_id must be a non-empty string.")
        if not remove_project(project_id):
            raise ValueError("The requested project was not found.")
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {"success": True, "project_id": project_id},
            }
        )
        return True
    if action == "create_project":
        name = req.get("name")
        chat_ids = req.get("chat_ids", [])
        if not isinstance(name, str) or not name.strip():
            raise ValueError("The project name must be a non-empty string.")
        if not isinstance(chat_ids, list) or not all(
            isinstance(chat_id, str) for chat_id in chat_ids
        ):
            raise ValueError("The chat_ids value must be a list of strings.")
        project = persist_project(name.strip(), chat_ids)
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {
                    "id": project["id"],
                    "name": project["name"],
                    "date": project["created_at"],
                    "is_pinned": project["is_pinned"],
                },
            }
        )
        return True
    if action == "add_chat_to_project":
        chat_id = req.get("chat_id")
        project_id = req.get("project_id")
        if not isinstance(chat_id, str) or not chat_id.strip():
            raise ValueError("The chat_id must be a non-empty string.")
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("The project_id must be a non-empty string.")
        add_chat_to_project(chat_id, project_id)
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {"success": True, "chat_id": chat_id, "project_id": project_id},
            }
        )
        return True
    if action == "check_file_exists":
        file_path = req.get("file_path")
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError("A file_path is required.")
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": Path(file_path).expanduser().is_file(),
            }
        )
        return True
    if action == "save_generated_file":
        file_path = req.get("file_path")
        destination_path = req.get("destination_path")
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError("A generated file path is required.")
        if not isinstance(destination_path, str) or not destination_path.strip():
            raise ValueError("A destination path is required.")
        source = Path(file_path).expanduser()
        destination = Path(destination_path).expanduser()
        if not source.is_file():
            raise FileNotFoundError(f"The generated file no longer exists: {file_path}")
        shutil.copy2(source, destination)
        send_response({"type": "response", "id": req_id, "data": str(destination)})
        return True
    return False
