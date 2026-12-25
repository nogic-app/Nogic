from collections.abc import Callable

from dispatch_runtime import (
    check_tesseract,
    download_portable_tesseract,
    fetch_site_context,
    fetch_weather,
    handle_whisper_action,
    remove_tesseract,
    search_location,
)


def handle_external(
    action: object,
    req: dict[str, object],
    send_response: Callable[[dict[str, object]], None],
) -> bool:

    if not isinstance(action, str):
        return False
    req_id = req.get("id")

    if action == "check_tesseract":
        send_response({"type": "response", "id": req_id, "data": check_tesseract()})
        return True

    if action == "download_portable_tesseract":
        send_response(
            {"type": "response", "id": req_id, "data": download_portable_tesseract()}
        )
        return True

    if action == "remove_tesseract":
        send_response({"type": "response", "id": req_id, "data": remove_tesseract()})
        return True

    if action == "/site" or action == "site_lookup":
        location = req.get("query") or req.get("location") or req.get("name")
        if not isinstance(location, str):
            raise ValueError("The location query is required.")
        location = location.strip()
        if not location:
            raise ValueError("The location query is required.")
        send_response(
            {
                "type": "chat_step",
                "id": req_id,
                "step": "searching OpenStreetMap · reading the web · drafting",
            }
        )
        os_result = search_location(location)
        if os_result.get("error") == "no_internet":
            send_response(
                {"type": "response", "id": req_id, "data": {"error": "no_internet"}}
            )
            return True
        if os_result.get("error") in {"no_match", "no_internet"}:
            send_response(
                {"type": "response", "id": req_id, "data": {"error": "no_match"}}
            )
            return True
        context = fetch_site_context(os_result["display_name"])
        payload = {
            "display_name": os_result["display_name"],
            "lat": os_result["lat"],
            "lon": os_result["lon"],
            "type": os_result.get("type", "site"),
            "boundingbox": os_result.get("boundingbox"),
            "geojson": os_result.get("geojson"),
            "plants": context.get("plants", ""),
            "water": context.get("water", ""),
            "notes": context.get("notes", ""),
        }
        send_response(
            {
                "type": "chat_done",
                "id": req_id,
                "site_data": payload,
                "content": "Here is the site information:",
                "sources": [],
                "plant_data": [],
                "thinking": "",
            }
        )
        return True
        return True

    if action == "fetch_weather":
        raw_lat = req.get("lat", req.get("latitude"))
        raw_lon = req.get("lon", req.get("longitude"))
        try:
            lat, lon = (float(raw_lat), float(raw_lon))
        except (TypeError, ValueError):
            raise ValueError("fetch_weather requires numeric lat and lon.")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError(
                "Latitude must be between -90 and 90 and longitude between -180 and 180."
            )
        send_response(
            {"type": "response", "id": req_id, "data": fetch_weather(lat, lon)}
        )
        return True

    if action in (
        "download_whisper_model",
        "get_whisper_models",
        "delete_whisper_model",
    ):
        handle_whisper_action(action, req)
        return True

    return False
