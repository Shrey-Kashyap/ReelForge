"""Reject common private artifacts and accidental literal service credentials."""

import re, subprocess
from pathlib import Path

files = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
for name in filter(None, files):
    path = Path(name)
    if (
        path.name.startswith((".dev.vars", ".env"))
        and path.name != ".env.example"
        or path.suffix in {".pem", ".key", ".p12", ".sqlite", ".onnx"}
    ):
        raise SystemExit("Private artifact: " + name)
    if path.suffix not in {".jpg", ".wav", ".m4a", ".mp4"} and re.search(
        rb"(?m)^(?:AGENT_KEY|OWNER_KEY|GOOGLE_SECRET|VAULT_KEY)=[^\s]+|-----BEGIN (?:RSA )?PRIVATE KEY-----",
        path.read_bytes(),
    ):
        raise SystemExit("Review " + name)
print("Tracked file check passed")
