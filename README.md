# siem lab

a database administrator signs in as `root`. a rule flags it, **would you close the alert or ask someone to investigate?**

work through **five short investigations** with synthetic logs. follow an ssh session, compare web requests and trace a windows process to its parent. check the supporting records before you decide.

**start offline with python 3.10 or newer.** no account, packages or docker required.

[try your first case](#try-your-first-case) · [see a case in action](#see-a-case-in-action) · [open the learning path](docs/learning-path.md) · [set up elastic](docs/quickstart.md)

![case 2 in the terminal shows an ssh login, a session opening, a sudo command and a disconnect on prod-db-01](docs/assets/practice-login.png)

## try your first case

### 1. get the files

open a terminal and run these commands once. you can also use **code → download zip** on github and open a terminal in the extracted folder.

```bash
git clone https://github.com/namsterxd/siem-lab.git
cd siem-lab
```

### 2. start practice

| your terminal | command |
| --- | --- |
| **linux, macos or wsl2** | `./lab practice` |
| **windows powershell** | `py -m siem_lab practice` |

on windows, use `python` if you don't have `py`. for the other offline commands, replace `./lab` with `py -m siem_lab`.

### 3. investigate and decide

**find the computer that appears twice** in the six events. type `fields` to break the log lines into names and values. type `context` to open the operations calendar. which two facts support your decision?

at the prompt, type one word and press **enter**.

| type | what happens |
| --- | --- |
| **`logs`** | return to the timestamped messages |
| **`fields`** | see the account, address or other details in each event |
| **`context`** | open the ticket, inventory or shift record for this case |
| `hint` | get one clue and keep investigating |
| `close` | decide the evidence explains the activity and see the analyst's note |
| `escalate` | decide the activity needs more investigation and see the analyst's note |
| `quit` | leave without revealing the answer |

practice reads local files. **nothing is sent to anyone**, and commands recorded in the logs never run.

## see a case in action

run **`./lab practice 2`** for the database login shown above. the first line records a successful ssh login. the same process id appears again when the session ends. **does that mean the work was authorized?**

type `context` to open **ticket 42**. compare the source address, port and command with the logs. a bastion is a computer administrators use to reach other machines.

![the change ticket names the permitted account, database check and source. the bastion record includes its outbound port](docs/assets/practice-context.png)

<details>
<summary><strong>show the hint and answer for case 2</strong> · contains the verdict</summary>

after your decision, the lab explains **which evidence mattered**, shows an example case note and prints the next command.

![the analyst checks the session against the ticket and gives an example case note](docs/assets/practice-review.png)

</details>

<details>
<summary><strong>try case 4</strong> · which client received the successful response?</summary>

run `./lab practice 4`. each line starts with the client address. look for the request that received a `200`, then compare its address with the one that requested the backup.

![three nginx access records in the terminal, with a successful health check between two rejected requests](docs/assets/practice-web.png)

</details>

[read the text version](docs/examples/terminal-session.txt) · [choose another case](docs/learning-path.md#work-through-the-cases) · [learn to write a case note](docs/learning-path.md#write-a-case-note)

## try the same evidence in elastic

a **siem** (security information and event management) collects records from different systems so you can search them together. an **event** records what happened. a **rule** looks for a pattern. an **alert** asks you to review a match.

this optional path uses **docker compose** on linux, macos or wsl2 with **6–8 gb of memory** available to docker.

```bash
./lab first-run
```

1. open the printed address and sign in as `elastic`. use the value of `ELASTIC_PASSWORD` from your local `.env`.
2. open **discover**, select **SIEM Lab Logs** and choose **last 30 minutes**.
3. paste the printed filter into the search bar. **look for six events** from your run.

![kibana discover shows six events filtered by run id, with columns for the host, action and message](docs/assets/kibana-discover.png)

follow the [elastic quickstart](docs/quickstart.md) to match this view, investigate your first alert and export the results.

| goal | command |
| --- | --- |
| **investigate the database login** | `./lab case start 2` |
| **pause and keep your data** | `./lab stop` |
| **resume** | `./lab up core` |
| **delete indexed lab events and alerts** | `./lab reset` asks for confirmation and keeps local exports |

> **keep the lab local.** the five guided cases replay synthetic events. only the optional live web scenarios start the deliberately vulnerable practice app. keep `.env`, `exports/` and `state/` private.

## explore further

- [learn the fields and practice all five cases](docs/learning-path.md)
- [read a sample alert](docs/examples/README.md)
- [look up a command or add a case](docs/extending.md)
- [run the tests or contribute](CONTRIBUTING.md)
- [report a security concern privately](SECURITY.md) · [code of conduct](CODE_OF_CONDUCT.md)
