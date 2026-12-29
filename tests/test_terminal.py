from __future__ import annotations

import io
import os
import re
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from siem_lab.cli import main
from siem_lab.terminal import evidence, prose


class TerminalTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"TERM": "xterm-256color", "COLUMNS": "90"})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("NO_COLOR", None)

    def test_interactive_case_highlights_evidence_and_options(self):
        output = io.StringIO()
        with (
            redirect_stdout(output),
            patch.object(output, "isatty", return_value=True),
            patch("sys.stdin.isatty", return_value=True),
            patch("builtins.input", side_effect=["hint", "close"]) as prompt,
        ):
            self.assertEqual(main(["practice", "2"]), 0)
        text = output.getvalue()
        self.assertIn("\033[1mticket 42\033[0m", text)
        self.assertIn("\033[1;36m+01:00\033[0m", text)
        self.assertIn("\033[1mexample note\033[0m", text)
        self.assertIn("\033[1mescalate\033[0m", prompt.call_args.args[0])
        self.assertNotIn("**", text)
        self.assertNotIn("`", text)

    def test_piped_output_is_plain(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["practice", "2", "--decision", "close"]), 0)
        text = output.getvalue()
        self.assertIn("ticket 42", text)
        self.assertIn("source.ip = 10.10.0.5", text)
        for marker in ("\033", "**", "`"):
            self.assertNotIn(marker, text)

    def test_no_color_or_dumb_terminal(self):
        with patch("sys.stdout.isatty", return_value=True):
            for settings in ({"NO_COLOR": "1"}, {"TERM": "dumb"}):
                with self.subTest(settings=settings), patch.dict(os.environ, settings):
                    self.assertEqual(prose("**check** `root`"), "check root")

    def test_narrow_display_wraps_text_without_splitting_values(self):
        with patch("sys.stdout.isatty", return_value=True), patch.dict(os.environ, {"COLUMNS": "42"}):
            rows = [
                prose("check **the address on the ticket** against the recorded address `10.10.0.5`."),
                evidence("message", "a long message with several words to wrap on a smaller screen", 9),
            ]
        for row in rows:
            plain = re.sub(r"\033\[[0-9;]+m", "", row)
            self.assertGreater(len(plain.splitlines()), 1)
            self.assertTrue(all(len(line) <= 42 for line in plain.splitlines()))
        self.assertIn("10.10.0.5", rows[0])

    def test_field_values_line_up(self):
        with patch("sys.stdout.isatty", return_value=True):
            first = evidence("user.name", "root", 13)
            second = evidence("event.outcome", "success", 13)
        self.assertEqual(first.index("="), second.index("="))
