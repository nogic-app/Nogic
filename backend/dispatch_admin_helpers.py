from dispatch_runtime import (
    APP_DATA_ROOT,
    Path,
    create_database_backup,
    datetime,
    logger,
    restore_database_from,
    shutil,
    tempfile,
)
from db import BACKUPS_DIR


def memory_files_directory() -> Path:
    directory = APP_DATA_ROOT / "memory" / "files"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def get_saved_files() -> list[dict[str, object]]:
    files = []
    for path in memory_files_directory().iterdir():
        if not path.is_file():
            continue
        stat = path.stat()
        files.append(
            {
                "name": path.name,
                "size": stat.st_size,
                "type": path.suffix.removeprefix(".").upper() or "FILE",
                "date": datetime.fromtimestamp(stat.st_mtime).isoformat(
                    timespec="seconds"
                ),
            }
        )
    return sorted(files, key=lambda item: str(item["date"]), reverse=True)


def _require_temp_source(source: Path) -> Path:
    """Resolve `source` and refuse anything outside the system temp directory."""
    resolved = source.resolve()
    temp_root = Path(tempfile.gettempdir()).resolve()
    try:
        resolved.relative_to(temp_root)
    except ValueError:
        raise ValueError(
            "Only files staged in the system temporary directory can be saved."
        ) from None
    return resolved


def save_memory_file(file_path: str) -> dict[str, object]:
    try:
        source = Path(file_path).expanduser()
        if not source.is_file():
            raise ValueError(f"File not found: {file_path}")
        source = _require_temp_source(source)
        destination = memory_files_directory() / source.name
        shutil.copy2(source, destination)
        return {
            "name": destination.name,
            "size": destination.stat().st_size,
            "type": destination.suffix.removeprefix(".").upper() or "FILE",
            "date": datetime.fromtimestamp(destination.stat().st_mtime).isoformat(
                timespec="seconds"
            ),
        }
    except Exception:
        logger.exception("Could not save the requested memory file.")
        raise


def backup_database(target_path: str) -> dict[str, bool]:
    create_database_backup(target_path)
    return {"success": True}


def restore_database(source_path: str) -> dict[str, bool]:
    if not source_path.strip():
        backups = sorted(BACKUPS_DIR.glob("autobackup_*.db"))
        if not backups:
            raise FileNotFoundError("No automatic database backup is available.")
        source_path = str(backups[-1])
    restore_database_from(source_path)
    return {"success": True}
