"""Initialize ignored local settings once, before starting Compose."""
import os
import secrets
from pathlib import Path

path = Path(__file__).with_name(".env")
if not path.exists():
    with open(path, "x", opener=lambda name, flags: os.open(name, flags, 0o600)) as out:
        for key in ("LOCAL_DB_OWNER", "LOCAL_DB_APP", "LOCAL_DJANGO_KEY"):
            print(f"{key}={secrets.token_hex(32)}", file=out)
