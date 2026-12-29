# read an alert export

open the [short sample](web-exploit-probe-alerts.ndjson). this is a synthetic excerpt with one alert. a real export can have many more fields. **each line is one json object.** that format is called ndjson.

| field | sample value | what it tells you |
| --- | --- | --- |
| `kibana.alert.rule.name` | `SIEM Lab - Web Exploit Probe` | which rule matched |
| `labels.lab_run_id` | `sampleweb001` | which run produced the event |
| `kibana.alert.ancestors.id` | `sample-doc-001` | which event to look for in the run record |
| `source.ip` | `192.0.2.42` | which client made the request |
| `http.response.status_code` | `404` | how the gateway responded |

**read the message** alongside the fields. the timestamp in the log is the request time. the sample alert was created later.

```text
192.0.2.42 - - [20/Mar/2026:01:13:04 +0000] "GET /ftp/package.json.bak HTTP/1.1" 404 153 "-" "python-requests/2.32.3"
```

the client requested a file. the server reported that the file was missing. **the alert identifies the attempt.** you would need more evidence to conclude that anyone obtained data.

**try it** — compare the sample alert with the three events in `./lab practice 4`. which request is represented? what information would you miss by reading just this line?

the [terminal example](terminal-session.txt) shows how to move between a case, its evidence and the export. its example id only illustrates the format. your own commands use the id printed on your machine.
