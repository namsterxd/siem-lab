"""guided, read-only practice using the same events as the elastic cases."""

from __future__ import annotations

import sys
from datetime import datetime
from typing import Any

from .cases import Case, load_all_cases, read_case_doc
from .scenarios import load_scenario, replay_documents
from .terminal import accent, bold, evidence, log_message, prose


def _event_time(event: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(event["@timestamp"].replace("Z", "+00:00"))


def _field(event: dict[str, Any], path: str) -> Any:
    value = event
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _events(case: Case) -> list[dict[str, Any]]:
    scenario = load_scenario(case.scenario_id)
    return sorted(replay_documents(scenario, run_id="practice"), key=_event_time)


def timeline(case: Case, events: list[dict[str, Any]] | None = None, *, view: str = "both") -> str:
    if events is None:
        events = _events(case)
    start = _event_time(events[0])
    fields = case.data["practice_fields"]
    label_width = max(map(len, fields))
    heading = "parsed fields" if view == "fields" else "timeline"
    lines = [f"{accent(heading)} | {len(events)} events | elapsed time and utc"]
    for event in events:
        stamp = _event_time(event)
        minutes, seconds = divmod(round((stamp - start).total_seconds()), 60)
        dataset = _field(event, "event.dataset") or event["target_index"]
        host = _field(event, "host.name") or "-"
        elapsed = f"+{minutes:02}:{seconds:02}"
        lines.append(f"\n{accent(elapsed)}  {stamp:%Y-%m-%d %H:%M:%SZ}  {bold(host)}  {dataset}")
        if view != "fields":
            lines.append(log_message(event["message"]))
        if view != "logs":
            for field in fields:
                value = _field(event, field)
                if value is not None:
                    if isinstance(value, bool):
                        value = str(value).lower()
                    lines.append(evidence(field, str(value), label_width))
    return "\n".join(lines)


def _prompt(case: Case, events: list[dict[str, Any]]) -> str | None:
    hints = iter(case.data["hints"])
    prompt = prose("`logs`  `fields`  `context`  `hint`  |  **close**  **escalate**  **quit**  >") + " "
    while True:
        try:
            decision = input(prompt).strip().lower()
        except EOFError:
            print()
            return None
        if decision == "quit":
            return None
        if decision in {"close", "escalate"}:
            return decision
        if decision in {"logs", "fields"}:
            print(f"\n{timeline(case, events, view=decision)}\n")
        elif decision == "context":
            print(f"\n{read_case_doc(case, 'context')}\n")
        elif decision == "hint":
            hint = next(hints, "no more hints. pick the action best supported by the evidence.")
            print(prose(f"**hint**  {hint}"))
        else:
            print("type one of the words shown and press enter.")


def practice(case: Case, decision: str | None) -> None:
    number = case.starter_path_order
    events = _events(case)
    print(f"{accent(f'case {number}')} | {bold(case.title)} | offline practice\n")
    print(read_case_doc(case, "brief"))
    interactive = decision is None and sys.stdin.isatty()
    view = "logs" if interactive else "both"
    print(f"\n{timeline(case, events, view=view)}\n")
    if interactive:
        print(prose("type `context` for supporting records or `fields` for a breakdown of each log."))
        print(prose("**close** if explained or **escalate** for further review. pick two facts.") + "\n")
        decision = _prompt(case, events)
        if decision is None:
            return
    elif decision is None:
        print(f"{accent('context')}    ./lab case context {number}")
        print(f"{accent('hint')}       ./lab case hint {number}")
        print(f"{accent('decide')}     ./lab practice {number} --decision close   (or use escalate)")
        return
    else:
        print(read_case_doc(case, "context") + "\n")

    action = case.data["recommended_action"]
    if decision == action:
        print(prose("**your decision matches the case review.** compare your evidence below."))
    else:
        print(prose(f"you chose **{decision}**. the case review recommends **{action}**. here is why."))
    print()
    print(read_case_doc(case, "answer"))
    print(f"\n{prose(case.data['escalation_guidance'])}")
    next_case = next((c for c in load_all_cases() if c.starter_path_order > number), None)
    if next_case:
        command = f"./lab practice {next_case.starter_path_order}"
        print(f"\n{accent('next case')}  {bold(command)}")
    else:
        print(
            "\n"
            + prose("**you finished the practice set.** try the same cases in kibana with `./lab first-run`")
        )
