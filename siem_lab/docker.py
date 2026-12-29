from __future__ import annotations

import os
import shutil
import subprocess

from .config import ROOT, load_env, runtime_config


def ensure_docker() -> None:
    if not shutil.which("docker"):
        raise RuntimeError("install docker with compose or try ./lab practice without docker")
    for args, message in [
        (["compose", "version"], "install the docker compose plugin, then run docker compose version"),
        (["info"], "start docker and check that docker info works in this terminal"),
    ]:
        try:
            result = subprocess.run(["docker", *args], check=False, capture_output=True, timeout=30)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(message) from exc
        if result.returncode:
            raise RuntimeError(message)


def compose(*args: str, capture: bool = False) -> str:
    settings = load_env()
    if "up" in args:
        runtime_config(settings)  # invalid settings should never prevent a stop
    command = ["docker", "compose", "-f", "compose.yaml", *args]
    result = subprocess.run(
        command,
        check=False,
        cwd=ROOT,
        text=True,
        env={**os.environ, **settings},
        stdout=subprocess.PIPE if capture else None,
    )
    if result.returncode:
        raise RuntimeError(f"{' '.join(command)} failed. check docker info and the output above")
    return result.stdout or ""


def gateway_logs(since_iso: str) -> str:
    return compose(
        "--profile",
        "web-vuln",
        "logs",
        "--no-color",
        "--no-log-prefix",
        "--since",
        since_iso,
        "web-gateway",
        capture=True,
    )
