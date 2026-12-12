"""Tests for the XWayland helper's startup priming. No display is needed."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from linux_clipboard_history import ximonitor


class PrimingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.outdir = Path(self._tmp.name)
        with mock.patch.object(ximonitor.Gdk.Display, "get_default") as get_default:
            get_default.return_value = mock.Mock()
            self.poller = ximonitor.Poller(self.outdir)

    def read_text(self, text):
        clipboard = mock.Mock()
        clipboard.read_text_finish.return_value = text
        self.poller.busy = True
        self.poller._text_ready(clipboard, object())

    def delivered(self) -> list[bytes]:
        return [path.read_bytes() for path in self.outdir.glob("*.bin")]

    def test_existing_content_is_not_imported(self) -> None:
        self.read_text("already there")
        self.assertEqual(self.delivered(), [])
        self.read_text("copied later")
        self.assertEqual(self.delivered(), [b"copied later"])

    def test_unusable_first_read_still_primes(self) -> None:
        # The first read yields nothing usable; the next copy must not be
        # swallowed as "existing content".
        self.read_text(None)
        self.read_text("hello")
        self.assertEqual(self.delivered(), [b"hello"])


if __name__ == "__main__":
    unittest.main()
