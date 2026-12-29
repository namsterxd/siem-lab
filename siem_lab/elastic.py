from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .config import RuntimeConfig

ALERT_ALIAS = ".alerts-security.alerts-default"
LAB_TAG = {"term": {"kibana.alert.rule.tags": "siem-lab"}}
REQUEST_TIMEOUT = 30
POLL_SECONDS = 5


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class ElasticClient:
    def __init__(self, config: RuntimeConfig):
        self.config = config
        # local credentials should never go through an environment proxy.
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _request(
        self,
        method: str,
        path: str,
        *,
        payload: Any = None,
        kibana: bool = False,
        missing_ok: bool = False,
    ) -> dict[str, Any]:
        config = self.config
        base = config.kibana_url if kibana else config.elasticsearch_url
        user = config.kibana_username if kibana else config.elastic_username
        password = config.kibana_password if kibana else config.elastic_password
        token = base64.b64encode(f"{user}:{password}".encode()).decode("ascii")
        request = urllib.request.Request(base + path, method=method)
        request.add_unredirected_header("Authorization", f"Basic {token}")
        if kibana:
            request.add_header("kbn-xsrf", "siem-lab")
        if isinstance(payload, bytes):
            request.add_header("Content-Type", "application/x-ndjson")
            request.data = payload
        elif payload is not None:
            request.add_header("Content-Type", "application/json")
            request.data = json.dumps(payload).encode()

        try:
            with self.http.open(request, timeout=REQUEST_TIMEOUT) as response:
                return json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as exc:
            if missing_ok and exc.code == 404:
                return {}
            body = exc.read().decode(errors="replace")[:500]
            if exc.code == 401:
                body = "check that .env has the original password for this lab"
            raise ApiError(exc.code, f"{method} {path} returned {exc.code}. {body}") from exc
        except OSError as exc:
            raise RuntimeError(f"could not reach {base}. run ./lab up core and retry") from exc

    def _wait_until_ready(self, *, kibana: bool, timeout_seconds: int) -> None:
        name = "kibana" if kibana else "elasticsearch"
        path = "/api/status" if kibana else "/_cluster/health"
        deadline = time.monotonic() + timeout_seconds
        last_status = "starting"
        while time.monotonic() < deadline:
            try:
                status = self._request("GET", path, kibana=kibana)["status"]
                last_status = status["overall"]["level"] if kibana else status
                if last_status in {"available", "degraded", "green", "yellow"}:
                    return
            except ApiError as exc:
                if exc.status < 500:
                    raise
                last_status = str(exc)
            except RuntimeError as exc:
                last_status = str(exc)
            time.sleep(POLL_SECONDS)
        raise RuntimeError(
            f"{name} is still unavailable ({last_status}). "
            f"check docker compose --profile core logs --tail 30 {name}"
        )

    def wait_for_elasticsearch(self, timeout_seconds: int = 240) -> None:
        self._wait_until_ready(kibana=False, timeout_seconds=timeout_seconds)

    def wait_for_kibana(self, timeout_seconds: int = 300) -> None:
        self._wait_until_ready(kibana=True, timeout_seconds=timeout_seconds)

    def put_index_template(self) -> None:
        # the built-in logs-*-* template also matches these streams. use
        # exact values for lab filters, with full-text search on messages.
        payload = {
            "index_patterns": [self.config.index_pattern],
            "priority": 501,
            "data_stream": {},
            "template": {
                "settings": {"number_of_shards": 1, "number_of_replicas": 0},
                "mappings": {
                    "date_detection": False,
                    "dynamic_templates": [
                        {"strings": {"match_mapping_type": "string", "mapping": {"type": "keyword"}}}
                    ],
                    "properties": {
                        "@timestamp": {"type": "date"},
                        "message": {"type": "text"},
                        "source": {"properties": {"ip": {"type": "ip"}}},
                        "destination": {"properties": {"ip": {"type": "ip"}}},
                    },
                },
            },
        }
        self._request("PUT", "/_index_template/siem-lab-template", payload=payload)

    def ensure_data_view(self, title: str) -> None:
        view = {
            "id": "siem-lab-data-view",
            "name": "SIEM Lab Logs",
            "title": title,
            "timeFieldName": "@timestamp",
        }
        self._request(
            "POST",
            "/api/data_views/data_view",
            payload={"data_view": view, "override": True},
            kibana=True,
        )
        self._request(
            "POST",
            "/api/data_views/default",
            payload={"data_view_id": view["id"], "force": True},
            kibana=True,
        )

    def upsert_custom_rules(self, path: Path) -> None:
        endpoint = "/api/detection_engine/rules"
        for rule in json.loads(path.read_text(encoding="utf-8")):
            try:
                self._request("POST", endpoint, payload=rule, kibana=True)
            except ApiError as exc:
                if exc.status != 409:
                    raise
                self._request("PUT", endpoint, payload=rule, kibana=True)

    def bulk_index(self, documents: list[dict[str, Any]]) -> list[str]:
        if not documents:
            raise ValueError("this run has no events to index")
        lines = []
        for document in documents:
            event = document.copy()
            index = event.pop("target_index")
            lines.append(json.dumps({"create": {"_index": index}}))
            lines.append(json.dumps(event))
        payload = ("\n".join(lines) + "\n").encode()
        body = self._request("POST", "/_bulk?refresh=wait_for", payload=payload)
        created = [item["create"] for item in body["items"]]
        if body["errors"]:
            error = next(item["error"] for item in created if "error" in item)
            raise RuntimeError(f"could not index all events. {error}")
        if len(created) != len(documents) or any(not item.get("_id") for item in created):
            raise RuntimeError("elasticsearch did not return an id for every event")
        return [item["_id"] for item in created]

    def get_alerts(self, source_document_ids: list[str]) -> list[dict[str, Any]]:
        if not source_document_ids:
            return []
        filters = [LAB_TAG, {"terms": {"kibana.alert.ancestors.id": source_document_ids}}]
        payload = {
            "size": 500,
            "track_total_hits": True,
            "sort": [{"@timestamp": "asc"}],
            "query": {"bool": {"filter": filters}},
        }
        response = self._request("POST", f"/{ALERT_ALIAS}/_search", payload=payload, missing_ok=True)
        if not response:  # the alias may not exist until the first rule runs
            return []
        hits = response["hits"]
        if response.get("timed_out") or response.get("_shards", {}).get("failed"):
            raise RuntimeError("alert search was incomplete. retry the export")
        if hits["total"]["value"] > len(hits["hits"]):
            raise RuntimeError("too many alerts for one export. split the pack into smaller runs")
        return [hit["_source"] for hit in hits["hits"]]

    def wait_for_alerts(self, source_document_ids: list[str], timeout_seconds: int) -> list[dict[str, Any]]:
        if not source_document_ids:
            return []
        deadline = time.monotonic() + timeout_seconds
        while True:
            alerts = self.get_alerts(source_document_ids)
            remaining = deadline - time.monotonic()
            if alerts or remaining <= 0:
                return alerts
            time.sleep(min(POLL_SECONDS, remaining))

    def delete_lab_data(self) -> None:
        targets = [
            (self.config.index_pattern, {"exists": {"field": "lab.run.id"}}),
            (ALERT_ALIAS, LAB_TAG),
        ]
        for target, query in targets:
            result = self._request(
                "POST",
                f"/{target}/_delete_by_query?refresh=true&allow_no_indices=true&ignore_unavailable=true",
                payload={"query": query},
                missing_ok=True,
            )
            if result.get("failures") or result.get("version_conflicts") or result.get("timed_out"):
                raise RuntimeError(f"cleanup of {target} was incomplete. check elasticsearch and retry")
