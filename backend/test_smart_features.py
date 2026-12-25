import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import chat_pipeline
import chat_stream
import db
import db_learning
import subconscious


class InternetCheckTests(unittest.TestCase):
    def setUp(self):
        self.previous_cache = (
            chat_stream._internet_check_cached_at,
            chat_stream._internet_check_cached_result,
        )
        chat_stream._internet_check_cached_at = None
        chat_stream._internet_check_cached_result = False

    def tearDown(self):
        (
            chat_stream._internet_check_cached_at,
            chat_stream._internet_check_cached_result,
        ) = self.previous_cache

    def test_head_check_is_cached_for_five_minutes(self):
        with patch(
            "chat_stream.time.monotonic", side_effect=[10, 10, 200]
        ), patch("chat_stream.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value = None

            self.assertTrue(chat_pipeline.has_internet())
            self.assertTrue(chat_pipeline.has_internet())

        self.assertEqual(mock_urlopen.call_count, 1)
        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.method, "HEAD")
        self.assertEqual(mock_urlopen.call_args.kwargs["timeout"], 0.5)

    def test_head_check_refreshes_after_cache_expires(self):
        with patch(
            "chat_stream.time.monotonic", side_effect=[0, 0, 301, 301]
        ), patch("chat_stream.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value = None

            self.assertTrue(chat_pipeline.has_internet())
            self.assertTrue(chat_pipeline.has_internet())

        self.assertEqual(mock_urlopen.call_count, 2)

    def test_failed_head_check_is_cached_as_offline(self):
        with patch(
            "chat_stream.time.monotonic", side_effect=[10, 10, 200]
        ), patch(
            "chat_stream.urlopen", side_effect=TimeoutError
        ) as mock_urlopen:
            self.assertFalse(chat_pipeline.has_internet())
            self.assertFalse(chat_pipeline.has_internet())

        self.assertEqual(mock_urlopen.call_count, 1)


class SmartFeatureMigrationTests(unittest.TestCase):
    def test_slash_commands_skip_prompt_autosave(self):
        with (
            patch("db_learning.get_connection") as get_connection,
            patch("librarian.get_embedding") as get_embedding,
        ):
            db_learning.auto_save_prompt_if_needed(
                "  /site Anfa Park",
                auto_save=True,
                semantic_auto_save=True,
            )

        get_connection.assert_not_called()
        get_embedding.assert_not_called()

    def test_subconscious_batch_size_defaults_to_five_and_migrates(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = str(Path(directory) / "nogic.db")
            with (
                patch.object(db, "DB_PATH", db_path),
                patch.object(db, "BACKUPS_DIR", Path(directory) / "backups"),
            ):
                db.init_db()
                self.assertEqual(
                    db.get_settings()["subconscious_batch_size"], "5"
                )

                db.save_setting("subconscious_batch_size", "1")
                db.init_db()
                self.assertEqual(
                    db.get_settings()["subconscious_batch_size"], "5"
                )

                db.save_setting("subconscious_batch_size", "10")
                db.init_db()
                self.assertEqual(
                    db.get_settings()["subconscious_batch_size"], "10"
                )

    def test_subconscious_batch_size_never_falls_below_five(self):
        for value in ("1", "invalid"):
            with self.subTest(value=value), patch(
                "subconscious._setting", return_value=value
            ):
                self.assertEqual(subconscious._batch_size(), 5)

        with patch("subconscious._setting", return_value="10"):
            self.assertEqual(subconscious._batch_size(), 10)

    def test_defaults_migrate_once_and_keep_later_user_changes(self):
        keys = (
            "enable_semantic_cache",
            "web_fallback_enabled",
            "auto_save_prompts",
            "semantic_auto_save",
        )
        with tempfile.TemporaryDirectory() as directory:
            db_path = str(Path(directory) / "nogic.db")
            backup_path = Path(directory) / "backups"
            with (
                patch.object(db, "DB_PATH", db_path),
                patch.object(db, "BACKUPS_DIR", backup_path),
            ):
                db.init_db()
                with db.get_connection() as connection:
                    connection.execute(
                        "UPDATE settings SET value = 'false' WHERE key IN "
                        "('enable_semantic_cache', 'web_fallback_enabled', "
                        "'auto_save_prompts', 'semantic_auto_save')"
                    )
                    connection.execute(
                        "DELETE FROM settings WHERE key = ?",
                        (db.SMART_FEATURES_MIGRATION_KEY,),
                    )

                db.init_db()
                settings = db.get_settings()
                self.assertTrue(all(settings[key] == "true" for key in keys))

                db.save_setting("semantic_auto_save", "false")
                db.init_db()
                self.assertEqual(db.get_settings()["semantic_auto_save"], "false")

    def test_delete_all_prompts_removes_every_row(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = str(Path(directory) / "nogic.db")
            with (
                patch.object(db, "DB_PATH", db_path),
                patch.object(db, "BACKUPS_DIR", Path(directory) / "backups"),
            ):
                db.init_db()
                with db.get_connection() as connection:
                    connection.executemany(
                        "INSERT INTO prompt_library (id, title, content, created_at) "
                        "VALUES (?, ?, ?, ?)",
                        [
                            ("one", "One", "first", "2026-01-01"),
                            ("two", "Two", "second", "2026-01-02"),
                        ],
                    )

                result = db.delete_all_prompts()
                self.assertTrue(result["success"])
                with db.get_connection() as connection:
                    count = connection.execute(
                        "SELECT count(*) FROM prompt_library"
                    ).fetchone()[0]
                self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
