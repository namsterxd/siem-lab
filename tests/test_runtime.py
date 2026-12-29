from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from siem_lab import config
from siem_lab.docker import ensure_docker
from siem_lab.elastic import ALERT_ALIAS, LAB_TAG, ApiError, ElasticClient
from siem_lab.packs import available_packs, load_pack
from siem_lab.scenarios import _parse_gateway_logs, available_scenarios, load_scenario


def local_settings():
    settings = config.parse_env_file(config.ENV_EXAMPLE_PATH)
    settings.update({key: "x" * length for key, length in config.SECRET_LENGTHS.items()})
    return settings


class SetupTests(unittest.TestCase):
    def test_bootstrap_generates_private_settings_once(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(config, "ENV_PATH", Path(tmp) / ".env"):
            path = config.ensure_env_file()
            settings = config.load_env()
            config.runtime_config(settings)
            config.ensure_env_file()
            self.assertEqual(settings, config.load_env())
            self.assertEqual(
                len({settings[key] for key in config.SECRET_LENGTHS}), len(config.SECRET_LENGTHS)
            )
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o077, 0)

    def test_non_default_loopback_ports(self):
        settings = local_settings()
        settings.update(
            ES_PORT="127.0.0.1:19200", KIBANA_PORT="127.0.0.1:15601", JUICE_SHOP_PORT="127.0.0.1:18080"
        )
        runtime = config.runtime_config(settings)
        self.assertEqual(runtime.elasticsearch_url, "http://127.0.0.1:19200")
        self.assertEqual(runtime.kibana_url, "http://127.0.0.1:15601")
        self.assertEqual(runtime.gateway_url, "http://127.0.0.1:18080")

    def test_bad_settings_fail_early(self):
        for key, value in [
            ("ES_PORT", "0.0.0.0:9200"),
            ("KIBANA_PORT", "5601"),
            ("JUICE_SHOP_PORT", "127.0.0.1:99999"),
            ("KIBANA_PORT", "127.0.0.1:9200"),
            ("ELASTIC_PASSWORD", "BOOTSTRAP_GENERATES_RANDOM_PASSWORD"),
            ("KIBANA_ENCRYPTION_KEY", "short"),
            ("LAB_ALERT_WAIT_SECONDS", "0"),
            ("LAB_INDEX_PATTERN", "*"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                config.runtime_config({**local_settings(), key: value})

    def test_missing_docker_suggests_offline_path(self):
        with patch("shutil.which", return_value=None), self.assertRaisesRegex(RuntimeError, "./lab practice"):
            ensure_docker()

    def test_docker_daemon_checked(self):
        with patch("shutil.which", return_value="docker"), patch("subprocess.run") as run:
            run.side_effect = [Mock(returncode=0), Mock(returncode=1)]
            with self.assertRaisesRegex(RuntimeError, "docker info"):
                ensure_docker()


class ContentTests(unittest.TestCase):
    def test_scenarios_rules_and_packs_are_consistent(self):
        rules = json.loads(config.RULES_PATH.read_text(encoding="utf-8"))
        ids = {rule["rule_id"] for rule in rules}
        self.assertEqual(len(ids), len(rules))
        for rule in rules:
            self.assertIn("siem-lab", rule["tags"])
            self.assertEqual(rule["index"], [config.LAB_INDEX_PATTERN])
        for name in available_scenarios():
            scenario = load_scenario(name)
            positive = set(scenario.data["expected_alerts"])
            negative = set(scenario.data["expected_non_alerts"])
            self.assertFalse(positive & negative)
            self.assertLessEqual(positive | negative, ids)
        for name in available_packs():
            self.assertTrue(load_pack(name))

    def test_pack_errors_identify_the_file_and_line(self):
        invalid = ["{", "[]", "{}", '{"target_index":"other"}', '{"target_index":"logs-lab.test"}']
        with tempfile.TemporaryDirectory() as tmp, patch("siem_lab.packs.PACKS_DIR", Path(tmp)):
            for line in invalid:
                (Path(tmp) / "broken.ndjson").write_text("\n" + line)
                with self.assertRaisesRegex(ValueError, "broken.ndjson line 2"):
                    load_pack("broken")

    def test_external_web_targets_rejected_when_loading(self):
        scenario = {"id": "sample", "mode": "live-web", "requests": [{"path": "//example.org"}]}
        with tempfile.TemporaryDirectory() as tmp, patch("siem_lab.scenarios.SCENARIOS_DIR", Path(tmp)):
            path = Path(tmp) / "sample.json"
            path.write_text(json.dumps(scenario))
            with self.assertRaisesRegex(ValueError, "local paths"):
                load_scenario("sample")
            path.write_text(json.dumps({**scenario, "base_url": "https://example.org"}))
            with self.assertRaisesRegex(ValueError, "base_url"):
                load_scenario("sample")

    def test_user_agent_alone_does_not_grant_trust(self):
        log = {
            "user_agent": "TrustedScanner/1.0",
            "request_method": "GET",
            "request_uri": "/health",
            "status": 200,
            "bytes_sent": 10,
            "ts": "2026-01-01T00:00:00Z",
            "remote_addr": "127.0.0.1",
        }
        event = _parse_gateway_logs(json.dumps(log), "sample", "test01", "benign")[0]
        self.assertEqual(event["message"], json.dumps(log))
        self.assertNotIn("allowlisted", event["labels"])
        self.assertEqual(event["lab"]["run"]["id"], "test01")


class ElasticTests(unittest.TestCase):
    def setUp(self):
        self.client = ElasticClient(config.runtime_config(local_settings()))
        self.request = Mock()
        self.client._request = self.request

    def test_empty_ids_never_query_every_alert(self):
        self.assertEqual(self.client.get_alerts([]), [])
        self.assertEqual(self.client.wait_for_alerts([], 60), [])
        self.request.assert_not_called()

    def test_alerts_scoped_by_tag_and_event_id(self):
        self.request.return_value = {
            "hits": {"total": {"value": 1}, "hits": [{"_source": {"message": "hit"}}]}
        }
        self.assertEqual(self.client.get_alerts(["abc"]), [{"message": "hit"}])
        call = self.request.call_args
        self.assertEqual(call.args, ("POST", f"/{ALERT_ALIAS}/_search"))
        filters = call.kwargs["payload"]["query"]["bool"]["filter"]
        self.assertIn(LAB_TAG, filters)
        self.assertIn({"terms": {"kibana.alert.ancestors.id": ["abc"]}}, filters)

    def test_incomplete_query_is_not_a_clean_export(self):
        self.request.return_value = {"hits": {"total": {"value": 1}, "hits": []}}
        with self.assertRaises(RuntimeError):
            self.client.get_alerts(["abc"])

    def test_bulk_keeps_input_and_checks_response(self):
        doc = {"target_index": "logs-lab.test", "message": "one"}
        self.request.return_value = {"errors": False, "items": [{"create": {"_id": "a"}}]}
        self.assertEqual(self.client.bulk_index([doc]), ["a"])
        self.assertIn("target_index", doc)
        payload = self.request.call_args.kwargs["payload"]
        self.assertTrue(payload.endswith(b"\n"))
        self.assertEqual(json.loads(payload.splitlines()[1]), {"message": "one"})
        self.request.return_value = {"errors": False, "items": []}
        with self.assertRaises(RuntimeError):
            self.client.bulk_index([doc])

    def test_rule_conflict_is_the_only_reason_to_update(self):
        self.request.side_effect = ApiError(403, "other error 409")
        with self.assertRaises(ApiError):
            self.client.upsert_custom_rules(config.RULES_PATH)
        self.request.assert_called_once()

    def test_cleanup_scopes_both_queries_and_reports_failures(self):
        self.request.return_value = {"deleted": 1}
        self.client.delete_lab_data()
        events, alerts = self.request.call_args_list
        self.assertTrue(events.args[1].startswith("/logs-lab.*/_delete_by_query"))
        self.assertEqual(events.kwargs["payload"]["query"], {"exists": {"field": "lab.run.id"}})
        self.assertEqual(alerts.kwargs["payload"]["query"], LAB_TAG)
        self.request.return_value = {"failures": ["partial"]}
        with self.assertRaisesRegex(RuntimeError, "incomplete"):
            self.client.delete_lab_data()
