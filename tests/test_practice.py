from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from siem_lab.cases import load_all_cases, load_case
from siem_lab.cli import main
from siem_lab.practice import timeline


def run_cli(*args: str) -> tuple[int, str]:
    output = io.StringIO()
    with redirect_stdout(output), redirect_stderr(output), patch("sys.stdin", io.StringIO()):
        status = main(list(args))
    return status, output.getvalue()


class PracticeTests(unittest.TestCase):
    def test_offline_command_needs_no_setup_and_does_not_reveal_decision(self):
        with (
            patch("siem_lab.cli.ensure_env_file") as create_env,
            patch("siem_lab.cli._client") as client,
            patch("siem_lab.scenarios.compose") as compose,
            patch("siem_lab.runs.save_run") as save,
        ):
            for case in load_all_cases():
                with self.subTest(case=case.id):
                    number = str(case.starter_path_order)
                    status, output = run_cli("practice", number)
                    self.assertEqual(status, 0, output)
                    self.assertIn(case.title, output)
                    self.assertIn("+00:00", output)
                    self.assertIn(f"case hint {number}", output)
                    self.assertNotIn("example note", output)
                    self.assertNotIn(case.data["expected_verdict"], output)
                    self.assertEqual(load_case(number), load_case(case.id))
            for operation in (create_env, client, compose, save):
                operation.assert_not_called()

    def test_start_here(self):
        status, output = run_cli("practice")
        self.assertEqual(status, 0)
        self.assertIn("6 events", output)
        self.assertIn("+05:00", output)
        self.assertEqual(output.count("ubuntu-app-01"), 2)

    def test_decisions_give_evidence_and_the_next_case(self):
        for case in load_all_cases():
            for action in ("close", "escalate"):
                status, output = run_cli("practice", case.id, "--decision", action)
                self.assertEqual(status, 0)
                self.assertIn("example note", output)
                self.assertEqual("decision matches" in output, action == case.data["recommended_action"])
        self.assertIn("./lab first-run", output)

    def test_interactive_hint_and_retry(self):
        output = io.StringIO()
        with (
            redirect_stdout(output),
            patch("sys.stdin.isatty", return_value=True),
            patch("builtins.input", side_effect=["hint", "maybe", "close"]),
        ):
            self.assertEqual(main(["practice", "2"]), 0)
        self.assertIn(load_case("2").data["hints"][0], output.getvalue())
        self.assertIn("type one", output.getvalue())
        self.assertIn("next case  ./lab practice 3", output.getvalue())

    def test_quitting_does_not_reveal_an_answer(self):
        output = io.StringIO()
        with (
            redirect_stdout(output),
            patch("sys.stdin.isatty", return_value=True),
            patch("builtins.input", return_value="quit"),
        ):
            self.assertEqual(main(["practice"]), 0)
        self.assertNotIn("example note", output.getvalue())

    def test_same_path_different_context(self):
        scheduled = timeline(load_case("3"))
        unknown = timeline(load_case("4"))
        for sample in (scheduled, unknown):
            self.assertIn("/ftp/package.json.bak", sample)
        self.assertIn("labels.allowlisted = true", scheduled)
        self.assertNotIn("labels.allowlisted = true", unknown)
        self.assertIn("+00:12", unknown)

    def test_list_and_hint_are_distinct_from_answer(self):
        _, listing = run_cli("case", "list")
        _, hint = run_cli("case", "hint", "2")
        _, answer = run_cli("case", "answer", "false-positive-admin-login")
        self.assertNotIn("false-positive", listing)
        self.assertNotIn("example note", hint)
        self.assertIn("ticket 42", answer)
        self.assertIn("example note", answer)

    def test_bad_number_points_to_list(self):
        status, output = run_cli("practice", "0")
        self.assertEqual(status, 1)
        self.assertIn("./lab case list", output)
