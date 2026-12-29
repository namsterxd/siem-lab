from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from siem_lab.cli import main
from siem_lab.runs import check_new_run, read_run, rule_names, save_run
from siem_lab.scenarios import run_scenario


class RunTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.exports = Path(tmp.name)
        for module in ("runs", "cli"):
            override = patch(f"siem_lab.{module}.EXPORTS_DIR", self.exports)
            override.start()
            self.addCleanup(override.stop)
        self.alert = {"kibana.alert.rule.name": "example rule"}
        self.record = {
            "scenario_id": "false-positive-admin-login",
            "run_id": "group-01",
            "documents_indexed": 2,
            "source_document_ids": ["doc-a", "doc-b"],
            "alerts": [self.alert],
        }
        self.saved = save_run("scenario", self.record)

    def command(self, *args: str, expected: int = 0) -> str:
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), patch("sys.stdin", io.StringIO()):
            status = main(list(args))
        self.assertEqual(status, expected, output.getvalue())
        return output.getvalue()

    def test_exact_run_id_only(self):
        self.assertEqual(read_run("group-01"), self.saved)
        for value in ("01", "*", "../group-01", "", "a "):
            with self.subTest(value=value), self.assertRaises(ValueError):
                read_run(value)
        with self.assertRaisesRegex(ValueError, "already exists"):
            check_new_run("group-01")

    def test_duplicates_and_missing_ids_are_errors(self):
        save_run("replay", self.record)
        with self.assertRaisesRegex(ValueError, "more than one"):
            read_run("group-01")
        save_run("scenario", {**self.record, "run_id": "empty", "source_document_ids": []})
        with patch("siem_lab.cli._client") as client:
            self.command("export", "alerts", "empty", expected=1)
            client.assert_not_called()

    def test_different_case_rejected(self):
        message = self.command("case", "review", "1", "--run-id", "group-01", expected=1)
        self.assertIn("different case", message)

    def test_review_has_real_rule_and_filter_without_answer(self):
        message = self.command("case", "review", "2", "--run-id", "group-01")
        self.assertIn('labels.lab_run_id: "group-01"', message)
        self.assertIn("example rule", message)
        self.assertIn("./lab export alerts group-01", message)
        self.assertNotIn("false_positive_alert", message)
        self.assertNotIn("close as approved maintenance", message)

    def test_nested_and_flat_rule_names(self):
        nested = {"kibana": {"alert": {"rule": {"name": "another rule"}}}}
        self.assertEqual(rule_names([self.alert, nested, self.alert]), ["another rule", "example rule"])

    def test_export_queries_only_this_run_even_when_snapshot_is_old(self):
        with patch("siem_lab.cli._client") as client:
            query = client.return_value.get_alerts
            query.return_value = [{"message": "a later alert"}]
            self.command("export", "alerts", "group-01")
            query.assert_called_once_with(["doc-a", "doc-b"])
            path = self.exports / "alerts-group-01.ndjson"
            self.assertEqual(json.loads(path.read_text()), query.return_value[0])

    def test_invalid_or_duplicate_id_blocked_before_indexing(self):
        with patch("siem_lab.cli._client") as client:
            for option, value in [("--run-id", "group-01"), ("--scenario-id", "../oops")]:
                self.command("replay", "baseline-benign", option, value, expected=1)
            client.return_value.bulk_index.assert_not_called()

    def test_interrupted_poll_preserves_event_ids(self):
        client = Mock()
        client.bulk_index.return_value = ["a", "b"]
        client.wait_for_alerts.side_effect = RuntimeError("offline")
        with self.assertRaisesRegex(RuntimeError, "offline"):
            run_scenario("windows-encoded-command", client, 1)
        run_id = client.bulk_index.call_args.args[0][0]["lab"]["run"]["id"]
        self.assertEqual(read_run(run_id)["source_document_ids"], ["a", "b"])

    def test_guided_web_case_only_uses_recorded_evidence(self):
        client = Mock()
        client.bulk_index.return_value = ["a", "b", "c"]
        client.wait_for_alerts.return_value = [self.alert]
        with patch("siem_lab.scenarios._web_documents") as live:
            result = run_scenario("web-exploit-probe", client, 1, guided=True)
        live.assert_not_called()
        self.assertEqual(read_run(result["run_id"]), result)
        self.assertEqual(result["documents_indexed"], 3)
        events = client.bulk_index.call_args.args[0]
        self.assertEqual([event["http"]["response"]["status_code"] for event in events], [404, 200, 403])
        self.assertNotEqual(events[0]["source"], events[1]["source"])
        self.assertEqual(events[0]["source"], events[2]["source"])

    def test_reset_needs_confirmation(self):
        with patch("siem_lab.cli._client") as client, patch("siem_lab.cli.stop_web") as stop:
            self.command("reset", expected=1)
            stop.assert_not_called()
            client.assert_not_called()
            self.command("reset", "--yes")
            stop.assert_called_once_with()
            client.return_value.delete_lab_data.assert_called_once_with()
            self.assertTrue(Path(self.saved["output_path"]).exists())
