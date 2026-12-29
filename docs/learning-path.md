# practice making an analyst's decision

a security operations center (soc) reviews alerts and decides which ones need more investigation. that first review is called **triage**. in this lab you play the analyst on shift. your job is to explain your decision with evidence.

## read one event

```text
+00:00  lab.web
        host.name = store
        url.path = /health
        http.response.status_code = 200
```

the first line gives the elapsed time and the kind of log. the server named `store` returned a successful response to a health check. this row tells you what the server returned. to learn who sent the request, look for a source address in another field.

| field | question it helps answer |
| --- | --- |
| `@timestamp` | when did the event happen? |
| `host.name` | which computer recorded the activity? |
| `user.name` | which account was involved? |
| `source.ip` | where did the activity come from? |
| `event.action` and `event.outcome` | what action occurred and did it succeed? |
| `url.path` and `http.response.status_code` | what was requested and how did the server respond? |
| `process.parent.name` | which program started this one? |
| `labels.lab_run_id` | which run do these events belong to? |

## work through the cases

run `./lab practice` for the first case. at the prompt, type `hint` for one clue at a time. type `close` or `escalate` to compare your reasoning. a decision changes nothing on your computer and sends nothing to anyone.

| case | command | question to answer before deciding |
| --- | --- | --- |
| 1 | `./lab practice 1` | which two events could be linked by a scheduled task? |
| 2 | `./lab practice 2` | which three details agree or disagree with ticket 42? |
| 3 | `./lab practice 3` | what evidence supports the trust label? |
| 4 | `./lab practice 4` | what changed since case 3? is there evidence of successful access? |
| 5 | `./lab practice 5` | which program launched the second process and under which account? |

the brief and timeline are enough to start. `./lab case hint 2` and `./lab case answer 2` also work offline. for a terminal without an interactive prompt, add `--decision close` or `--decision escalate` to a practice command to see feedback.

## write a case note

before you reveal the answer, fill in these three lines. a useful note tells the next analyst what you observed, what you checked and what to do next.

```text
i saw ___ and ___ on ___.
i checked ___, which showed ___.
i would close / escalate because ___. i still need to verify ___.
```

**worked example** — a monitoring record shows a health check every minute. the service owner confirms the schedule and source address.

> i saw a request to /health on store and a 200 response. the address and time match the monitoring schedule. i would close this as a routine check. i would review it again if the source changed or requests started failing.

## compare with kibana

follow the [elastic quickstart](quickstart.md) once. then replace the practice command with `./lab case start 2` for case 2, and so on. copy the review command it prints. use one filter at a time in discover.

- practice shows selected fields from recorded events. it never runs detection rules.
- discover shows the indexed events. a filter narrows what you see.
- the review shows any alerts recorded during that run's wait. the export checks for current alerts again.

a **false positive** is a warning that turns out to be harmless in context. a **true positive** means the activity the rule was looking for occurred. neither label alone tells you the impact. a quiet run can also have useful evidence.

[read a sample export](examples/README.md) · [add a case](extending.md)
