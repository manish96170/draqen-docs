#!/usr/bin/env python3
"""Fail if a commit in <base>..<head> has an author or committer email that is not a GitHub noreply address."""
import re
import subprocess
import sys

ALLOWED = re.compile(r"^([0-9]+\+[A-Za-z0-9-]+@users\.noreply\.github\.com|noreply@github\.com)$")
FIX = 'git config user.email "<id>+<login>@users.noreply.github.com" && git rebase origin/main --exec "git commit --amend --no-edit --reset-author"'


def bad_commits(base, head, repo="."):
    out = subprocess.run(
        ["git", "-C", repo, "log", "--format=%H %ae %ce", f"{base}..{head}"],
        check=True, capture_output=True, text=True,
    ).stdout
    bad = []
    for line in out.splitlines():
        sha, author, committer = line.split(" ", 2)
        if not (ALLOWED.match(author) and ALLOWED.match(committer)):
            bad.append((sha[:8], author, committer))
    return bad


def main(argv):
    if len(argv) != 3:
        print("usage: commit_identity.py <base> <head>", file=sys.stderr)
        return 2
    bad = bad_commits(argv[1], argv[2])
    for sha, author, committer in bad:
        print(f"{sha} author={author} committer={committer}")
    if bad:
        print("Commits must use a GitHub noreply email. Fix with:\n  " + FIX)
        return 1
    print("commit identity ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
