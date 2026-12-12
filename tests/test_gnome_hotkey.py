"""Tests for the GNOME shortcut installer. gsettings is simulated."""

from __future__ import annotations

import argparse
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "gnome_hotkey.py"
_spec = importlib.util.spec_from_file_location("gnome_hotkey", _SCRIPT)
gnome_hotkey = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gnome_hotkey)

OTHER_SLOT = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom0/"


class FakeGsettings:
    def __init__(self, values: dict[tuple[str, str], str]):
        self.values = dict(values)
        self.writes: list[tuple[str, str, str]] = []

    def get(self, schema: str, key: str) -> str:
        return self.values[(schema, key)]

    def set(self, schema: str, key: str, value: str) -> None:
        self.writes.append((schema, key, value))
        self.values[(schema, key)] = value


class InstallTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        backup = Path(self._tmp.name) / "shell.bak"
        patcher = mock.patch.object(gnome_hotkey, "BACKUP", backup)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.backup = backup

    def run_install(self, fake: FakeGsettings) -> int:
        args = argparse.Namespace(
            command="clipboard-history", binding="<Super>v", keep_shell_binding=False
        )
        with mock.patch.object(gnome_hotkey, "gs_get", fake.get), mock.patch.object(
            gnome_hotkey, "gs_set", fake.set
        ):
            return gnome_hotkey.install(args)

    def test_conflict_with_custom_shortcut_changes_nothing(self) -> None:
        slot = f"{gnome_hotkey.SLOT_SCHEMA}:{OTHER_SLOT}"
        fake = FakeGsettings(
            {
                (gnome_hotkey.MEDIA_KEYS, "custom-keybindings"): str([OTHER_SLOT]),
                (slot, "command"): "'other-tool'",
                (slot, "binding"): "'<Super>v'",
                (slot, "name"): "'Other'",
                (gnome_hotkey.SHELL_SCHEMA, gnome_hotkey.SHELL_KEY): "['<Super>v', '<Super>m']",
            }
        )
        self.assertEqual(self.run_install(fake), 3)
        self.assertEqual(fake.writes, [])
        self.assertFalse(self.backup.exists())

    def test_takes_binding_from_shell_when_free(self) -> None:
        fake = FakeGsettings(
            {
                (gnome_hotkey.MEDIA_KEYS, "custom-keybindings"): "@as []",
                (gnome_hotkey.SHELL_SCHEMA, gnome_hotkey.SHELL_KEY): "['<Super>v', '<Super>m']",
            }
        )
        self.assertEqual(self.run_install(fake), 0)
        self.assertEqual(
            fake.values[(gnome_hotkey.SHELL_SCHEMA, gnome_hotkey.SHELL_KEY)],
            "['<Super>m']",
        )
        self.assertTrue(self.backup.exists())


if __name__ == "__main__":
    unittest.main()
