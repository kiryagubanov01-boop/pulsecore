from __future__ import annotations

import argparse
from pathlib import Path

from keygen import generate_keys


def export_batch(count: int, filename: str, plan: str, days: int | None) -> list[str]:
    keys = list(dict.fromkeys(generate_keys(count, plan, days)))
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(keys) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return keys


def main() -> None:
    parser = argparse.ArgumentParser(description="Export a batch of PulseCore keys")
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--plan", choices=("free", "pro"), default="pro")
    parser.add_argument("--days", type=int, default=None)
    parser.add_argument("--filename", default="keys_for_shop.txt")
    args = parser.parse_args()
    keys = export_batch(args.count, args.filename, args.plan, args.days)
    print(f"Exported {len(keys)} keys to {args.filename}")


if __name__ == "__main__":
    main()
