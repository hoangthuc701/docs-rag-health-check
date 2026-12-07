"""Download the Odoo Accounting user docs at one pinned commit.

Source: https://github.com/odoo/documentation (CC BY-SA 4.0).
Pinning the commit keeps every number in the report reproducible.

    python scripts/fetch_odoo_docs.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx

REPO = "odoo/documentation"
COMMIT = "622c02c0ed967aaecfcf136cbe71e579bd322bf2"  # branch 20.0, fetched 2026-12-07
PREFIX = "content/applications/finance/accounting"
OUT = Path(__file__).resolve().parent.parent / "data" / "odoo"


def main() -> int:
    tree = httpx.get(
        f"https://api.github.com/repos/{REPO}/git/trees/{COMMIT}?recursive=1", timeout=60
    ).json()
    if tree.get("truncated"):
        print("tree listing truncated; aborting", file=sys.stderr)
        return 1
    paths = sorted(
        t["path"] for t in tree["tree"]
        if t["type"] == "blob" and t["path"].endswith(".rst")
        and (t["path"] == PREFIX + ".rst" or t["path"].startswith(PREFIX + "/"))
    )
    with httpx.Client(timeout=60) as c:
        for p in paths:
            r = c.get(f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/{p}")
            r.raise_for_status()
            dest = OUT / p.removeprefix("content/applications/finance/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(r.content)
    (OUT / "SOURCE.json").write_text(json.dumps(
        {"repo": REPO, "commit": COMMIT, "prefix": PREFIX, "files": len(paths),
         "license": "CC BY-SA 4.0"}, indent=2) + "\n", encoding="utf-8")
    print(f"{len(paths)} files -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
