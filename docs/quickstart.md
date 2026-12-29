# from six events to your first alert

**your goal** is to find six events, investigate one alert and save it to a file. docker runs **elasticsearch** to store events and **kibana** to search them.

if you just want to practice decisions, [start offline](../README.md#try-your-first-case). both paths use the same synthetic evidence. the timestamps move with each replay.

## 1. check the tools

open the repository folder in a linux, macos or wsl2 terminal. on windows with docker desktop, enable integration with your wsl2 distribution and run the checks inside it.

```bash
python3 --version
docker compose version
docker info
```

look for **python 3.10 or newer**, a compose version and a working local docker server. allow about **6–8 gb of memory** for docker and space for the images. the first download needs internet access and can take several minutes.

<details>
<summary><strong>change a port if another app is using it</strong></summary>

the default local ports are `9200` for elasticsearch, `5601` for kibana and `8080` for the optional web gateway. run `./lab bootstrap` first and edit the numbers after `127.0.0.1:` in `.env`. keep all three ports distinct. setup checks docker and compose without installing software.

</details>

## 2. load six events

```bash
./lab first-run
```

the lab generates local passwords and keys on the first run, creates `exports/` and `state/`, starts the services, installs the lab rules and loads the first case. look for **first run complete** and a **run id**. each run gets a different id so you can study one batch at a time.

1. open the printed address, normally [local kibana](http://127.0.0.1:5601).
2. sign in as **`elastic`**. open `.env` in a text editor and copy **only the value** after `ELASTIC_PASSWORD=`. keep the file private.
3. find **discover** with kibana's search bar. choose **SIEM Lab Logs** as the data view. a data view selects the logs to search.
4. set the time range to **last 30 minutes**. paste the entire filter printed by the terminal into the query bar and press enter.

<details>
<summary>what does the sign-in screen look like?</summary>

![local kibana username and password form](assets/kibana-first-run.png)

</details>

the filter looks like `labels.lab_run_id: "sample001"`. **use your own run id** in kibana.

**check for six events** in the documents tab. expand a row to see its fields. find the two events with the same `host.name`. what did that computer do first?

![six events from one run in kibana discover, grouped by dataset and listed by host, action and message](assets/kibana-discover.png)

**to match the screenshot**, use the **+** next to `host.name`, `event.action` and `message` in the fields sidebar to add them as columns. hide the sidebar and drag the column dividers to give the message more space. above the chart, open **no breakdown** and choose `event.dataset`. these display changes are optional.

**back in the terminal**, run the complete `./lab case review 1` command printed by setup, including its `--run-id` value. it shows more filters and questions. rules check for alerts about once a minute. a quiet first case is expected.

## 3. investigate one alert

```bash
./lab case start 2
```

the rules run in the background. the default wait is **up to 75 seconds**. copy the new review command into the terminal, then use its first filter in discover. **replace the old filter completely.**

**look for four events** and a rule named `SIEM Lab - Root Login Success` in the terminal. sort by time, oldest first, to read the session from login to disconnect. expand a row to read the full `message`.

open the supporting records in your terminal.

```bash
./lab case context 2
```

**compare the account, source address and destination computer** with the ticket. match the source port on the login and disconnect with the bastion record. does the command fall inside the approved scope?

![the independent change and bastion records for the database case](assets/practice-context.png)

write a sentence giving the evidence and your decision. then compare it with the analyst's note.

```bash
./lab case answer 2
```

## 4. save this run's alerts

copy the complete `./lab export alerts` command from the review. the lab prints a count and writes a file in **`exports/`** with the run id in its name. each line is one json alert. open it in a text editor and look for `kibana.alert.rule.name` and `labels.lab_run_id`.

the **review** shows the count saved when the case ran. **exporting** queries elastic again and replaces the export for that id. an empty file means zero matching alerts at the time of export. see [how to read an export](examples/README.md).

## 5. pause or resume

```bash
./lab stop
```

**stop keeps your data.** later, run `./lab up core` and continue with `./lab case start 3`. running `first-run` again adds another copy of case 1 with a new id.

> **reset deletes indexed lab events and alerts.** to clear exercises, start the core and run `./lab reset`. read the prompt before confirming. it removes lab events with a run id and alerts tagged `siem-lab`. it keeps the rules, passwords, local records and exported files. elastic can no longer return the deleted alerts.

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
