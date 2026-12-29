# from six events to your first alert

this guide uses docker to run elasticsearch, which stores events, and kibana, which lets you search them. the first case shows how to find events. the second gives you an alert to investigate.

if you just want to practice decisions, [start offline](../README.md#try-your-first-case). both paths use the same recorded evidence.

## 1. check the tools

open the repository folder in a linux, macos or wsl2 terminal. on windows with docker desktop, enable integration with your wsl2 distribution and run the checks inside it.

```bash
python3 --version
docker compose version
docker info
```

look for python 3.10 or newer, a compose version and a working docker server. use a local docker engine. allow about 6–8 gb of memory for docker and space for the images. the first download needs internet access and can take several minutes.

the default local ports are 9200 for elasticsearch, 5601 for kibana and 8080 for the optional web gateway. if you need different ports, run `./lab bootstrap` first and edit the numbers after `127.0.0.1:` in `.env`. keep all three ports distinct. setup checks docker and compose without installing software.

## 2. load six events

```bash
./lab first-run
```

the lab generates local passwords and keys on the first run, creates `exports/` and `state/`, starts the services, installs the lab rules and loads the first case. look for **first run complete** and a **run id**. each run gets a different id so you can study one batch at a time.

1. open the printed address, normally [local kibana](http://127.0.0.1:5601).
2. sign in as `elastic`. open `.env` in a text editor and copy only the value after `ELASTIC_PASSWORD=`. keep the file private.
3. find **discover** with kibana's search bar. choose **SIEM Lab Logs** as the data view. a data view selects the logs to search.
4. set the time range to **last 30 minutes**. paste the entire filter printed by the terminal into the query bar and press enter.

<details>
<summary>what does the sign-in screen look like?</summary>

![local kibana username and password form](assets/kibana-first-run.png)

</details>

the filter looks like `labels.lab_run_id: "sample001"`. your id will differ. paste the filter into kibana.

**checkpoint** — you should see six events. expand a row to see its fields. find the two events with the same `host.name`. what did that computer do first?

return to the terminal and copy the complete `./lab case review 1` command printed by setup, including its `--run-id` value. it shows more filters and questions. setup loads the events immediately. rules check for alerts about once a minute. a quiet first case is expected.

## 3. investigate one alert

```bash
./lab case start 2
```

read the maintenance ticket while the rules run. the default wait is up to 75 seconds. copy the new review command into the terminal, then use its first filter in discover. replace the old filter completely.

**checkpoint** — look for two events one minute apart and a rule named `SIEM Lab - Root Login Success` in the terminal. compare the user, source address and destination computer against the ticket. would you close or escalate?

write a sentence giving the evidence and your decision. then compare it with the analyst's note.

```bash
./lab case answer 2
```

## 4. save this run's alerts

copy the complete `./lab export alerts` command from the review. the lab prints a count and writes a file in `exports/` with the run id in its name. each line is one json alert. open it in a text editor and look for `kibana.alert.rule.name` and `labels.lab_run_id`.

the review shows the alert count saved when the case ran. exporting queries elastic again and replaces the export for that id. an empty file means zero matching alerts at the time of export. see [how to read an export](examples/README.md).

## 5. pause or resume

```bash
./lab stop
```

this stops all lab services and keeps the data. later, run `./lab up core` and continue with `./lab case start 3`. running `first-run` again adds another copy of case 1 with a new id.

to clear indexed exercises, start the core and run `./lab reset`. read the prompt before confirming. it removes lab events with a run id and alerts tagged `siem-lab`. it leaves the rules, passwords, local records and exported files in place. you can review a saved record after reset, but elastic can no longer return those deleted alerts.

## if you get stuck

| symptom | try this |
| --- | --- |
| permission denied or a shell error | from the extracted folder run `python3 -m siem_lab practice`. for wsl2, clone inside the linux filesystem. |
| docker or compose unavailable | start docker desktop or the docker engine. check the three commands in step 1. see the [compose installation guide](https://docs.docker.com/compose/install/). |
| port already in use | run `./lab bootstrap`, change the port in `.env` and rerun setup. use the new printed address. |
| login fails | check that you used `ELASTIC_PASSWORD` and kept the original `.env` for this data volume. changing the file alone does not reset a stored password. |
| placeholder warning | for a new lab, move the copied example file aside and let bootstrap create a fresh `.env`. for an existing lab, restore its original file. |
| startup stalls | check available memory and run `docker compose --profile core ps -a`. the setup container should exit with code 0. |
| no events in discover | select **SIEM Lab Logs**, remove old filters, widen the time range and use the exact id for this case. |
| no alert in case 2 | wait a minute, retry the printed export and check the rule's last run in kibana. case 1 and case 3 normally stay quiet. |
| lost the run id | open the most recent matching replay or scenario json file in `exports/`. its `run_id` is the value to use. |

[continue the learning path](learning-path.md) · [command reference](extending.md)
