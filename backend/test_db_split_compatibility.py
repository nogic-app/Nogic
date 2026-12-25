import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import db
import la_retriever
from db_learning import get_learning_setting, save_learned_qa
from dispatch_chat_context import prepare_chat_request


class DatabaseCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.db_path = str(Path(self.temp_dir.name) / "nogic.db")
        self.backups_path = Path(self.temp_dir.name) / "backups"
        self.db_path_patch = patch.object(db, "DB_PATH", self.db_path)
        self.backups_path_patch = patch.object(db, "BACKUPS_DIR", self.backups_path)
        self.db_path_patch.start()
        self.backups_path_patch.start()
        self.addCleanup(self.backups_path_patch.stop)
        self.addCleanup(self.db_path_patch.stop)
        db.init_db()

    def test_chat_branch_api_preserves_parent_path(self):
        chat = db.create_chat()
        root_id = db.save_message(chat["id"], "user", "Root message", message_id="root")
        db.save_message(
            chat["id"],
            "assistant",
            "First answer",
            message_id="first",
            parent_id=root_id,
        )
        db.save_message(
            chat["id"],
            "assistant",
            "Alternate answer",
            message_id="alternate",
            parent_id=root_id,
        )

        branch = db.build_active_branch(chat["id"], "alternate")

        self.assertEqual([message["id"] for message in branch], ["root", "alternate"])
        self.assertEqual(db.get_messages(chat["id"])[0]["content"], "Root message")

    def test_failed_file_retry_targets_its_original_user_branch(self):
        chat = db.create_chat()
        user_id = db.save_message(
            chat["id"], "user", "Make a deck", skill="pptx", message_id="user"
        )
        db.save_message(
            chat["id"],
            "assistant",
            "Generation failed",
            message_id="failed",
            parent_id=user_id,
        )

        with (
            patch("dispatch_chat_context.resolve_chat_model", return_value="model"),
            patch(
                "dispatch_chat_context.budget_for_hardware",
                return_value=("T4", {}),
            ),
            patch(
                "dispatch_chat_context.get_settings",
                return_value={
                    "enable_semantic_cache": "false",
                    "web_fallback_enabled": "false",
                },
            ),
        ):
            prepared = prepare_chat_request(
                "retry_failed_message",
                {
                    "chat_id": chat["id"],
                    "failed_message_id": "failed",
                    "query": "Make a deck",
                    "skill": "pptx",
                },
                "retry-request",
                lambda _event: None,
            )

        self.assertIsNotNone(prepared)
        self.assertEqual(prepared.retry_failed_message_id, "failed")
        self.assertEqual(prepared.assistant_parent_id, user_id)
        self.assertEqual(
            [message["id"] for message in prepared.messages],
            [user_id],
        )

    def test_worker_model_migration_preserves_custom_values(self):
        db.save_setting("worker_supervisor_model", "gemma4:e2b")
        db.save_setting("worker_router_model", "qwen2.5:1.5b")
        db.save_setting("worker_architect_model", "qwen2.5-coder:1.5b")
        db.save_setting("worker_judge_model", "custom-judge")

        with db.get_connection() as connection:
            db.migrate_settings(connection)
        settings = db.get_settings()

        self.assertEqual(settings["worker_supervisor_model"], "qwen3.5:4b")
        self.assertEqual(settings["worker_router_model"], "qwen3:1.7b")
        self.assertEqual(settings["worker_architect_model"], "qwen2.5-coder:7b")
        self.assertEqual(settings["worker_judge_model"], "custom-judge")

    def test_delete_message_branch_removes_retry_descendants_only(self):
        chat = db.create_chat()
        user_id = db.save_message(chat["id"], "user", "Prompt", message_id="user")
        db.save_message(
            chat["id"], "assistant", "Failed", message_id="failed", parent_id=user_id
        )
        child_id = db.save_message(
            chat["id"], "user", "Follow-up", message_id="child", parent_id="failed"
        )
        db.save_message(
            chat["id"], "assistant", "Follow-up answer", parent_id=child_id
        )
        db.save_message(
            chat["id"], "assistant", "Sibling response", message_id="sibling",
            parent_id=user_id,
        )

        db.delete_message_branch(chat["id"], "failed")

        self.assertEqual(
            [message["id"] for message in db.get_messages(chat["id"])],
            ["user", "sibling"],
        )

    def test_message_fts_triggers_follow_update_and_delete(self):
        chat = db.create_chat()
        message_id = db.save_message(chat["id"], "user", "oldsearchtoken")
        with db.get_connection() as connection:
            connection.execute(
                "UPDATE messages SET content = ? WHERE id = ?",
                ("newsearchtoken", message_id),
            )
            updated_count = connection.execute(
                "SELECT count(*) FROM messages_fts "
                "WHERE messages_fts MATCH 'newsearchtoken'"
            ).fetchone()[0]
            old_count = connection.execute(
                "SELECT count(*) FROM messages_fts "
                "WHERE messages_fts MATCH 'oldsearchtoken'"
            ).fetchone()[0]
            connection.execute("DELETE FROM messages WHERE id = ?", (message_id,))
            deleted_count = connection.execute(
                "SELECT count(*) FROM messages_fts "
                "WHERE messages_fts MATCH 'newsearchtoken'"
            ).fetchone()[0]

        self.assertEqual((updated_count, old_count, deleted_count), (1, 0, 0))

    def test_semantic_cache_public_api_round_trips_and_clears(self):
        db.insert_cache_entry("cache-id", "question", [0.25, 0.75], '{"answer":"ok"}')

        entries = db.get_all_cache_embeddings()
        self.assertEqual(entries[0]["id"], "cache-id")
        self.assertEqual(entries[0]["question_text"], "question")

        db.clear_semantic_cache()
        self.assertEqual(db.get_all_cache_embeddings(), [])

    def test_prompt_library_public_api_round_trips(self):
        self.assertEqual(
            db.save_prompt("prompt-id", "  Saved prompt  ", "Prompt body"),
            {"success": True, "id": "prompt-id"},
        )

        prompts = db.get_prompts()
        self.assertEqual(prompts[0]["title"], "Saved prompt")
        self.assertEqual(prompts[0]["content"], "Prompt body")
        self.assertEqual(db.delete_prompt("prompt-id")["success"], True)
        self.assertEqual(db.get_prompts(), [])

    def test_learning_settings_and_dynamic_qa_storage(self):
        self.assertEqual(get_learning_setting("enable_subconscious", "false"), "true")
        self.assertEqual(
            get_learning_setting("missing_setting", "fallback"), "fallback"
        )

        qa_path = Path(self.temp_dir.name) / "dynamic_qa.json"
        with patch.object(la_retriever, "DYNAMIC_QA_PATH", qa_path):
            self.assertTrue(
                save_learned_qa("  Learned question? ", " Grounded answer. ")
            )
            self.assertFalse(save_learned_qa("learned question?", "Duplicate."))
            stored = json.loads(qa_path.read_text(encoding="utf-8"))

        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["question"], "Learned question?")
        self.assertEqual(stored[0]["answer"], "Grounded answer.")


if __name__ == "__main__":
    unittest.main()
