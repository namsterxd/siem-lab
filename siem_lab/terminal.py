"""small, optional terminal styles. plain text still works in files and pipes."""

from __future__ import annotations

import os
import re
import shutil
import sys
import textwrap


def _style(text: str, code: str) -> str:
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ or os.environ.get("TERM") == "dumb":
        return text
    if sys.platform == "win32" and not any(
        key in os.environ for key in ("WT_SESSION", "TERM", "TERM_PROGRAM")
    ):
        return text
    return f"\033[{code}m{text}\033[0m"


def bold(text: str) -> str:
    return _style(text, "1")


def accent(text: str) -> str:
    return _style(text, "1;36")


def log_message(message: str) -> str:
    """preserve source spacing, line breaks and literal markdown in the evidence."""
    if not sys.stdout.isatty():
        return message
    wrapper = textwrap.TextWrapper(
        width=max(1, shutil.get_terminal_size().columns - 1),
        initial_indent="  ",
        subsequent_indent="    ",
        break_long_words=False,
        break_on_hyphens=False,
        replace_whitespace=False,
    )
    return "\n".join(wrapper.fill(line) for line in message.splitlines())


def evidence(field: str, value: str, label_width: int) -> str:
    if not sys.stdout.isatty():
        return f"        {field} = {value}"
    prefix = f"        {field:<{label_width}} = "
    space = shutil.get_terminal_size().columns - len(prefix) - 1
    if space < 20:
        return f"  {field} = {bold(value)}"
    lines = textwrap.wrap(value, width=space, break_long_words=False, break_on_hyphens=False)
    separator = "\n" + " " * len(prefix)
    return prefix + separator.join(bold(line) for line in lines)


def prose(text: str) -> str:
    """wrap paragraphs before adding escape codes. keep case markdown readable in both places."""
    if sys.stdout.isatty():
        width = max(1, min(shutil.get_terminal_size().columns - 1, 88))
        text = "\n".join(
            textwrap.fill(line, width=width, break_long_words=False, break_on_hyphens=False)
            for line in text.splitlines()
        )
    text = re.sub(r"\*\*(.+?)\*\*", lambda match: bold(match[1]), text, flags=re.DOTALL)
    return re.sub(r"`([^`]+)`", lambda match: accent(match[1]), text)
