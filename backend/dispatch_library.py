from collections.abc import Callable

from dispatch_runtime import (
    DATA_DIR,
    add_law,
    add_plant,
    count_law_articles,
    delete_all_prompts,
    delete_law,
    delete_plant,
    delete_prompt,
    fetch_plant_species,
    get_connection,
    get_law_pdf_path,
    get_laws_metadata,
    get_plants_metadata,
    get_prompts,
    html,
    re,
    rebuild_law_index,
    save_prompt,
    search_plants,
    sys,
)


def search_messages(query: str) -> list[dict[str, str]]:
    if not isinstance(query, str):
        raise TypeError("The search query must be a non-empty string.")
    safe_query = re.sub("[^\\w\\s]", "", query)
    words = safe_query.split()
    if not words:
        return []
    fts_query = " ".join([*words[:-1], f"{words[-1]}*"])
    with get_connection() as conn:
        rows = conn.execute(
            "\n            SELECT\n                m.chat_id,\n                c.title AS chat_title,\n                snippet(messages_fts, 2, '<b>', '</b>', '...', 10) AS snippet\n            FROM messages_fts\n            JOIN messages m ON m.id = messages_fts.message_id\n            JOIN chats c ON c.id = m.chat_id\n            WHERE messages_fts MATCH ?\n            ORDER BY rank\n            LIMIT 20\n            ",
            (fts_query,),
        ).fetchall()
    results = []
    for row in rows:
        escaped_snippet = html.escape(row["snippet"], quote=True)
        safe_snippet = escaped_snippet.replace("&lt;b&gt;", "<b>").replace(
            "&lt;/b&gt;", "</b>"
        )
        results.append(
            {
                "chat_id": row["chat_id"],
                "chat_title": row["chat_title"],
                "snippet": safe_snippet,
            }
        )
    return results


def handle_library(
    action: object,
    req: dict[str, object],
    send_response: Callable[[dict[str, object]], None],
) -> bool:

    if not isinstance(action, str):
        return False
    req_id = req.get("id")

    if action == "save_prompt":
        prompt_id = req.get("prompt_id")
        title = req.get("title")
        content = req.get("content")
        if (
            not isinstance(prompt_id, str)
            or not isinstance(title, str)
            or (not isinstance(content, str))
        ):
            raise ValueError("The prompt ID, title, and content are required.")
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": save_prompt(prompt_id, title, content),
            }
        )
        return True

    if action == "get_prompts":
        send_response({"type": "response", "id": req_id, "data": get_prompts()})
        return True

    if action == "delete_prompt":
        prompt_id = req.get("prompt_id")
        if not isinstance(prompt_id, str):
            raise ValueError("The prompt ID is required.")
        send_response(
            {"type": "response", "id": req_id, "data": delete_prompt(prompt_id)}
        )
        return True

    if action == "delete_all_prompts":
        send_response({"type": "response", "id": req_id, "data": delete_all_prompts()})
        return True

    if action == "get_law_status":
        send_response({"type": "response", "id": req_id, "data": count_law_articles()})
        return True

    if action == "rebuild_law_index":
        send_response({"type": "response", "id": req_id, "data": rebuild_law_index()})
        return True

    if action == "get_law_pdf_path":
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": get_law_pdf_path(req.get("law_name"), req.get("country")),
            }
        )
        return True

    if action == "get_library_laws":
        send_response({"type": "response", "id": req_id, "data": get_laws_metadata()})
        return True

    if action == "delete_library_law":
        law_name = req.get("law_name")
        country = req.get("country")
        delete_law(law_name, country)
        send_response({"type": "response", "id": req_id, "data": {"success": True}})
        return True

    if action == "get_library_plants":
        send_response({"type": "response", "id": req_id, "data": get_plants_metadata()})
        return True

    if action == "delete_library_plant":
        plant_id = req.get("plant_id")
        delete_plant(plant_id)
        send_response({"type": "response", "id": req_id, "data": {"success": True}})
        return True

    if action == "clear_law_library":
        with get_connection() as conn:
            conn.execute("DELETE FROM law_articles")
            conn.execute("DELETE FROM law_article_hashes")
        laws_directory = DATA_DIR / "laws"
        if laws_directory.exists():
            for law_file in laws_directory.glob("*.pdf"):
                law_file.unlink()
        send_response({"type": "response", "id": req_id, "data": {"success": True}})
        return True

    if action == "search_messages":
        query = req.get("query")
        if not isinstance(query, str) or not query.strip():
            raise ValueError("The search query must be a non-empty string.")
        send_response(
            {"type": "response", "id": req_id, "data": search_messages(query)}
        )
        return True

    if action == "add_law":
        file_path = req.get("file_path")
        raw_law_name = req.get("law_name")
        country = req.get("country", "MA")
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError("The PDF file path is required.")
        if not isinstance(raw_law_name, str):
            raise ValueError("The law name is required.")
        if not isinstance(country, str):
            raise ValueError("The country code is required.")
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": add_law(file_path, raw_law_name, country),
            }
        )
        return True

    if action == "add_plant":
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": add_plant(
                    latin_name=req.get("latin_name"),
                    common_name=req.get("common_name"),
                    water_need=req.get("water_need"),
                    sun_exposure=req.get("sun_exposure"),
                    source_name=req.get("source_name"),
                    source_url=req.get("source_url"),
                    source_quote=req.get("source_quote"),
                ),
            }
        )
        return True

    if action == "search_plants":
        query = req.get("query", req.get("name"))
        if not isinstance(query, str) or not query.strip():
            raise ValueError("The plant name is required.")
        query = query.strip()
        print(
            f"[PLANT] Searching verified table for '{query}'...",
            file=sys.stderr,
            flush=True,
        )
        plants = search_plants(query, strict=True)
        if not plants:
            print(
                "[PLANT] Verified table empty. Calling GBIF...",
                file=sys.stderr,
                flush=True,
            )
            gbif_results = fetch_plant_species(query)
            if gbif_results:
                print(
                    f"[PLANT] GBIF returned {len(gbif_results)} records.",
                    file=sys.stderr,
                    flush=True,
                )
                plants = []
                for record in gbif_results:
                    scientific_name = str(record.get("scientific_name") or "").strip()
                    source_url = str(record.get("source_url") or "").strip()
                    if not scientific_name or not source_url:
                        return True
                    common_names = record.get("common_names")
                    common_name = (
                        str(common_names[0]).strip()
                        if isinstance(common_names, list) and common_names
                        else ""
                    )
                    record_id = source_url.rstrip("/").rsplit("/", 1)[-1]
                    plants.append(
                        {
                            "id": f"gbif-{record_id}",
                            "latin_name": scientific_name,
                            "common_name": common_name,
                            "water_need": "",
                            "sun_exposure": "",
                            "source_url": source_url,
                            "source_quote": f"Occurrences: {record.get('occurrences_count', 0)}",
                            "verified": False,
                            "source_type": "gbif",
                        }
                    )
            else:
                print("[PLANT] GBIF returned 0 records.", file=sys.stderr, flush=True)
        send_response({"type": "response", "id": req_id, "data": plants})
        return True

    return False
