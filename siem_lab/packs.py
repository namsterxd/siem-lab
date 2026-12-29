from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from .config import PACKS_DIR

TIMESTAMP_PREFIX = "__NOW_MINUS_"
TIMESTAMP_SUFFIX = "__"


@dataclass(frozen=True)
class PackResult:
    documents: list[dict[str, Any]]
    run_id: str
    scenario_id: str


def available_packs() -> list[str]:
    return sorted(path.stem for path in PACKS_DIR.glob("*.ndjson"))


def load_pack(name: str) -> list[dict[str, Any]]:
    path = PACKS_DIR / f"{name}.ndjson"
    if name not in available_packs():
        raise FileNotFoundError(f"no pack named {name} in packs/")
    documents: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        location = f"{path.name} line {number}"
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{location} is invalid json. {exc.msg}") from exc
        if not isinstance(event, dict) or not re.fullmatch(
            r"logs-lab\.[a-z0-9][a-z0-9._-]*", str(event.get("target_index"))
        ):
            raise ValueError(f"{location} needs a target_index beginning with logs-lab.")
        timestamp = event.get("@timestamp")
        if not isinstance(timestamp, str) or not timestamp:
            raise ValueError(f"{location} needs an @timestamp")
        if timestamp.startswith("__") and not re.fullmatch(r"__NOW_MINUS_[0-9]+__", timestamp):
            raise ValueError(f"{location} needs a timestamp like __NOW_MINUS_150__")
        documents.append(event)
    if not documents:
        raise ValueError(f"{path.name} contains no events")
    return documents


def _resolve_timestamp(value: str) -> str:
    if value.startswith(TIMESTAMP_PREFIX) and value.endswith(TIMESTAMP_SUFFIX):
        seconds = int(value[len(TIMESTAMP_PREFIX) : -len(TIMESTAMP_SUFFIX)])
        resolved = datetime.now(timezone.utc) - timedelta(seconds=seconds)
        return resolved.isoformat().replace("+00:00", "Z")
    return value


def prepare_pack_documents(
    name: str,
    *,
    run_id: str,
    scenario_id: str,
    expected_outcome_override: str | None = None,
) -> PackResult:
    documents = load_pack(name)
    for doc in documents:
        doc["@timestamp"] = _resolve_timestamp(doc["@timestamp"])
        labels = doc.setdefault("labels", {})
        labels["lab_run_id"] = run_id
        labels["lab_scenario_id"] = scenario_id
        lab = doc.setdefault("lab", {})
        run = lab.setdefault("run", {})
        scenario = lab.setdefault("scenario", {})
        run["id"] = run_id
        scenario["id"] = scenario_id
        if expected_outcome_override:
            lab["expected_outcome"] = expected_outcome_override
    return PackResult(documents=documents, run_id=run_id, scenario_id=scenario_id)


def render_splunk_events(name: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for event in load_pack(name):
        resolved = _resolve_timestamp(event["@timestamp"])
        event_time = datetime.fromisoformat(resolved.replace("Z", "+00:00")).timestamp()
        event["@timestamp"] = resolved
        host_name = event.get("host", {}).get("name", "siem-lab")
        sourcetype = event.get("event", {}).get("dataset", "lab:generic")
        events.append(
            {
                "time": event_time,
                "host": host_name,
                "source": "siem-lab",
                "sourcetype": sourcetype,
                "event": event,
            }
        )
    return events
