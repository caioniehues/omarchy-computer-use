"""Run with: python3 -m unittest discover tests"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentdesk import config  # noqa: E402
from agentdesk.computer import Computer  # noqa: E402
from agentdesk.desk import DeskError  # noqa: E402


class OpenUrl(unittest.TestCase):
    def setUp(self):
        desk = mock.Mock(cfg=dict(config.DEFAULTS, browser="chromium"))
        self.computer = Computer(desk)
        self.computer.launch = mock.Mock(side_effect=lambda command: command)

    def test_options_are_refused(self):
        for url in ("--renderer-cmd-prefix=sh", " --user-data-dir=/home/u/.config/chromium", "-P"):
            with self.assertRaises(DeskError):
                self.computer.open_url(url)
        self.computer.launch.assert_not_called()

    def test_urls_and_hosts_open(self):
        self.assertEqual(self.computer.open_url("https://example.com/?a=b&c"),
                         "chromium 'https://example.com/?a=b&c'")
        self.assertEqual(self.computer.open_url("example.com"), "chromium example.com")


if __name__ == "__main__":
    unittest.main()
