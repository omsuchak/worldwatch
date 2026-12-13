import os
from pathlib import Path


def load_dotenv() -> None:
    """Load KEY=VALUE lines from .env files (repo root or watcher/) without overriding real env vars."""
    here = Path(__file__).resolve().parent.parent
    for path in (here / ".env", here.parent / ".env"):
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
