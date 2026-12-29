from __future__ import annotations

import io
import re
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from unittest.mock import patch

from siem_lab.cases import load_all_cases, load_case, read_case_doc
from siem_lab.cli import main
from siem_lab.packs import available_packs, prepare_pack_documents, render_splunk_events
from siem_lab.scenarios import load_scenario, replay_documents


def events(number):
    case = load_case(str(number))
    return replay_documents(load_scenario(case.scenario_id), "sample001")


class EvidenceTests(unittest.TestCase):
    def test_interactive_views_use_one_timeline_and_keep_the_answer_hidden(self):
        output = io.StringIO()
        with (
            redirect_stdout(output),
            patch("sys.stdin.isatty", return_value=True),
            patch("builtins.input", side_effect=["fields", "context", "logs", "quit"]),
            patch("siem_lab.practice.replay_documents", wraps=replay_documents) as replay,
        ):
            self.assertEqual(main(["practice", "2"]), 0)
        replay.assert_called_once()
        text = output.getvalue()
        first, remaining = text.split("parsed fields", 1)
        self.assertIn("Accepted publickey", first)
        self.assertNotIn("ticket 42", first)
        self.assertIn("source.port =", remaining)
        self.assertIn("ticket 42", remaining)
        self.assertIn("Accepted publickey", remaining)
        self.assertNotIn("example note", text)
        stamps = re.findall(r"\+00:00  (\S+ \S+Z)", text)
        self.assertEqual(len(stamps), 3)
        self.assertEqual(len(set(stamps)), 1)

    def test_context_command_matches_the_record_in_each_case(self):
        for case in load_all_cases():
            with self.subTest(case=case.id), redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(["case", "context", case.id]), 0)
                text = output.getvalue().strip()
                self.assertEqual(text, read_case_doc(case, "context"))
                self.assertNotIn("example note", text)

    def test_ssh_session_and_bastion_record_agree(self):
        login, opened, command, disconnect = events(2)
        ticket = read_case_doc(load_case("2"), "context")
        self.assertEqual(login["source"], disconnect["source"])
        self.assertEqual(login["process"], opened["process"])
        self.assertEqual(login["process"], disconnect["process"])
        self.assertIn(f"port {login['source']['port']}", login["message"])
        for value in login["source"].values():
            self.assertIn(str(value), ticket)
        self.assertIn(command["process"]["command_line"], command["message"])
        self.assertIn(command["user"]["effective"]["name"], ticket)

    def test_nginx_access_lines_agree_with_their_searchable_fields(self):
        scan, probe = events(3), events(4)
        self.assertEqual(scan[0]["user_agent"], probe[0]["user_agent"])
        self.assertNotEqual(scan[0]["labels"]["allowlisted"], probe[0]["labels"]["allowlisted"])
        for event in scan + probe:
            stamp = datetime.fromisoformat(event["@timestamp"].replace("Z", "+00:00"))
            response = event["http"]["response"]
            line = event["message"]
            self.assertTrue(line.startswith(event["source"]["ip"] + " - - ["))
            self.assertIn(f"{stamp:%Y:%H:%M:%S %z}]", line)
            self.assertIn(f'"GET {event["url"]["path"]} HTTP/1.1"', line)
            self.assertIn(f" {response['status_code']} {response['body']['bytes']} ", line)
            self.assertTrue(line.endswith(f'"{event["user_agent"]["original"]}"'))

    def test_sysmon_links_the_parent_without_exposing_a_payload(self):
        parent, child = events(5)
        self.assertEqual(parent["process"]["pid"], child["process"]["parent"]["pid"])
        identifier = parent["process"]["entity_id"]
        self.assertIn(f"ProcessGuid: {identifier}", parent["message"])
        self.assertIn(f"ParentProcessGuid: {identifier}", child["message"])
        self.assertIn("-EncodedCommand [REDACTED]", parent["message"])
        self.assertIn(parent["process"]["command_line"], child["message"])
        self.assertEqual(parent["process"]["command_line"], parent["powershell"]["command"]["value"])

    def test_replay_and_splunk_render_the_same_messages_across_midnight(self):
        with patch("siem_lab.packs.datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 1, 1, 0, 2, 35, tzinfo=timezone.utc)
            for pack in available_packs():
                docs = prepare_pack_documents(pack, run_id="test", scenario_id=pack).documents
                exported = render_splunk_events(pack)
                self.assertEqual(len(docs), len(exported))
                for doc, row in zip(docs, exported):
                    self.assertNotRegex(doc["message"], r"__[A-Z_]+__")
                    self.assertEqual(row["event"]["message"], doc["message"])
                    stamp = datetime.fromisoformat(doc["@timestamp"].replace("Z", "+00:00"))
                    self.assertEqual(row["time"], stamp.timestamp())
            first, middle, last = events(4)
            self.assertIn("[31/Dec/2025:23:59:55 +0000]", first["message"])
            self.assertIn("[01/Jan/2026:00:00:02 +0000]", middle["message"])
            self.assertIn("[01/Jan/2026:00:00:07 +0000]", last["message"])
