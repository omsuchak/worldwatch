"""Deploy Worldwatch to a Hugging Face Space (Docker SDK, free CPU tier).

    pip install huggingface_hub
    HF_TOKEN=hf_xxx python scripts/deploy_hf_space.py <username>/worldwatch

Optional keys (WINDY_API_KEY, GEMINI_API_KEY) found in the environment are stored as Space secrets.
"""
import os
import sys
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parent.parent
SPACE_HEADER = """---
title: Worldwatch
emoji: 🌍
colorFrom: indigo
colorTo: green
sdk: docker
app_port: 7860
pinned: false
short_description: AI spotting wildlife, weather and trains on public webcams
---

"""


def main() -> None:
    if len(sys.argv) != 2 or "/" not in sys.argv[1]:
        sys.exit("usage: deploy_hf_space.py <username>/<space-name>")
    space_id = sys.argv[1]
    api = HfApi(token=os.environ["HF_TOKEN"])
    api.create_repo(space_id, repo_type="space", space_sdk="docker", exist_ok=True)

    for key in ("WINDY_API_KEY", "GEMINI_API_KEY"):
        if os.environ.get(key):
            api.add_space_secret(space_id, key, os.environ[key])

    with tempfile.TemporaryDirectory() as tmp:
        readme = Path(tmp) / "README.md"
        readme.write_text(SPACE_HEADER + (ROOT / "README.md").read_text(encoding="utf-8"), encoding="utf-8")
        api.upload_folder(
            repo_id=space_id, repo_type="space", folder_path=ROOT,
            allow_patterns=["Dockerfile", ".dockerignore", "watcher/**", "web/**"],
            ignore_patterns=["**/node_modules/**", "**/.next/**", "web/out/**", "watcher/data/**",
                             "watcher/.venv/**", "**/__pycache__/**", "*.pt", "**/.env", "**/.env.*"],
            commit_message="Deploy Worldwatch",
        )
        api.upload_file(path_or_fileobj=readme, path_in_repo="README.md", repo_id=space_id, repo_type="space")
    print(f"https://huggingface.co/spaces/{space_id}")


if __name__ == "__main__":
    main()
