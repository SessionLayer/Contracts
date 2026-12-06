#!/usr/bin/env python3
"""OpenAPI breaking-change gate.

Compares contracts/openapi/openapi.yaml with the same file at the most recent
release tag (`v*`) reachable from HEAD, using a pinned oasdiff. Every change
oasdiff reports at WARN or ERR level fails the gate unless BREAKING-CHANGES.md
accepts it in the section for that tag, and an acceptance that matches nothing
fails it too, so the file only ever lists breaks that are really in the diff.

When the baseline is a final release (no `-` in the tag), an accepted break also
requires a major bump of `info.version`.

This gate belongs to the Contracts repository: it reads this repository's tags.
It is deliberately not part of contracts/lint.sh, which consumers run against
their vendored copy and their own history.

Environment:
  OASDIFF_BIN   use this oasdiff binary instead of downloading the pinned one
                (its version must still equal OASDIFF_VERSION)
"""

import hashlib
import io
import json
import os
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

OASDIFF_VERSION = "1.41.0"
# sha256 of each release tarball, from the release's checksums.txt.
OASDIFF_SHA256 = {
    ("linux", "x86_64"): ("linux_amd64", "96365453163118e6503eb71742643d9ee67f91aedbaadd1a1ce9c6213e3b71c7"),
    ("linux", "aarch64"): ("linux_arm64", "8d4b8ddd467440885675db918e229ab8db330111c6428eb864e7eb766a7f4071"),
    ("darwin", "x86_64"): ("darwin_all", "0452671a98a290ab7c5e49b274fdc77b34c5cdb595b4305cfdb64ae011f7f1ee"),
    ("darwin", "arm64"): ("darwin_all", "0452671a98a290ab7c5e49b274fdc77b34c5cdb595b4305cfdb64ae011f7f1ee"),
}

SPEC = "contracts/openapi/openapi.yaml"
ALLOWANCES = "BREAKING-CHANGES.md"
LEVELS = {2: "WARN", 3: "ERR"}


def fail(message):
    print(f"openapi-breaking: FAILED - {message}", file=sys.stderr)
    sys.exit(1)


