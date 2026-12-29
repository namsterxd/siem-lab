# read an alert export

open the [short sample](web-exploit-probe-alerts.ndjson). this is a synthetic excerpt with one alert. a real export can have many more fields and one json object per line. that format is called ndjson.

| field | sample value | what it tells you |
| --- | --- | --- |
| `kibana.alert.rule.name` | `SIEM Lab - Web Exploit Probe` | which rule matched |
| `labels.lab_run_id` | `sampleweb001` | which run produced the event |
| `kibana.alert.ancestors.id` | `sample-doc-001` | which event to look for in the run record |
| `message` | `GET /ftp/package.json.bak -> 404` | what the server recorded |

the client requested a file. the server reported that the file was missing. the alert identifies the attempt. you would need more evidence to conclude that anyone obtained data.

**try it** — compare the sample alert with the two events in `./lab practice 4`. which request is represented? what information would you miss by reading just this line?

the [terminal example](terminal-session.txt) shows how to move between a case, its evidence and the export. its example id only illustrates the format. your own commands use the id printed on your machine.
