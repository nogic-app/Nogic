"""SQLite connection, schema initialization, migrations, and stable public API."""

import os
import sqlite3
from contextlib import contextmanager

from db_schema import create_schema
from runtime_paths import APP_DATA_ROOT, IS_FROZEN

if IS_FROZEN:
    DB_PATH = os.path.join(os.getenv("APPDATA"), "com.nogic.app", "nogic.db")
else:
    DB_PATH = os.path.join(os.path.dirname(__file__), "nogic.db")

BACKUPS_DIR = APP_DATA_ROOT / "backups"
COUNTRY_HASH_MIGRATION_KEY = "law_country_hash_migration_v1"
SMART_FEATURES_MIGRATION_KEY = "smart_features_defaults_migration_v1"


@contextmanager
def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    except BaseException:
        conn.rollback()
        raise
    else:
        conn.commit()
    finally:
        conn.close()


def init_db():
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        create_schema(conn)
        migrate_settings(conn)
        migrate_library(conn)
        migrate_messages(conn)
        migrate_chat_schema(conn)


from db_chats import *
from db_law_search import *
from db_learning import *
from db_library import *
from db_messages import *
from db_settings import *
