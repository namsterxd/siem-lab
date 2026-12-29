from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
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
        if not isinstance(event.get("message"), str) or not event["message"].strip():
            raise ValueError(f"{location} needs a log message")
        documents.append(event)
    if not documents:
        raise ValueError(f"{path.name} contains no events")
    return documents


def _timed_documents(name: str) -> list[dict[str, Any]]:
    """use one clock for the whole pack, including timestamps inside source messages."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    documents = load_pack(name)
    for doc in documents:
        value = doc["@timestamp"]
        if value.startswith(TIMESTAMP_PREFIX):
            seconds = int(value[len(TIMESTAMP_PREFIX) : -len(TIMESTAMP_SUFFIX)])
            stamp = now - timedelta(seconds=seconds)
        else:
            stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                raise ValueError(f"{name} needs a timezone in @timestamp")
            stamp = stamp.astimezone(timezone.utc)
        doc["@timestamp"] = stamp.isoformat().replace("+00:00", "Z")
        message = doc["message"]
        if "__NGINX_TIME__" in message:
            # nginx uses english month names regardless of the learner's locale.
            month = format_datetime(stamp).split()[2]
            message = message.replace("__NGINX_TIME__", f"{stamp:%d}/{month}/{stamp:%Y:%H:%M:%S %z}")
        message = message.replace("__EPOCH__", f"{stamp.timestamp():.3f}")
        message = message.replace(
            "__SYSMON_TIME__", stamp.replace(tzinfo=None).isoformat(" ", "milliseconds")
        )
        doc["message"] = message.replace("__ISO_TIME__", doc["@timestamp"])
    return documents


def prepare_pack_documents(
    name: str,
    *,
    run_id: str,
    scenario_id: str,
    expected_outcome_override: str | None = None,
) -> PackResult:
    documents = _timed_documents(name)
    for doc in documents:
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
    for event in _timed_documents(name):
        event_time = datetime.fromisoformat(event["@timestamp"].replace("Z", "+00:00")).timestamp()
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
