"""guided, read-only practice using the same events as the elastic cases."""

from __future__ import annotations

import sys
from datetime import datetime
from typing import Any

from .cases import Case, load_all_cases, read_case_doc
from .scenarios import load_scenario, replay_documents


def _event_time(event: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(event["@timestamp"].replace("Z", "+00:00"))


def _field(event: dict[str, Any], path: str) -> Any:
    value = event
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def timeline(case: Case) -> str:
    scenario = load_scenario(case.scenario_id)
    events = sorted(replay_documents(scenario, run_id="practice"), key=_event_time)
    start = _event_time(events[0])
    lines = [f"timeline | {len(events)} events | time since the first event"]
    for event in events:
        elapsed = round((_event_time(event) - start).total_seconds())
        minutes, seconds = divmod(elapsed, 60)
        dataset = _field(event, "event.dataset") or event["target_index"]
        lines.append(f"\n+{minutes:02}:{seconds:02}  {dataset}")
        for field in case.data["practice_fields"]:
            value = _field(event, field)
            if value is not None:
                if isinstance(value, bool):
                    value = str(value).lower()
                lines.append(f"        {field} = {value}")
    return "\n".join(lines)


def _prompt(case: Case) -> str | None:
    hints = iter(case.data["hints"])
    while True:
        try:
            decision = input("choose close, escalate, hint or quit > ").strip().lower()
        except EOFError:
            print()
            return None
        if decision == "quit":
            return None
        if decision == "hint":
            print(next(hints, "no more hints. pick the action best supported by the evidence."))
        elif decision in {"close", "escalate"}:
            return decision
        else:
            print("type one of the four words and press enter.")


def practice(case: Case, decision: str | None) -> None:
    number = case.starter_path_order
    print(f"case {number} | {case.title} | offline practice\n")
    print(read_case_doc(case, "brief"))
    print(f"\n{timeline(case)}\n")
    print("pick two facts to support your decision.")
    print("close = record why the activity is explained")
    print("escalate = ask another analyst to investigate\n")

    if decision is None and sys.stdin.isatty():
        decision = _prompt(case)
    if decision is None:
        print(f"hint       ./lab case hint {number}")
        print(f"decide     ./lab practice {number} --decision close   (or use escalate)")
        return

    action = case.data["recommended_action"]
    if decision == action:
        print("your decision matches the case review. compare your evidence below.\n")
    else:
        print(f"you chose {decision}. the case review recommends {action}. here is why.\n")
    print(read_case_doc(case, "answer"))
    print(f"\n{case.data['escalation_guidance']}")
    next_case = next((c for c in load_all_cases() if c.starter_path_order > number), None)
    if next_case:
        print(f"\nnext case  ./lab practice {next_case.starter_path_order}")
    else:
        print("\nyou finished the practice set. try the same cases in kibana with ./lab first-run")
