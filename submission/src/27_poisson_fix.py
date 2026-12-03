"""Run the original Step Q with UTF-8 and check the release files before age filtering.

Use the same arguments as 27_poisson.py. See ../docs/poisson_review.md.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import pandas as pd


FOLDERS = ("appdetails", "appdetails_nl_2026-11-20")


def check_dates(data):
    """Mirror the original folder precedence. Keep genuinely undated games."""
    seen = set()
    counts = Counter()
    for name in FOLDERS:
        folder = Path(data).expanduser() / "steam" / name
        files = [p for p in folder.glob("*.json") if p.stem.isdigit()]
        if not files:
            raise ValueError(f"No numeric Steam JSON files in {folder}. See ../docs/poisson_review.md")
        for path in files:
            app = int(path.stem)
            if app in seen:
                continue
            seen.add(app)
            try:
                obj = json.loads(path.read_text(encoding="utf-8"))
                record = obj.get(str(app), obj) if isinstance(obj, dict) else None
                if not isinstance(record, dict) or "success" not in record:
                    raise ValueError("expected Steam appdetails record")
                if record["success"] is False:
                    counts["unavailable"] += 1
                    continue
                if record["success"] is not True or not isinstance(record.get("data"), dict):
                    raise ValueError("missing Steam data object")
                date = record["data"].get("release_date", {}).get("date")
                if not date:
                    counts["blank"] += 1
                elif pd.isna(pd.to_datetime(date, errors="coerce")):
                    raise ValueError("unrecognized nonblank release date")
                else:
                    counts["dated"] += 1
            except (OSError, ValueError, AttributeError, TypeError) as exc:
                raise ValueError(f"Cannot read release metadata in {path}: {exc}") from exc
    if not counts["dated"]:
        raise ValueError("No usable release dates")
    return counts


def main():
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--data")
    parser.add_argument("--min-age-months", type=float, default=0)
    args, rest = parser.parse_known_args()
    if not any(arg in ("-h", "--help") for arg in rest):
        if not args.data:
            parser.error("supply --data explicitly")
        other_flags = {"--itad", "--out", "--boot-payoff", "--boot-iv", "--parts"}
        if any(arg.startswith("--") and arg.split("=", 1)[0] not in other_flags for arg in rest):
            parser.error("use the full option names shown by --help")
        if args.min_age_months:
            try:
                counts = check_dates(args.data)
            except ValueError as exc:
                parser.error(str(exc))
            print("Release files before matching to the study panel:", dict(counts), flush=True)
    script = Path(__file__).with_name("27_poisson.py")
    return subprocess.call([sys.executable, "-I", "-X", "utf8", str(script), *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())
