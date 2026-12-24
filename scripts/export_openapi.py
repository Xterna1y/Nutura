"""Writes contracts/openapi.yaml from the API code.

Run from the repo root after changing any endpoint:  python scripts/export_openapi.py
Then regenerate the app's types:                     cd app && npm run api:types
"""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

from app.main import app  # noqa: E402

target = ROOT / "contracts" / "openapi.yaml"
text = yaml.safe_dump(app.openapi(), sort_keys=False, allow_unicode=True)
# Python 3.13 renamed this HTTP phrase. Keep one wording, so the file is the same on every computer.
text = text.replace("Unprocessable Content", "Unprocessable Entity")
target.write_text(text, encoding="utf-8", newline="\n")
print(f"Wrote {target.relative_to(ROOT)}")
