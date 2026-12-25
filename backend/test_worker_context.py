import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import db
from worker_context import (
    build_scratchpad_prompt,
    clear_scratchpad,
    read_scratchpad,
    write_scratchpad,
)


class WorkerScratchpadTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        patcher = patch.object(
            db, "DB_PATH", str(Path(self.temporary_directory.name) / "scratchpad.db")
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        db.init_db()

    def test_latest_summary_and_payload_are_prompted_and_cleared(self):
        write_scratchpad("chat-1", "supervisor", "Drafted six slides.")
        write_scratchpad(
            "chat-1",
            "architect",
            "Rendered one bar chart.",
            {"chart_type": "bar"},
        )
        write_scratchpad("chat-1", "supervisor", "Updated the slide order.")

        self.assertEqual(
            read_scratchpad("chat-1"),
            {
                "supervisor": {
                    "summary": "Updated the slide order.",
                    "payload": None,
                },
                "architect": {
                    "summary": "Rendered one bar chart.",
                    "payload": {"chart_type": "bar"},
                },
            },
        )
        with patch("worker_context.sys.stderr"):
            prompt = build_scratchpad_prompt("chat-1", "Judge")
        self.assertIn("SUPERVISOR: Updated the slide order.", prompt)
        self.assertIn("ARCHITECT: Rendered one bar chart.", prompt)

        clear_scratchpad("chat-1")

        self.assertEqual(read_scratchpad("chat-1"), {})


if __name__ == "__main__":
    unittest.main()
