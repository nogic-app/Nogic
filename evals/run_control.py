"""Signal and pause-file controls for long-running eval suites."""

import signal
import sys
import threading
import time
from pathlib import Path
from types import FrameType


class RunController:
    """Request a graceful stop and optionally wait on a pause file."""

    def __init__(self) -> None:
        self.stop_requested = threading.Event()

    def install_signal_handler(self) -> None:
        def _handle(signum: int, frame: FrameType | None) -> None:
            del signum, frame
            if self.stop_requested.is_set():
                return
            self.stop_requested.set()
            print(
                "[EVAL] Ctrl+C received. Finishing the current test, "
                "then saving the checkpoint...",
                file=sys.stderr,
                flush=True,
            )

        signal.signal(signal.SIGINT, _handle)

    def should_stop(self) -> bool:
        return self.stop_requested.is_set()

    def wait_for_pause(self, pause_file: Path | None) -> bool:
        """Block while the pause file exists; return False on a stop request."""
        if pause_file is None or not pause_file.exists():
            return not self.should_stop()
        print(
            f"Evaluation paused. Remove {pause_file.as_posix()} to continue.",
            flush=True,
        )
        while pause_file.exists():
            if self.should_stop():
                return False
            time.sleep(1.0)
        if self.should_stop():
            return False
        print(
            "[EVAL] Pause file removed. Continuing.",
            file=sys.stderr,
            flush=True,
        )
        return True
