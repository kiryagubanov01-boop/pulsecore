from __future__ import annotations

import argparse
import time


def generate_keys(count: int = 5, plan: str = "pro", days: int | None = None) -> list[str]:
    from licensing import issue_key

    expires_at = time.time() + days * 86400 if days else None
    return [issue_key(plan, expires_at) for _ in range(max(0, count))]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate PulseCore license keys")
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--plan", choices=("free", "pro"), default="pro")
    parser.add_argument("--days", type=int, default=None, help="Validity in days; omit for lifetime")
    args = parser.parse_args()
    for key in generate_keys(args.count, args.plan, args.days):
        print(key)


if __name__ == "__main__":
    main()
