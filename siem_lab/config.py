from __future__ import annotations

import os
import secrets
import string
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
ENV_EXAMPLE_PATH = ROOT / ".env.example"
EXPORTS_DIR = ROOT / "exports"
STATE_DIR = ROOT / "state"
PACKS_DIR = ROOT / "packs"
RULES_PATH = ROOT / "rules" / "custom-rules.json"
SCENARIOS_DIR = ROOT / "scenarios"
CASES_DIR = ROOT / "cases"
LAB_INDEX_PATTERN = "logs-lab.*"
SECRET_LENGTHS = {
    "ELASTIC_PASSWORD": 20,
    "KIBANA_SYSTEM_PASSWORD": 20,
    "KIBANA_ENCRYPTION_KEY": 32,
    "REPORTING_ENCRYPTION_KEY": 32,
    "SECURITY_SESSION_KEY": 32,
}


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def load_env() -> dict[str, str]:
    defaults = parse_env_file(ENV_EXAMPLE_PATH)
    current = parse_env_file(ENV_PATH)
    # pass the same settings to compose and python, even if a shell variable
    # like ES_PORT was set for another project.
    return {key: current.get(key, value) for key, value in defaults.items()}


def ensure_directories() -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    STATE_DIR.mkdir(parents=True, exist_ok=True)


def _random_alnum(length: int) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def ensure_env_file() -> Path:
    if ENV_PATH.exists():
        return ENV_PATH
    lines: list[str] = []
    for raw_line in ENV_EXAMPLE_PATH.read_text(encoding="utf-8").splitlines():
        if "=" not in raw_line or raw_line.lstrip().startswith("#"):
            lines.append(raw_line)
            continue
        key, _, _ = raw_line.partition("=")
        if key in SECRET_LENGTHS:
            lines.append(f"{key}={_random_alnum(SECRET_LENGTHS[key])}")
        else:
            lines.append(raw_line)
    # create exclusively, readable only by the owner on posix.
    fd = os.open(ENV_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")
    return ENV_PATH


@dataclass(frozen=True)
class RuntimeConfig:
    elasticsearch_url: str
    kibana_url: str
    gateway_url: str
    elastic_username: str
    elastic_password: str
    kibana_username: str
    kibana_password: str
    alert_wait_seconds: int
    index_pattern: str


def _local_url(env: dict[str, str], key: str) -> str:
    host, _, port = env[key].partition(":")
    if host != "127.0.0.1" or not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise ValueError(f"set {key} in .env to 127.0.0.1 followed by a colon and a port from 1 to 65535")
    return f"http://{host}:{int(port)}"


def runtime_config(env: dict[str, str]) -> RuntimeConfig:
    for key in SECRET_LENGTHS:
        value = env.get(key, "")
        if not value or value.startswith("BOOTSTRAP_"):
            raise ValueError(f"{key} is missing or a placeholder in .env. see docs/quickstart.md")
        if key.endswith("_KEY") and len(value) < 32:
            raise ValueError(f"{key} in .env must be at least 32 characters")
    wait = env["LAB_ALERT_WAIT_SECONDS"]
    if not wait.isdecimal() or int(wait) < 1:
        raise ValueError("LAB_ALERT_WAIT_SECONDS in .env must be a positive whole number")
    urls = [_local_url(env, name) for name in ("ES_PORT", "KIBANA_PORT", "JUICE_SHOP_PORT")]
    if len(set(urls)) != len(urls):
        raise ValueError("each service in .env needs its own port")
    if env["LAB_INDEX_PATTERN"] not in {LAB_INDEX_PATTERN, "logs-lab-*"}:
        raise ValueError(f"set LAB_INDEX_PATTERN in .env to {LAB_INDEX_PATTERN} to match the lab rules")
    return RuntimeConfig(
        elasticsearch_url=urls[0],
        kibana_url=urls[1],
        gateway_url=urls[2],
        elastic_username="elastic",
        elastic_password=env["ELASTIC_PASSWORD"],
        kibana_username="elastic",
        kibana_password=env["ELASTIC_PASSWORD"],
        alert_wait_seconds=int(wait),
        index_pattern=LAB_INDEX_PATTERN,
    )
