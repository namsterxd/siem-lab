from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def main() -> int:
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for ignored in [".env", "exports/", "state/"]:
        if ignored not in gitignore.splitlines():
            return fail(f"missing ignore rule for {ignored}")

    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        in_git_repo = result.returncode == 0
    except OSError:
        in_git_repo = False

    if in_git_repo:
        launcher = subprocess.run(
            ["git", "ls-files", "--stage", "lab"], cwd=ROOT, capture_output=True, text=True, check=True
        )
        if not launcher.stdout.startswith("100755 "):
            return fail("mark the launcher executable with git update-index --chmod=+x lab")
        for candidate in [".env", "exports", "state"]:
            tracked = subprocess.run(
                ["git", "ls-files", "--error-unmatch", candidate],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            if tracked.returncode == 0:
                return fail(f"tracked release artifact present: {candidate}")

    required = [
        ROOT / "README.md",
        ROOT / "pyproject.toml",
        ROOT / "docs/learning-path.md",
        ROOT / "docs/examples/web-exploit-probe-alerts.ndjson",
    ]
    for path in required:
        if not path.exists():
            return fail(f"missing expected public artifact: {path}")

    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    for line in env_example.splitlines():
        key, _, value = line.partition("=")
        if (
            key.endswith(("_PASSWORD", "_KEY"))
            and value != "BOOTSTRAP_GENERATES_RANDOM_" + key.split("_")[-1]
        ):
            return fail(f"{key} in .env.example must use a generated placeholder")
    if b"\r" in (ROOT / "lab").read_bytes():
        return fail("lab requires unix line endings")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
