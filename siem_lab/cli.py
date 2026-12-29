from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any

from .cases import Case, load_all_cases, load_case, read_case_doc, render_suggested_filters
from .config import (
    ENV_PATH,
    EXPORTS_DIR,
    RULES_PATH,
    ensure_directories,
    ensure_env_file,
    load_env,
    runtime_config,
)
from .docker import compose, ensure_docker
from .elastic import ElasticClient
from .packs import available_packs, prepare_pack_documents, render_splunk_events
from .practice import practice
from .runs import check_new_run, checked_id, read_run, rule_names, save_run
from .scenarios import available_scenarios, run_scenario, stop_scenario, stop_web
from .terminal import accent, bold, prose


def _client() -> ElasticClient:
    if not ENV_PATH.is_file():
        raise RuntimeError("start the elastic lab with ./lab first-run or try ./lab practice offline")
    return ElasticClient(runtime_config(load_env()))


def _ensure_bootstrap_ready() -> tuple[Path, dict[str, str]]:
    ensure_docker()
    path = ensure_env_file()
    env = load_env()
    runtime_config(env)
    ensure_directories()
    return path, env


def _start_core_services(env: dict[str, str]) -> ElasticClient:
    client = ElasticClient(runtime_config(env))
    print("starting elasticsearch and kibana. the first download can take several minutes.", flush=True)
    compose("--profile", "core", "up", "-d", "elasticsearch", "stack-setup", "kibana")
    print("waiting for the services to respond...", flush=True)
    client.wait_for_elasticsearch()
    client.wait_for_kibana()
    print("configuring the log view and lab rules...", flush=True)
    client.put_index_template()
    client.ensure_data_view(client.config.index_pattern)
    client.upsert_custom_rules(RULES_PATH)
    return client


def _replay_pack(
    client: ElasticClient,
    pack: str,
    *,
    run_id: str | None = None,
    scenario_id: str | None = None,
    expected_outcome: str | None = None,
) -> dict[str, Any]:
    run_id = uuid.uuid4().hex[:12] if run_id is None else checked_id(run_id)
    scenario_id = checked_id(scenario_id if scenario_id is not None else pack)
    check_new_run(run_id)
    prepared = prepare_pack_documents(
        pack,
        run_id=run_id,
        scenario_id=scenario_id,
        expected_outcome_override=expected_outcome,
    )
    ids = client.bulk_index(prepared.documents)
    return save_run(
        "replay",
        {
            "run_id": run_id,
            "scenario_id": scenario_id,
            "pack": pack,
            "documents_indexed": len(prepared.documents),
            "source_document_ids": ids,
        },
    )


def cmd_bootstrap(_: argparse.Namespace) -> None:
    path, _ = _ensure_bootstrap_ready()
    print(f"local settings ready in {path}\nnext  ./lab up core")


def cmd_up(_: argparse.Namespace) -> None:
    _, env = _ensure_bootstrap_ready()
    client = _start_core_services(env)
    print(f"lab ready at {client.config.kibana_url}\nnext  ./lab case start 1")


def cmd_stop(_: argparse.Namespace) -> None:
    if not ENV_PATH.is_file():
        print("no local settings yet. use ./lab first-run to start the lab")
        return
    compose("--profile", "*", "stop")
    print("lab stopped. your data is saved. resume with ./lab up core")


def cmd_replay(args: argparse.Namespace) -> None:
    result = _replay_pack(
        _client(),
        args.pack,
        run_id=args.run_id,
        scenario_id=args.scenario_id,
        expected_outcome=args.expected_outcome,
    )
    print(json.dumps(result, indent=2))


def cmd_first_run(_: argparse.Namespace) -> None:
    baseline = load_all_cases()[0]
    path, env = _ensure_bootstrap_ready()
    client = _start_core_services(env)
    result = _replay_pack(client, baseline.scenario_id)
    run_id = result["run_id"]
    print(f"""
{accent("first run complete")} | {result["documents_indexed"]} events | run {bold(run_id)}

1. open {bold(client.config.kibana_url)} and sign in as {bold(client.config.kibana_username)}.
   use the {bold("ELASTIC_PASSWORD")} value in {path}
2. open {bold("discover")}, select {bold("SIEM Lab Logs")} and set the time range to the {bold("last 30 minutes")}.
   paste this filter into the search bar and press enter

   {accent(render_suggested_filters(baseline, run_id)[0])}

3. find the two events from the same host. review the case in this terminal

   {bold(f"./lab case review {baseline.starter_path_order} --run-id {run_id}")}

the first run loads events immediately. rules check for alerts about once a minute.
stop and keep your data with ./lab stop""")


