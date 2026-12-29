from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import CASES_DIR
from .scenarios import load_scenario
from .terminal import prose

REQUIRED_KEYS = {
    "id",
    "title",
    "scenario_id",
    "difficulty",
    "analyst_role",
    "case_type",
    "starter_path_order",
    "expected_verdict",
    "recommended_action",
    "practice_fields",
    "learning_objectives",
    "mitre_attack",
    "triage_questions",
    "evidence_to_check",
    "suggested_filters",
    "hints",
    "iocs",
    "escalation_guidance",
}


@dataclass(frozen=True)
class Case:
    path: Path
    data: dict[str, Any]

    @property
    def id(self) -> str:
        return str(self.data["id"])

    @property
    def title(self) -> str:
        return str(self.data["title"])

    @property
    def scenario_id(self) -> str:
        return str(self.data["scenario_id"])

    @property
    def starter_path_order(self) -> int:
        return int(self.data["starter_path_order"])

    @property
    def brief_path(self) -> Path:
        return self.path / "brief.md"

    @property
    def context_path(self) -> Path:
        return self.path / "context.md"

    @property
    def answer_path(self) -> Path:
        return self.path / "answer.md"


def _load_case_data(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    missing = REQUIRED_KEYS - data.keys()
    if missing:
        missing_list = ", ".join(sorted(missing))
        raise ValueError(f"{path.parent.name} needs these case fields: {missing_list}")
    if data["id"] != path.parent.name:
        raise ValueError(f"case id must match the folder {path.parent.name}")
    if data["recommended_action"] not in {"close", "escalate"}:
        raise ValueError(f"choose close or escalate for {path.parent.name}")
    for key in ("practice_fields", "hints", "suggested_filters"):
        items = data[key]
        if (
            not isinstance(items, list)
            or not items
            or not all(isinstance(item, str) and item for item in items)
        ):
            raise ValueError(f"{path.parent.name} needs a list of {key}")
    if not all("{run_id}" in query for query in data["suggested_filters"]):
        raise ValueError(f"{path.parent.name} needs {{run_id}} in every search filter")
    if not load_scenario(data["scenario_id"]).practice_packs:
        raise ValueError(f"{path.parent.name} needs recorded events for practice")
    return data


def load_case(name: str) -> Case:
    for case in load_all_cases():
        if name in {case.id, str(case.starter_path_order)}:
            return case
    raise ValueError(f"unknown case '{name}'. run ./lab case list for the case numbers")


def available_cases() -> list[str]:
    return [case.id for case in load_all_cases()]


def load_all_cases() -> list[Case]:
    cases: list[Case] = []
    for path in sorted(CASES_DIR.glob("*/case.json")):
        case = Case(path=path.parent, data=_load_case_data(path))
        if case.starter_path_order < 1 or any(c.starter_path_order == case.starter_path_order for c in cases):
            raise ValueError(f"{case.id} needs a unique positive starter_path_order")
        for doc_path in (case.brief_path, case.context_path, case.answer_path):
            if not doc_path.is_file():
                raise FileNotFoundError(f"missing case document {doc_path}")
        cases.append(case)
    if not cases:
        raise FileNotFoundError(
            "no cases found. use ./lab from the repository or install with pip install -e ."
        )
    return sorted(cases, key=lambda item: (item.starter_path_order, item.id))


def read_case_doc(case: Case, doc_name: str) -> str:
    doc_path = case.path / f"{doc_name}.md"
    return prose(doc_path.read_text(encoding="utf-8").strip())


def render_suggested_filters(case: Case, run_id: str) -> list[str]:
    filters = case.data.get("suggested_filters", [])
    return [str(item).replace("{run_id}", run_id) for item in filters]
