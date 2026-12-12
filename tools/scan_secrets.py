"""Check Git blobs without printing matched secret values."""

import re
import subprocess
import sys

PATTERN = re.compile(
    rb"AIza[\w-]{35}|sk-(?:ant-|proj-)?[\w-]{24,}|xox[baprs]-[\w-]{16,}|"
    rb"gh[pousr]_[a-zA-Z0-9]{30,}|eyJ[\w-]{12,}\.[\w-]+\.[\w-]+|"
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
    rb"postgres(?:ql)?://[^\s/:@]+:[^\s/@<>]+@"
)


def scan():
    bad = set()
    blobs = {}
    for row in subprocess.check_output(
        ["git", "rev-list", "--objects", "--all"]
    ).splitlines():
        sha, space, path = row.partition(b" ")
        if space:
            blobs[sha] = path
    for row in subprocess.check_output(["git", "ls-files", "--stage", "-z"]).split(
        b"\0"
    ):
        if row:
            meta, path = row.split(b"\t", 1)
            blobs[meta.split()[1]] = path
    for sha, path in blobs.items():
        if subprocess.check_output(["git", "cat-file", "-t", sha]).strip() == b"blob":
            if PATTERN.search(
                subprocess.check_output(["git", "cat-file", "blob", sha])
            ):
                bad.add(path.decode())
    for path in sorted(bad):
        print("Inspect credential-like value in", path, file=sys.stderr)
    print("Git history and index scan:", len(bad), "flagged paths")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(scan())
