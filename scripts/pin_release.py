#!/usr/bin/env python3
"""Pin the installers to a published release: python3 scripts/pin_release.py v3.7.0

Resolves the tag to its commit on the public repository and writes both into install.sh and
install.py. Run it after the release is published, review the commit, and open a PR."""

import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_URL = "https://github.com/mmeneze/stackrangers.git"


def resolve(tag, repo=REPO_URL):
    """The commit a tag points at ("" when the tag does not exist). An annotated tag is
    followed to its commit (the ^{} line)."""
    out = subprocess.run(["git", "ls-remote", "--", repo, f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
                         check=True, stdout=subprocess.PIPE).stdout.decode()
    shas = dict(reversed(line.split("\t")) for line in out.splitlines())
    return shas.get(f"refs/tags/{tag}^{{}}") or shas.get(f"refs/tags/{tag}", "")


def pin(text, tag, commit):
    text, refs = re.subn(r'(PINNED_REF ?= ?)"[^"]*"', rf'\g<1>"{tag}"', text)
    text, commits = re.subn(r'(PINNED_COMMIT ?= ?)"[^"]*"', rf'\g<1>"{commit}"', text)
    if (refs, commits) != (1, 1):
        raise ValueError("expected exactly one PINNED_REF and one PINNED_COMMIT")
    return text


def main(argv):
    if len(argv) != 1 or not re.fullmatch(r"v\d+\.\d+\.\d+", argv[0]):
        print("usage: pin_release.py vX.Y.Z", file=sys.stderr)
        return 2
    commit = resolve(argv[0])
    if not commit:
        print(f"{argv[0]} is not a published tag", file=sys.stderr)
        return 1
    for name in ("install.sh", "install.py"):
        path = os.path.join(HERE, name)
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(pin(text, argv[0], commit))
    print(f"pinned {argv[0]} at {commit}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
