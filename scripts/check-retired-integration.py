#!/usr/bin/env python3
"""Keep the removed Oura integration out of tracked content and paths.

Only this check's content is exempt: its patterns and synthetic negative tests
must name the removed integration. Paths are never exempt. Ordinary words such
as behavioural, encouragement and discouraged are not integration identifiers.
This reads the current tracked tree, never Git history or untracked local data.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SELF = "scripts/check-retired-integration.py"
# Underscores/hyphens delimit identifiers; CamelCase brand prefixes count too.
TOKEN = re.compile(
    rb"(?i:(?<![a-z])oura(?![a-z]))|Oura(?=[A-Z])|(?<![A-Za-z])oura(?=[A-Z])"
    rb"|(?<![A-Za-z])OURA(?=[A-Z])"
)


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args])


def check(root: Path) -> list[str]:
    findings: list[str] = []
    for raw in git(root, "ls-files", "-z").split(b"\0"):
        if not raw:
            continue
        relative = raw.decode("utf-8")
        if TOKEN.search(raw):
            findings.append(f"removed integration in tracked path: {relative}")
        if relative == SELF:
            continue
        try:
            content = (root / relative).read_bytes()
        except OSError as error:
            findings.append(f"cannot read tracked path {relative}: {error}")
            continue
        for number, line in enumerate(content.splitlines(), 1):
            match = TOKEN.search(line)
            if match:
                findings.append(
                    f"{relative}:{number}: removed integration token {match[0].decode('ascii')!r}"
                )
    return findings


def self_test() -> None:
    for value in (
        b"Oura",
        b"OURA",
        b"oura_ring_5.md",
        b"ble.emay_oura_cuff",
        b"oura-ble",
        b"importer-oura.timer",
        b"x-oura-signature",
        b"OuraManager",
        b"syncOuraData",
        b"ouraClient",
        b"OURA_CLIENT",
        b"OURACLIENT",
    ):
        if not TOKEN.search(value):
            raise AssertionError(f"missed meaningful token: {value!r}")
    for value in (b"behavioural", b"encouragement", b"discouraged", b"COURAGE", b"journal"):
        if TOKEN.search(value):
            raise AssertionError(f"unrelated word rejected: {value!r}")
    with tempfile.TemporaryDirectory(prefix="retired-integration-") as directory:
        root = Path(directory)
        git(root, "init", "-q")
        (root / "docs").mkdir()
        (root / "scripts").mkdir()
        (root / SELF).write_text("Oura negative fixtures live here.\n")
        (root / "docs/allowed.md").write_text("behavioural encouragement discouraged\n")
        (root / "untracked.md").write_text("Oura is untracked and must not be read.\n")
        git(root, "add", "--", SELF, "docs/allowed.md")
        if check(root):
            raise AssertionError("safe tracked tree or checker exemption rejected")
        # A same-named file elsewhere is not exempt, even if its content is binary.
        (root / "docs/check-retired-integration.py").write_bytes(b"\0Oura\n")
        (root / "docs/oura_ring_5.md").write_text("Plan\n")
        git(root, "add", "--", "docs/check-retired-integration.py", "docs/oura_ring_5.md")
        findings = check(root)
        if len(findings) != 2 or not any("tracked path" in item for item in findings):
            raise AssertionError(f"content/path regression not rejected: {findings}")
        (root / "docs/allowed.md").unlink()
        if not any("cannot read tracked path docs/allowed.md" in item for item in check(root)):
            raise AssertionError("unreadable tracked content silently passed")
    print("retired-integration self-test passed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
    findings = check(root)
    if findings:
        print("retired-integration check failed:", file=sys.stderr)
        for finding in findings:
            print(f"  {finding}", file=sys.stderr)
        return 1
    print("retired-integration: tracked paths and content clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
