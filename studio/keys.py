"""Keys the owner saved on the keys page, and sign-ins that renew themselves. Kept in one private file."""
import json
import os
from pathlib import Path

SAVED = Path("data/keys.json")


def load():
    if SAVED.exists():
        for k, v in json.loads(SAVED.read_text()).items():
            os.environ.setdefault(k, v)


def save(new):
    SAVED.parent.mkdir(exist_ok=True)
    old = json.loads(SAVED.read_text()) if SAVED.exists() else {}
    with open(os.open(SAVED, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump({**old, **new}, f)
    os.environ.update(new)
