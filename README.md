# siem lab

a database administrator signs in as `root`. a rule flags it. would you close the alert or ask someone to investigate?

work through five short cases using synthetic logs. read a timeline, choose an action and compare your reasoning with an analyst's note. you can do all five offline with **python 3.10 or newer**. the optional docker lab lets you search the same events in kibana and see which rules fire.

## try your first case

open a terminal. get the files once with git, or use **code → download zip** on github and open the extracted folder.

```bash
git clone https://github.com/namsterxd/siem-lab.git
cd siem-lab
```

on linux, macos or windows with wsl2, run

```bash
./lab practice
```

on windows in powershell, run

```powershell
py -m siem_lab practice
```

if your windows installation uses `python`, use that in place of `py`. in the rest of this guide, replace `./lab` with `py -m siem_lab` for offline commands in powershell.

**your first task** is to find the computer that appears twice in six events. the times show minutes and seconds since the first event. pick two facts that explain what happened. type `close` if the activity is explained, `escalate` to request investigation, `hint` for a clue or `quit` to leave.

practice reads local files. it needs no account, package install or running services. it never executes a command shown in a log.

## choose a case

| run | investigation | skill |
| --- | --- | --- |
| `./lab practice 1` | the morning shift | connect two events on the same computer |
| `./lab practice 2` | a database login | check an alert against a maintenance ticket |
| `./lab practice 3` | two rejected web requests | compare a source with the approved scanner |
| `./lab practice 4` | another pair of requests | distinguish attempted access from its impact |
| `./lab practice 5` | a workstation | trace which program started another program |

see the [learning path](docs/learning-path.md) for a field guide, a case note template and a worked example. [preview a terminal session](docs/examples/terminal-session.txt) without installing anything.

## try the same evidence in elastic

a **siem** (security information and event management) collects records from different systems so you can search them together. an **event** records something that happened. a **rule** looks for a pattern. an **alert** asks you to review a match.

the [elastic quickstart](docs/quickstart.md) walks through one quiet run and one alert. use linux, macos or wsl2 with docker compose and 6–8 gb available to docker.

```bash
./lab first-run
```

open the address it prints. sign in as `elastic` using `ELASTIC_PASSWORD` from the generated `.env`. open **discover**, choose **SIEM Lab Logs** and paste the printed filter. you should find six events. next, try `./lab case start 2`.

**pause with `./lab stop`** and resume with `./lab up core`. `./lab reset` asks before deleting indexed lab events and alerts. it keeps your files in `exports/`.

keep the lab on your own computer. the five guided cases use recorded events. only the optional live web scenarios start the deliberately vulnerable practice app. keep `.env`, `exports/` and `state/` private.

## explore further

- [read a sample alert](docs/examples/README.md)
- [understand the commands and add a case](docs/extending.md)
- [run the tests or contribute](CONTRIBUTING.md)
- [report a security concern privately](SECURITY.md) · [code of conduct](CODE_OF_CONDUCT.md)
