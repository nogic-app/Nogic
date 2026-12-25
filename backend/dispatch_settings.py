from collections.abc import Callable
import sys
from pathlib import Path

_BACKEND_DIR = str(Path(__file__).resolve().parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from dispatch_runtime import (
    APP_DATA_ROOT,
    BUNDLED_DATA_DIR,
    DATA_DIR,
    DB_PATH,
    IS_FROZEN,
    Path,
    get_settings,
    save_setting,
    shutil,
)


def factory_reset() -> None:
    if Path(DB_PATH).exists():
        Path(DB_PATH).unlink(missing_ok=True)
    memory_directory = APP_DATA_ROOT / "memory"
    if memory_directory.exists():
        shutil.rmtree(memory_directory)
    if IS_FROZEN:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        runtime_laws = DATA_DIR / "laws"
        if runtime_laws.exists():
            shutil.rmtree(runtime_laws)
        bundled_laws = BUNDLED_DATA_DIR / "laws"
        if bundled_laws.exists():
            shutil.copytree(bundled_laws, runtime_laws)
        bundled_plants = BUNDLED_DATA_DIR / "plants.json"
        runtime_plants = DATA_DIR / "plants.json"
        if runtime_plants.exists():
            runtime_plants.unlink()
        if bundled_plants.exists():
            shutil.copy2(bundled_plants, runtime_plants)


def handle_settings(
    action: object,
    req: dict[str, object],
    send_response: Callable[[dict[str, object]], None],
) -> bool:

    if not isinstance(action, str):
        return False
    req_id = req.get("id")

    if action == "get_settings":
        send_response({"type": "response", "id": req_id, "data": get_settings()})
        return True

    if action == "save_setting":
        key = req.get("key")
        value = req.get("value")
        if not isinstance(key, str) or not key.strip():
            raise ValueError("The setting key must be a non-empty string.")
        if not isinstance(value, str):
            raise ValueError("The setting value must be a string.")
        save_setting(key.strip(), value)
        send_response(
            {
                "type": "response",
                "id": req_id,
                "data": {"success": True, "key": key.strip()},
            }
        )
        return True

    if action == "factory_reset":
        factory_reset()
        send_response({"type": "response", "id": req_id, "data": {"success": True}})
        return True

    return False


def handle_detect_region(
    action: str,
    req: dict,
    send_response,
) -> bool:
    """Return OS-derived region candidate. No network, no OS prompt — just reads locale+tz."""
    if action != "detect_region":
        return False
    try:
        try:
            from .region_detection import detect_region
        except ImportError:
            from region_detection import detect_region

        payload = detect_region()
    except Exception as error:  # noqa: BLE001
        payload = {
            "status": "unknown",
            "region": "",
            "suggested_city": "",
            "alternate_region": "",
            "alternate_suggested_city": "",
            "source": "none",
            "error": type(error).__name__,
        }
    try:
        send_response(req["id"], payload)
    except TypeError:
        send_response({"type": "response", "id": req["id"], "data": payload})
    return True
