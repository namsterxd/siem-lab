# command reference and adding a case

## choose a command

| goal | example | effect |
| --- | --- | --- |
| list the cases | `./lab case list` | read the numbered learning path |
| practice offline | `./lab practice 2` | read local events and compare a decision |
| check independent records | `./lab case context 2` | open the change ticket and bastion record |
| see clues or an answer | `./lab case hint 2` or `./lab case answer 2` | read local teaching material |
| check prerequisites | `./lab bootstrap` | check docker, generate missing settings and create working folders |
| set up and load case 1 | `./lab first-run` | start elastic and replay a baseline |
| start or resume | `./lab up core` | configure elastic and the custom rules without adding events |
| run a guided case | `./lab case start 2` | index recorded evidence and wait for alerts |
| review that run | `./lab case review 2 --run-id sample001` | read the local record and print search filters |
| export current alerts | `./lab export alerts sample001` | ask elastic for alerts linked to this run's event ids |
| load one pack | `./lab replay baseline-benign` | index events immediately and print a json record |
| run a replay scenario | `./lab scenario run windows-encoded-command` | load sample logs, wait for alerts and print json |
| format a pack offline | `./lab export splunk-pack baseline-benign` | write a local file in splunk http event collector format |
| stop services | `./lab stop` | stop all lab containers and keep the volume |
| clear exercises | `./lab reset` | ask before deleting indexed lab events and alerts |

**replace `sample001` with your run id.** the terminal prints the complete review and export commands for you. the original case names still work wherever a number is accepted. for example, `./lab case hint 2` and `./lab case hint false-positive-admin-login` read the same case.

replay accepts optional `--run-id`, `--scenario-id` and `--expected-outcome` values. use a new run id each time. ids start with a letter or digit and allow up to 64 letters, digits, hyphens and underscores. keep the json records in `exports/`. they link the event ids to each run.

## how the pieces fit

a **pack** holds events. a **scenario** groups packs and records which rules you expect to fire. a **case** adds a story, questions, clues and an answer. a **rule** runs inside elastic. changing the expected outcome in a pack or scenario does not change how the rule works.

the packed events and case notes are synthetic. treat log text as evidence. **never run commands copied out of an event.**

## add a replay case

1. **start with a pack.** create `packs/morning-check.ndjson` with one json object per line. give every event a `target_index` starting with `logs-lab.`, a timestamp, a message and an event dataset. the placeholder below means 90 seconds before replay.

   ```json
   {"target_index":"logs-lab.web-default","@timestamp":"__NOW_MINUS_90__","message":"10.10.0.33 - - [__NGINX_TIME__] \"GET /health HTTP/1.1\" 200 2 \"-\" \"Prometheus/2.53.0\"","event":{"dataset":"lab.web","action":"http-request"},"host":{"name":"store"},"source":{"ip":"10.10.0.33"},"url":{"path":"/health"},"http":{"response":{"status_code":200}}}
   ```

   **keep the source message separate from the explanation.** use a synthetic service log for `message`. match its values to the searchable fields. use an offset like the example or a timestamp with a timezone. for timestamps inside the message, use `__NGINX_TIME__` for combined access logs, `__SYSMON_TIME__` for windows utc time, `__EPOCH__` for unix seconds or `__ISO_TIME__` for iso 8601. the lab fills these from the same event clock in practice, replay and splunk export.

   for format examples, see the [nginx access log](https://nginx.org/en/docs/http/ngx_http_log_module.html#log_format), [sysmon process creation](https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon#event-id-1-process-creation) and [docker events](https://docs.docker.com/reference/cli/docker/system/events/). the windows case uses selected fields and redacts the encoded argument.

2. **add a scenario.** save this as `scenarios/morning-check.json`. use rule ids from [the rule file](../rules/custom-rules.json) in the two expectation lists.

   ```json
   {
     "id": "morning-check",
     "mode": "replay",
     "description": "a scheduled check on the store",
     "packs": ["morning-check"],
     "expected_outcome": "benign",
     "expected_alerts": [],
     "expected_non_alerts": ["siem-lab-web-login-failures"]
   }
   ```

3. **write the case.** copy [the first case folder](../cases/baseline-benign) to `cases/morning-check/`. set `id` and `scenario_id` to `morning-check`. use the next free `starter_path_order`. choose a neutral title, a `recommended_action` of `close` or `escalate` and a list of `practice_fields` present in the logs, such as `source.ip` and `url.path`. the timeline already shows the host and time. include `{run_id}` in each suggested filter. update the objectives, clues, questions and guidance.

4. **separate the evidence and answer.** put the initial question in `brief.md`. add independent evidence such as a maintenance ticket in `context.md`. put the decision, two facts and an example note in `answer.md`. use `**bold**` for a key question and single backticks around a field or value. the terminal renders both and strips the markup from plain output. run `./lab practice morning-check` and try `logs`, `fields` and `context`. if you have elastic running, try `./lab case start morning-check` and inspect the export.

5. **test a rule change.** keep the `siem-lab` tag, a unique `rule_id` and the `logs-lab.*` pattern. run `./lab up core` to apply changes. check both a matching event and a quiet example. each export supports up to 500 alerts. split larger exercises into smaller runs.

## optional live web services

the two web scenarios in [scenarios](../scenarios) use a local nginx gateway and a deliberately vulnerable training app when invoked through the scenario runner. the guided web case reads its `practice_packs` recording. the replay packs show combined access logs. the live gateway retains the original json log line as its message. the live gateway uses the loopback binding in `.env` and the app stays on a separate internal network. the runner stops web services after collecting logs. `./lab stop` stops them along with the core if a run is interrupted.

**use recorded data for new lessons.** keep the live services local and separate from real systems. never put credentials, private logs or personal paths in a fixture.

[contributing and test commands](../CONTRIBUTING.md)
