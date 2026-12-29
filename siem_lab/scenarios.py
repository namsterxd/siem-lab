from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib import error, parse, request

from .config import SCENARIOS_DIR
from .docker import compose, gateway_logs
from .elastic import ElasticClient
from .packs import available_packs, prepare_pack_documents
from .runs import check_new_run, checked_id, save_run


@dataclass(frozen=True)
class Scenario:
    path: Path
    data: dict[str, Any]

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def mode(self) -> str:
        return self.data["mode"]

    @property
    def practice_packs(self) -> list[str]:
        return self.data.get("packs", []) if self.mode == "replay" else self.data.get("practice_packs", [])


def load_scenario(name: str) -> Scenario:
    path = SCENARIOS_DIR / f"{checked_id(name)}.json"
    if not path.exists():
        raise FileNotFoundError(f"missing scenario {name}")
    scenario = Scenario(path=path, data=json.loads(path.read_text(encoding="utf-8")))
    if scenario.id != name or scenario.mode not in {"replay", "live-web"}:
        raise ValueError(f"check the id and mode in {path.name}")
    if scenario.mode == "replay" and not scenario.practice_packs:
        raise ValueError(f"{path.name} needs at least one pack")
    for pack in scenario.practice_packs:
        if pack not in available_packs():
            raise ValueError(f"{path.name} references a missing pack named {pack}")
    if scenario.mode == "live-web":
        if "base_url" in scenario.data:
            raise ValueError(f"remove base_url from {path.name}. only the local lab gateway is supported")
        for spec in scenario.data["requests"]:
            path_value = spec["path"]
            if not path_value.startswith("/") or path_value.startswith("//") or "\\" in path_value:
                raise ValueError(f"{path.name} requires local paths starting with one slash")
    return scenario


def available_scenarios() -> list[str]:
    return sorted(path.stem for path in SCENARIOS_DIR.glob("*.json"))


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError("the lab gateway tried to redirect a request. stopping the scenario")


_LOCAL_HTTP = request.build_opener(request.ProxyHandler({}), _NoRedirect())


def _run_live_requests(base_url: str, requests_spec: list[dict[str, Any]]) -> None:
    for spec in requests_spec:
        method = spec.get("method", "GET").upper()
        full_url = base_url + spec["path"]
        headers = spec.get("headers", {})
        body = None
        if "json" in spec:
            body = json.dumps(spec["json"]).encode("utf-8")
            headers = {"Content-Type": "application/json", **headers}
        elif "body" in spec:
            body = spec["body"].encode("utf-8")
        repeat = int(spec.get("repeat", 1))
        for _ in range(repeat):
            req = request.Request(full_url, data=body, method=method, headers=headers)
            try:
                with _LOCAL_HTTP.open(req, timeout=10) as response:
                    response.read()
            except error.HTTPError as exc:
                # client errors are still gateway events. never follow a redirect.
                if not 400 <= exc.code < 500:
                    raise


def _wait_for_http(url: str, timeout_seconds: int = 90) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            req = request.Request(url, method="GET")
            with _LOCAL_HTTP.open(req, timeout=5) as response:
                if response.status < 500:
                    return
        except OSError:
            pass
        time.sleep(2)
    raise RuntimeError(f"Scenario service did not become reachable: {url}")


def _parse_gateway_logs(
    raw_logs: str, scenario_id: str, run_id: str, expected_outcome: str
) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []
    for line in raw_logs.splitlines():
        if not line.startswith("{"):
            continue
        payload = json.loads(line)
        parsed_uri = parse.urlsplit(payload["request_uri"])
        # trust is assigned by the pack author, never by a browser header.
        labels = {"lab_run_id": run_id, "lab_scenario_id": scenario_id}
        documents.append(
            {
                "target_index": "logs-lab.web-default",
                "@timestamp": payload["ts"],
                "message": f"{payload['request_method']} {payload['request_uri']} -> {payload['status']}",
                "event": {
                    "dataset": "lab.web",
                    "kind": "event",
                    "category": ["web"],
                    "type": ["access"],
                    "action": "http-request",
                    "outcome": "success" if int(payload["status"]) < 400 else "failure",
                },
                "http": {
                    "request": {"method": payload["request_method"]},
                    "response": {"status_code": int(payload["status"]), "bytes": int(payload["bytes_sent"])},
                },
                "url": {
                    "original": payload["request_uri"],
                    "path": parsed_uri.path or payload["path"],
                    "query": parsed_uri.query or payload.get("query", ""),
                },
                "source": {"ip": payload["remote_addr"]},
                "user_agent": {"original": payload.get("user_agent", "")},
                "labels": labels,
                "host": {"name": "siem-lab-web-gateway"},
                "lab": {
                    "run": {"id": run_id},
                    "scenario": {"id": scenario_id},
                    "expected_outcome": expected_outcome,
                    "source_type": "live-web",
                },
            }
        )
    return documents


def replay_documents(scenario: Scenario, run_id: str) -> list[dict[str, Any]]:
    documents = []
    for pack in scenario.practice_packs:
        prepared = prepare_pack_documents(
            pack,
            run_id=run_id,
            scenario_id=scenario.id,
            expected_outcome_override=scenario.data.get("expected_outcome"),
        )
        documents.extend(prepared.documents)
    return documents


def _web_documents(scenario: Scenario, run_id: str, gateway: str) -> list[dict[str, Any]]:
    try:
        compose("--profile", "web-vuln", "up", "-d", "juice-shop", "web-gateway")
        _wait_for_http(gateway)
        started_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        _run_live_requests(gateway, scenario.data["requests"])
        return _parse_gateway_logs(
            gateway_logs(started_at), scenario.id, run_id, scenario.data["expected_outcome"]
        )
    finally:
        stop_web()


def run_scenario(
    name: str, client: ElasticClient, alert_wait_seconds: int, *, guided: bool = False
) -> dict[str, Any]:
    scenario = load_scenario(name)
    run_id = uuid.uuid4().hex[:12]
    check_new_run(run_id)
    # guided cases always use the same evidence as the offline lesson.
    if scenario.mode == "replay" or guided:
        documents = replay_documents(scenario, run_id)
    else:
        documents = _web_documents(scenario, run_id, client.config.gateway_url)
    ids = client.bulk_index(documents)
    result = {
        "scenario_id": scenario.id,
        "run_id": run_id,
        "expected_alerts": scenario.data.get("expected_alerts", []),
        "expected_non_alerts": scenario.data.get("expected_non_alerts", []),
        "documents_indexed": len(documents),
        "source_document_ids": ids,
    }
    # keep the run exportable even if polling is interrupted.
    save_run("scenario", result)
    result["alerts"] = client.wait_for_alerts(ids, alert_wait_seconds)
    return save_run("scenario", result)


def stop_web() -> None:
    compose("--profile", "web-vuln", "stop", "web-gateway", "juice-shop")


def stop_scenario(name: str) -> None:
    if load_scenario(name).mode == "live-web":
        stop_web()
