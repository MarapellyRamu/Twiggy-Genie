"""Scan project git objects and staged files without emitting matched values."""

import subprocess, re, sys


def git(*args):
    return subprocess.check_output(["git", *args])


pattern = re.compile(
    rb"(?i)(?:gsk_[a-z0-9_-]{20,}|github_pat_[a-z0-9_]{25,}|gh[pousr]_[a-z0-9]{25,}|sk-[a-z0-9_-]{28,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|postgres(?:ql)?(?:\+psycopg)?://[^/\s:]+:[^$\s/@]{4,}@|(?:GROQ_API_KEY|JWT_SECRET|ACCESS_TOKEN)\s*=\s*['\"]?[a-z0-9_.-]{16,}|Bearer [a-z0-9._-]{24,}|eyJ[a-z0-9_-]{15,}\.[a-z0-9_-]{12,}\.)"
)
objects = {}
for line in git("rev-list", "--objects", "--all").splitlines():
    oid, _, name = line.partition(b" ")
    if name:
        objects[oid] = name
for line in git("ls-files", "-s").splitlines():
    info, name = line.split(b"\t", 1)
    objects[info.split()[1]] = name
findings = 0
for oid, name in objects.items():
    if git("cat-file", "-t", oid).strip() != b"blob":
        continue
    if pattern.search(git("cat-file", "blob", oid)) or re.search(
        rb"(?:^|/)(?:\.env(?!\.example)|\.venv/|node_modules/|\.vercel/|.*\.db$)", name
    ):
        print("Review blob", oid[:9].decode())
        findings += 1
if pattern.search(git("log", "--all", "--format=%B")):
    findings += 1
print("Pattern findings", findings)
sys.exit(bool(findings))
