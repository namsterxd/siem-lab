"""keep evidence and alert exports tied to one run."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config import EXPORTS_DIR


def checked_id(value: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value):
        raise ValueError(
            "use 1 to 64 letters, numbers, hyphens or underscores, starting with a letter or number"
        )
    return value


def _matches(run_id: str) -> list[Path]:
    # a suffix can also match a longer id like 'class-01'. check the stored id.
    checked_id(run_id)
    return [
        path
        for prefix in ("replay", "scenario")
        for path in EXPORTS_DIR.glob(f"{prefix}-*-{run_id}.json")
        if json.loads(path.read_text(encoding="utf-8")).get("run_id") == run_id
    ]


def check_new_run(run_id: str) -> None:
    if _matches(run_id):
        raise ValueError(f"run {run_id} already exists. leave out --run-id to generate a new one")


def save_run(kind: str, result: dict[str, Any]) -> dict[str, Any]:
    run_id = checked_id(result["run_id"])
    scenario_id = checked_id(result["scenario_id"])
    EXPORTS_DIR.mkdir(exist_ok=True, parents=True)
    path = EXPORTS_DIR / f"{kind}-{scenario_id}-{run_id}.json"
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return {**result, "output_path": str(path)}


def read_run(run_id: str) -> dict[str, Any]:
    matches = _matches(run_id)
    if not matches:
        raise ValueError(f"no record for run {run_id}. copy the run id printed by the lab")
    if len(matches) > 1:
        raise ValueError(f"more than one record for {run_id}. check the files in exports/")
    path = matches[0]
    record = json.loads(path.read_text(encoding="utf-8"))
    ids = record.get("source_document_ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(item, str) and item for item in ids):
        raise ValueError(f"{path.name} has no usable event ids. start a fresh run")
    return {**record, "output_path": str(path)}


def rule_names(alerts: list[dict[str, Any]]) -> list[str]:
    # elastic exports can contain literal dotted keys or nested objects.
    names = set()
    for alert in alerts:
        nested = alert.get("kibana", {}).get("alert", {}).get("rule", {})
        name = alert.get("kibana.alert.rule.name") or nested.get("name")
        if name:
            names.add(name)
    return sorted(names)
