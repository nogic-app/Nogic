"""SQLite table and trigger creation for the application database."""


def create_schema(conn):
    conn.executescript("""
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    is_pinned INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS chats (
                    id TEXT PRIMARY KEY,
                    project_id TEXT,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    is_pinned INTEGER NOT NULL DEFAULT 0,
                    context_start_id TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    chat_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sources TEXT,
                    plant_data TEXT,
                    site_data TEXT,
                    weather_data TEXT,
                    weather_location TEXT,
                    web_sources TEXT,
                    thinking TEXT,
                    attachments TEXT,
                    file_path TEXT,
                    file_size INTEGER,
                    file_type TEXT,
                    template_type TEXT,
                    skill TEXT,
                    unverified_web INTEGER NOT NULL DEFAULT 0,
                    cached INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    parent_id TEXT,
                    FOREIGN KEY (chat_id) REFERENCES chats(id)
                );

                CREATE INDEX IF NOT EXISTS idx_messages_chat_id ON messages(chat_id);

                CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
                    message_id UNINDEXED,
                    chat_id UNINDEXED,
                    content
                );

                CREATE TRIGGER IF NOT EXISTS messages_fts_insert
                AFTER INSERT ON messages BEGIN
                    INSERT INTO messages_fts (message_id, chat_id, content)
                    VALUES (NEW.id, NEW.chat_id, NEW.content);
                END;

                CREATE TRIGGER IF NOT EXISTS messages_fts_update
                AFTER UPDATE ON messages BEGIN
                    DELETE FROM messages_fts WHERE message_id = OLD.id;
                    INSERT INTO messages_fts (message_id, chat_id, content)
                    VALUES (NEW.id, NEW.chat_id, NEW.content);
                END;

                CREATE TRIGGER IF NOT EXISTS messages_fts_delete
                AFTER DELETE ON messages BEGIN
                    DELETE FROM messages_fts WHERE message_id = OLD.id;
                END;

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );

                CREATE TABLE IF NOT EXISTS worker_scratchpad (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    worker_name TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    payload_json TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_scratchpad_session
                    ON worker_scratchpad(session_id);

                CREATE TABLE IF NOT EXISTS prompt_library (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    embedding TEXT,
                    usage_count INTEGER NOT NULL DEFAULT 0,
                    auto_saved INTEGER NOT NULL DEFAULT 0
                );

                DROP TABLE IF EXISTS semantic_cache;

                CREATE TABLE IF NOT EXISTS semantic_cache (
                    id TEXT PRIMARY KEY,
                    question_text TEXT NOT NULL,
                    embedding TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS law_article_hashes (
                    content_hash TEXT PRIMARY KEY,
                    law_name TEXT NOT NULL,
                    article_num TEXT NOT NULL,
                    page_num INTEGER NOT NULL,
                    country TEXT NOT NULL DEFAULT 'MA'
                );

                CREATE VIRTUAL TABLE IF NOT EXISTS law_articles USING fts5(
                    law_name,
                    article_num,
                    content,
                    page_num UNINDEXED,
                    sub_law UNINDEXED,
                    country UNINDEXED,
                    tokenize='unicode61 remove_diacritics 2'
                );
            """)