def _scenario(name: str, *, guided: bool = False) -> dict[str, Any]:
    client = _client()
    wait = client.config.alert_wait_seconds
    print(f"loading events and checking for alerts for up to {wait} seconds...", file=sys.stderr, flush=True)
    return run_scenario(name, client, wait, guided=guided)


def cmd_scenario_run(args: argparse.Namespace) -> None:
    print(json.dumps(_scenario(args.name), indent=2))


def cmd_scenario_stop(args: argparse.Namespace) -> None:
    stop_scenario(args.name)
    print(f"finished stopping services for {args.name}")


def cmd_case_list(_: argparse.Namespace) -> None:
    for case in load_all_cases():
        print(f"{accent(str(case.starter_path_order))}  {bold(case.title)}  ({case.data['difficulty']})")
    print(
        "\n"
        + prose("start offline with `./lab practice` or use `./lab case start 1` after `./lab first-run`")
    )


def cmd_practice(args: argparse.Namespace) -> None:
    case = load_case(args.name) if args.name else load_all_cases()[0]
    practice(case, args.decision)


def _overview(case: Case) -> None:
    print(f"{accent(f'case {case.starter_path_order}')} | {bold(case.title)}\n")
    print(read_case_doc(case, "brief"))
    print(f"\n{bold('check the records')}   ./lab case context {case.starter_path_order}", flush=True)


def _evidence(result: dict[str, Any]) -> None:
    run_id = result["run_id"]
    print(f"\nrun {accent(run_id)} | {result['documents_indexed']} events")
    if "alerts" not in result:
        print("alerts were not checked. export this run to check now.")
    else:
        alerts = result["alerts"]
        print(f"alerts at the time of the run = {len(alerts)}")
        for name in rule_names(alerts):
            print(f"  {bold(name)}")
        if not alerts and result.get("expected_alerts"):
            print(
                "a rule may still be running. retry the export in a minute and check rule status in kibana."
            )


def cmd_case_start(args: argparse.Namespace) -> None:
    case = load_case(args.name)
    _overview(case)
    result = _scenario(case.scenario_id, guided=True)
    _evidence(result)
    print(f"\n{accent('review')}  ./lab case review {case.starter_path_order} --run-id {result['run_id']}")


def _items(title: str, items: list[str]) -> None:
    if items:
        print(f"\n{accent(title)}")
        for item in items:
            print(f"  - {item}")


def cmd_case_review(args: argparse.Namespace) -> None:
    case = load_case(args.name)
    result = read_run(args.run_id)
    if result["scenario_id"] != case.scenario_id:
        raise ValueError(f"run {args.run_id} belongs to a different case. check the run id")
    _overview(case)
    _evidence(result)
    _items(
        "in discover, use one filter at a time with SIEM Lab Logs",
        render_suggested_filters(case, args.run_id),
    )
    _items("evidence to check", case.data["evidence_to_check"])
    _items("questions for your case note", case.data["triage_questions"])
    number = case.starter_path_order
    print(f"\n{bold('check alerts now')}    ./lab export alerts {args.run_id}")
    print(f"{bold('get a hint')}          ./lab case hint {number}")
    print(f"{bold('compare your note')}   ./lab case answer {number}")


def cmd_case_context(args: argparse.Namespace) -> None:
    print(read_case_doc(load_case(args.name), "context"))


def cmd_case_hint(args: argparse.Namespace) -> None:
    case = load_case(args.name)
    _items(case.title, case.data["hints"])


def cmd_case_answer(args: argparse.Namespace) -> None:
    case = load_case(args.name)
    print(read_case_doc(case, "answer"))
    print(f"\n{prose(case.data['escalation_guidance'])}")
    _items("key fields", case.data["iocs"])
    _items("learning goals", case.data["learning_objectives"])
    _items("mitre att&ck", [f"{t['id']}  {t['name']}" for t in case.data["mitre_attack"]])


def _write_events(path: Path, events: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(item) + "\n" for item in events), encoding="utf-8")
    print(path)


def cmd_export_alerts(args: argparse.Namespace) -> None:
    record = read_run(args.run_id)
    alerts = _client().get_alerts(record["source_document_ids"])
    _write_events(EXPORTS_DIR / f"alerts-{args.run_id}.ndjson", alerts)
    print(f"run {args.run_id} | alerts exported = {len(alerts)}", file=sys.stderr)
    if not alerts:
        print("empty export. for a recent run, wait a minute and try again.", file=sys.stderr)


