"""Run with: python3 -m unittest discover tests"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentdesk import session  # noqa: E402

HOST = {"instance": "host", "wl_socket": "wayland-1"}
OTHER = {"instance": "other", "wl_socket": "wayland-2"}
SANDBOX = {"instance": "sandbox", "wl_socket": "wayland-3"}


class Pick(unittest.TestCase):
    def test_named_session_wins(self):
        self.assertEqual(session.pick([OTHER, HOST], "host", None), HOST)

    def test_only_session_when_the_named_one_is_gone(self):
        self.assertEqual(session.pick([HOST], "stale", None), HOST)

    def test_never_guesses(self):
        self.assertIsNone(session.pick([HOST, OTHER], "stale", None))
        self.assertIsNone(session.pick([], "host", None))

    def test_never_the_sandbox(self):
        self.assertIsNone(session.pick([SANDBOX], "sandbox", "sandbox"))
        self.assertEqual(session.pick([SANDBOX, HOST], None, "sandbox"), HOST)


class Adopt(unittest.TestCase):
    def adopt(self, env, manager, live):
        with mock.patch.object(session, "manager_environment", return_value=manager), \
                mock.patch.object(session, "instances", return_value=live), \
                mock.patch.object(session, "own_instance", return_value=None):
            return session.adopt(env)

    def test_fills_a_bare_environment_without_leaking_others(self):
        with tempfile.TemporaryDirectory() as runtime:
            env = {"HOME": "/home/u", "XDG_RUNTIME_DIR": runtime}
            manager = {"HYPRLAND_INSTANCE_SIGNATURE": "host", "LANG": "C.UTF-8", "API_TOKEN": "x"}
            self.assertTrue(self.adopt(env, manager, [OTHER, HOST]))
        self.assertEqual(env["HYPRLAND_INSTANCE_SIGNATURE"], "host")
        self.assertEqual(env["WAYLAND_DISPLAY"], "wayland-1")
        self.assertEqual(env["LANG"], "C.UTF-8")
        self.assertNotIn("API_TOKEN", env)

    def test_leaves_a_session_environment_alone(self):
        env = {"HYPRLAND_INSTANCE_SIGNATURE": "mine", "WAYLAND_DISPLAY": "wayland-9"}
        before = dict(env)
        self.assertTrue(self.adopt(env, {"LANG": "C"}, [HOST]))
        self.assertEqual(env, before)

    def test_ambiguous_sessions_stay_unset(self):
        with tempfile.TemporaryDirectory() as runtime:
            env = {"XDG_RUNTIME_DIR": runtime}
            self.assertFalse(self.adopt(env, {}, [HOST, OTHER]))
        self.assertNotIn("HYPRLAND_INSTANCE_SIGNATURE", env)


class Parse(unittest.TestCase):
    def test_quoted_values_are_skipped(self):
        text = "A=1\nB=$'two words'\nC=x=y\n"
        self.assertEqual(session.parse_environment(text), {"A": "1", "C": "x=y"})


if __name__ == "__main__":
    unittest.main()
