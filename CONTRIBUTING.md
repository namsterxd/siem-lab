# contributing

try a case before changing it. a first-time analyst should be able to explain the decision using only the brief and the visible evidence.

```bash
./lab practice
python3 -m unittest discover -s tests -q
python3 tests/check_public_repo.py
```

the tests use the python standard library. you can run them without docker. the repository check also verifies the launcher's git executable bit when a checkout is available.

## optional editable install

the command uses the packs, cases and settings in this checkout. keep the folder when using the installed command.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
siem-lab practice
```

## when adding or changing a lesson

- use [the example case guide](docs/extending.md). **keep case numbers unique** and preserve existing ids.
- open with a question. use `context.md` for supporting records and `answer.md` for the decision. keep service messages and parsed fields consistent. check both with `logs` and `fields`.
- **use synthetic evidence.** keep real logs, passwords, personal paths, `.env`, `state/` and `exports/` out of git.
- when changing the interface, check the terminal and plain output. refresh affected screenshots in `docs/assets/` after checking for secrets and personal details.
- add tests for changed behavior. check the tutorial commands against what the terminal actually prints.
- if changing rules, try a matching pack and a quiet pack in your own local elastic lab. check the run id in the exported alerts.

include the commands you tried and the results in your pull request. remove local secrets from logs and screenshots. use [private reporting](SECURITY.md) for security concerns.
