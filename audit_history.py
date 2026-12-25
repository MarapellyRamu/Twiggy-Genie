"""Scan project git objects and staged files without emitting matched values."""

import logging
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit
from dotenv import dotenv_values

logging.getLogger("dotenv").disabled = True
configuration = dotenv_values(".env", interpolate=False)
secrets = set()
for key in (
    "GROQ_API_KEY",
    "DATABASE_URL",
    "DIRECT_DATABASE_URL",
    "GITHUB_TOKEN",
    "VERCEL_TOKEN",
    "POSTGRES_PASSWORD",
):
    value = configuration.get(key)
    if not value or len(value) < 10 or value.startswith("sqlite:"):
        continue
    secrets.add(value.encode())
    if key.endswith("DATABASE_URL"):
        password = urlsplit(value).password
        if password and len(password) >= 10:
            secrets.update([password.encode(), unquote(password).encode()])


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


def contains_secret(data):
    return any(secret in data for secret in secrets) or pattern.search(data)


findings = 0
batch = subprocess.check_output(
    ["git", "cat-file", "--batch"], input=b"".join(oid + b"\n" for oid in objects)
)
offset = 0
for oid, name in objects.items():
    end = batch.index(b"\n", offset)
    actual, kind, size = batch[offset:end].split()
    if oid != actual:
        raise RuntimeError("Unexpected Git object")
    offset = end + 1 + int(size) + 1
    if kind != b"blob":
        continue
    if contains_secret(batch[end + 1 : offset - 1]) or re.search(
        rb"(?:^|/)(?:\.env(?!\.example)|\.venv/|node_modules/|\.vercel/|.*\.db$)", name
    ):
        print("Review blob", oid[:9].decode())
        findings += 1
if contains_secret(git("log", "--all", "--format=%B")):
    findings += 1
for root in ("web/dist", "public"):
    for file in Path(root).rglob("*"):
        if file.is_file() and any(secret in file.read_bytes() for secret in secrets):
            print("Review frontend bundle")
            findings += 1
print("Pattern findings", findings)
sys.exit(bool(findings))