def cmd_export_splunk_pack(args: argparse.Namespace) -> None:
    output = Path(args.output) if args.output else EXPORTS_DIR / f"{args.pack}-splunk-hec.ndjson"
    _write_events(output, render_splunk_events(args.pack))


def cmd_reset(args: argparse.Namespace) -> None:
    if not args.yes:
        print(prose("**reset deletes indexed lab events and alerts.** local exports and passwords stay."))
        if not sys.stdin.isatty() or input("type reset to confirm > ").strip() != "reset":
            raise ValueError("nothing changed. use ./lab reset --yes to confirm or ./lab stop to pause")
    client = _client()
    stop_web()
    client.delete_lab_data()
    print("lab events and alerts removed. local exports, passwords and rules were kept.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="siem-lab",
        description="try ./lab practice for your first case. only python is needed.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    offline = commands.add_parser("practice", help="investigate recorded events without docker")
    offline.add_argument("name", nargs="?", help="case number or id, defaults to the first case")
    offline.add_argument(
        "--decision", choices=["close", "escalate"], help="compare a decision with the case notes"
    )
    offline.set_defaults(func=cmd_practice)

    cases = commands.add_parser("case", help="list cases, investigate in kibana or check an answer")
    case_commands = cases.add_subparsers(dest="case_command", required=True)
    case_commands.add_parser("list", help="show the learning path").set_defaults(func=cmd_case_list)
    for name, handler, help_text in [
        ("start", cmd_case_start, "load recorded evidence into elastic and check for alerts"),
        ("review", cmd_case_review, "get search filters and questions for a run"),
        ("context", cmd_case_context, "look up a change ticket, asset record or shift note offline"),
        ("hint", cmd_case_hint, "show clues offline"),
        ("answer", cmd_case_answer, "read the analyst's notes offline"),
    ]:
        command = case_commands.add_parser(name, help=help_text)
        command.add_argument("name", help="case number from ./lab case list or the original case id")
        if name == "review":
            command.add_argument("--run-id", required=True)
        command.set_defaults(func=handler)

    commands.add_parser("first-run", help="start elastic and load the first case").set_defaults(
        func=cmd_first_run
    )
    commands.add_parser("bootstrap", help="check docker and create local settings").set_defaults(
        func=cmd_bootstrap
    )
    up = commands.add_parser("up", help="start or resume elastic")
    up.add_argument("target", choices=["core"])
    up.set_defaults(func=cmd_up)
    commands.add_parser("stop", help="stop the lab and keep your data").set_defaults(func=cmd_stop)

    replay = commands.add_parser("replay", help="load a sample pack into elastic")
    replay.add_argument("pack", choices=available_packs())
    replay.add_argument("--run-id")
    replay.add_argument("--scenario-id")
    replay.add_argument("--expected-outcome")
    replay.set_defaults(func=cmd_replay)

    scenario = commands.add_parser("scenario", help="run a scenario or stop web services")
    scenario_sub = scenario.add_subparsers(dest="scenario_command", required=True)
    for name, handler in [("run", cmd_scenario_run), ("stop", cmd_scenario_stop)]:
        command = scenario_sub.add_parser(name)
        command.add_argument("name", choices=available_scenarios())
        command.set_defaults(func=handler)

    export = commands.add_parser("export", help="save alerts for one run or render a pack offline")
    formats = export.add_subparsers(dest="export_command", required=True)
    alerts = formats.add_parser("alerts", help="save current alerts for one run")
    alerts.add_argument("run_id")
    alerts.set_defaults(func=cmd_export_alerts)
    splunk = formats.add_parser("splunk-pack", help="write splunk hec events without sending them")
    splunk.add_argument("pack", choices=available_packs())
    splunk.add_argument("--output")
    splunk.set_defaults(func=cmd_export_splunk_pack)

    reset = commands.add_parser("reset", help="delete indexed lab events and alerts")
    reset.add_argument("--yes", action="store_true", help="confirm deletion without a prompt")
    reset.set_defaults(func=cmd_reset)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    arguments = sys.argv[1:] if argv is None else argv
    if not arguments:
        parser.print_help()
        return 0
    args = parser.parse_args(arguments)
    try:
        args.func(args)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nstopped. use ./lab stop if you want to pause the elastic lab.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
