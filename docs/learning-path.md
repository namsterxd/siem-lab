# practice making an analyst's decision

a **security operations center (soc)** reviews alerts and decides which ones need more investigation. that first review is called **triage**. in this lab you play the analyst on shift. your job is to explain your decision with evidence.

## read one event

```text
+00:07  2026-12-29 19:51:38Z  siem-lab-web-gateway  lab.web
  10.10.0.33 - - [29/Dec/2026:19:51:38 +0000] "GET /health HTTP/1.1" 200 2 "-" "Prometheus/2.53.0"
```

the first line is the lab's heading. this event came **seven seconds** after the first one. the date and time are in utc. the next line is an nginx access log.

read it from left to right. **`10.10.0.33`** sent the request. **`GET /health`** names the action and path. **`200`** means the server reported success. the `2` is the response body size in bytes. the last quoted value is the name the client supplied.

type **`fields`** to see those details separately. **`logs`** returns to the messages. both views use the same events and timestamps.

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

![the five available cases and their difficulty levels](assets/practice-list.png)

**start with `./lab practice`.** open `context` to see the independent records. type `hint` for one clue at a time. choose `close` if you can explain the activity or `escalate` if it needs a second look. these are practice decisions. nothing is sent to anyone.

| case | command | question to answer before deciding |
| --- | --- | --- |
| 1 | `./lab practice 1` | which two events could be linked by a scheduled task? |
| 2 | `./lab practice 2` | does the login match the ticket and the bastion record? |
| 3 | `./lab practice 3` | what evidence supports the trust label? |
| 4 | `./lab practice 4` | what changed since case 3? is there evidence of successful access? |
| 5 | `./lab practice 5` | which program launched the second process and under which account? |

**compare the evidence** in the timeline with the records under `context`. in case 2, compare the account, address and host. then check the port number and command.

![four records show one database login, the session opening, a privileged command and a disconnect](assets/practice-login.png)

<details>
<summary><strong>see the case 2 hint, verdict and analyst's note</strong></summary>

![the review explains which event matched the rule and why the ticket matters](assets/practice-review.png)

</details>

**prefer plain text?** set `NO_COLOR=1` in your environment. redirected output is always plain. the [text walkthrough](examples/terminal-session.txt) includes the commands and a sample session.

**working without a prompt?** use `./lab case context 2` for the ticket and `./lab case hint 2` for clues. add `--decision close` or `--decision escalate` to a practice command to compare your choice. `./lab case answer 2` also works offline.

## follow a web request

![a backup request and an administration request separated by a health check in case 4](assets/practice-web.png)

**look for the address that received the 200 response.** does the path on that line match the backup request? compare it with case 3. the same client name can appear on requests from different systems.

## write a case note

before you reveal the answer, fill in these three lines. a useful note tells the next analyst **what you observed**, **what you checked** and **what to do next**.

```text
i saw ___ and ___ on ___.
i checked ___, which showed ___.
i would close / escalate because ___. i still need to verify ___.
```

**worked example** — a monitoring record shows a health check every minute. the service owner confirms the schedule and source address.

> i saw a request to /health on store and a 200 response. the address and time match the monitoring schedule. i would close this as a routine check. i would review it again if the source changed or requests started failing.

## compare with kibana

follow the [elastic quickstart](quickstart.md) once. then replace the practice command with `./lab case start 2` for case 2, and so on. copy the review command it prints. use one filter at a time in discover.

- **practice** shows synthetic log messages and selected fields. it never runs detection rules.
- **discover** shows the indexed events. a filter narrows what you see.
- **review** shows any alerts recorded during that run's wait. **export** checks for current alerts again.

a **false positive** is a warning that turns out to be harmless in context. a **true positive** means the activity the rule was looking for occurred. neither label alone tells you the impact. a quiet run can also have useful evidence.

[read a sample export](examples/README.md) · [add a case](extending.md)