def git(*args, check=True):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and result.returncode != 0:
        fail(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result


def oasdiff_binary():
    override = os.environ.get("OASDIFF_BIN")
    if override:
        binary = Path(override)
    else:
        key = (platform.system().lower(), platform.machine().lower())
        if key not in OASDIFF_SHA256:
            fail(f"no pinned oasdiff build for {key}; set OASDIFF_BIN to oasdiff {OASDIFF_VERSION}")
        suffix, digest = OASDIFF_SHA256[key]
        cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
        binary = cache / "sessionlayer-contracts" / f"oasdiff-{OASDIFF_VERSION}-{suffix}" / "oasdiff"
        if not binary.exists():
            url = (f"https://github.com/oasdiff/oasdiff/releases/download/v{OASDIFF_VERSION}/"
                   f"oasdiff_{OASDIFF_VERSION}_{suffix}.tar.gz")
            with urllib.request.urlopen(url, timeout=60) as response:
                archive = response.read()
            if hashlib.sha256(archive).hexdigest() != digest:
                fail(f"{url} does not match its pinned sha256")
            with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
                member = tar.getmember("oasdiff")
                if not member.isfile():
                    fail("the oasdiff archive entry is not a regular file")
                data = tar.extractfile(member).read()
            binary.parent.mkdir(parents=True, exist_ok=True)
            partial = binary.with_suffix(".partial")
            partial.write_bytes(data)
            partial.chmod(0o755)
            partial.replace(binary)
    version = subprocess.run([str(binary), "--version"], capture_output=True, text=True).stdout
    if f"oasdiff version {OASDIFF_VERSION}" not in version:
        fail(f"{binary} reports {version.strip()!r}, expected oasdiff {OASDIFF_VERSION}")
    return binary


def info_version(text):
    """`info.version` of a spec, read from the top-level `info:` block."""
    block = re.search(r"^info:\n((?:[ \t].*\n|\n)*)", text, re.MULTILINE)
    match = block and re.search(r"^  version: *['\"]?([^'\"\s]+)", block.group(1), re.MULTILINE)
    if not match:
        fail("could not read info.version")
    return match.group(1)


def major(version):
    return int(version.split(".")[0])


def read_allowances(tag):
    """The rows of the fenced `allow` block under `## Against <tag>`."""
    text = Path(ALLOWANCES).read_text(encoding="utf-8")
    section = re.search(rf"^## Against {re.escape(tag)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    if not section:
        return []
    rows = []
    for block in re.findall(r"^```allow\n(.*?)^```", section.group(1), re.MULTILINE | re.DOTALL):
        for number, line in enumerate(block.splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            fields = [field.strip() for field in line.split(" | ")]
            if len(fields) != 4 or not all(fields):
                fail(f"{ALLOWANCES} ({tag}): malformed row {line!r}; expected 'rule | operation | text | reason'")
            rows.append({"rule": fields[0], "operation": fields[1], "text": fields[2], "reason": fields[3],
                         "line": line, "used": 0})
    return rows


def accepts(row, change):
    if row["rule"] != change["id"] or row["text"] not in change["text"]:
        return False
    operation = f"{change['operation']} {change['path']}" if change.get("operation") else "-"
    return row["operation"] in ("*", operation)


def describe(change):
    where = f"{change['operation']} {change['path']}" if change.get("operation") else change.get("section", "-")
    return f"{LEVELS[change['level']]} {change['id']} | {where} | {change['text']}"


def main():
    os.chdir(git("rev-parse", "--show-toplevel").stdout.strip())

    described = git("describe", "--tags", "--abbrev=0", "--match", "v[0-9]*", "HEAD", check=False)
    if described.returncode != 0:
        fail("no release tag reachable from HEAD (a CI checkout needs fetch-depth: 0)")
    tag = described.stdout.strip()

    base = git("show", f"{tag}:{SPEC}", check=False)
    if base.returncode != 0:
        print(f"openapi-breaking: {tag} has no {SPEC}; nothing to compare - skipped")
        return
    revision = Path(SPEC).read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as scratch:
        base_path = Path(scratch) / "base.yaml"
        base_path.write_text(base.stdout, encoding="utf-8")
        result = subprocess.run(
            [str(oasdiff_binary()), "breaking", "--format", "json",
             "--allow-external-refs=false", "--stability-level", "beta", str(base_path), SPEC],
            capture_output=True, text=True)
    if result.returncode != 0:
        fail(f"oasdiff exited {result.returncode}: {result.stderr.strip()}")
    changes = [c for c in json.loads(result.stdout or "[]") if c.get("level") in LEVELS]

    rows = read_allowances(tag)
    unaccepted = []
    for change in changes:
        matching = [row for row in rows if accepts(row, change)]
        for row in matching:
            row["used"] += 1
        if not matching:
            unaccepted.append(change)
    unused = [row for row in rows if not row["used"]]

    ok = True
    if unaccepted:
        ok = False
        print(f"openapi-breaking: {len(unaccepted)} breaking change(s) against {tag} that "
              f"{ALLOWANCES} does not accept:", file=sys.stderr)
        for change in unaccepted:
            print(f"  {describe(change)}", file=sys.stderr)
        print(f"  Restore compatibility, or add a reviewed row under '## Against {tag}' in {ALLOWANCES}.",
              file=sys.stderr)
    if unused:
        ok = False
        print(f"openapi-breaking: {len(unused)} row(s) in {ALLOWANCES} ({tag}) accept nothing in this diff:",
              file=sys.stderr)
        for row in unused:
            print(f"  {row['line']}", file=sys.stderr)

    accepted = len(changes) - len(unaccepted)
    if accepted and "-" not in tag:
        base_version, revision_version = info_version(base.stdout), info_version(revision)
        if major(revision_version) <= major(base_version):
            ok = False
            print(f"openapi-breaking: {accepted} accepted breaking change(s) against the release {tag} "
                  f"need a major info.version bump ({base_version} -> {revision_version})", file=sys.stderr)

    if not ok:
        sys.exit(1)
    print(f"openapi-breaking: OK against {tag} ({len(changes)} breaking change(s), all accepted in {ALLOWANCES})"
          if changes else f"openapi-breaking: OK against {tag} (no breaking changes)")


if __name__ == "__main__":
    main()
