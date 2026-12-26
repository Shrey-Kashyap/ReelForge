import secrets, base64, os
from pathlib import Path

path = Path(".dev.vars")
if not path.exists():
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
    ) as f:
        print("ORIGIN=http://127.0.0.1:8787", file=f)
        for name in ["OWNER_KEY", "AGENT_KEY", "VAULT_KEY"]:
            print(
                name + "=" + base64.b64encode(secrets.token_bytes(32)).decode(), file=f
            )
print("Use the OWNER_KEY in .dev.vars to sign in. Keep this file private.")
