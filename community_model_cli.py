"""Private maintenance CLI. Never run on a public artifact runner."""
import argparse
import json

import community_v2 as v2
import learning


def rows():
    with learning.database() as db:
        return learning.stack_rows(db)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["evaluate", "promote", "rollback", "status"])
    args = parser.parse_args()
    if args.action == "rollback":
        result = {"using": v2.rollback(rows)}
    elif args.action == "status":
        result = v2.read("evaluation.json")
    else:
        result = v2.batch(rows, promote=args.action == "promote")
    # Keep snapshots/weights private. Only aggregate outputs leave this CLI.
    print(json.dumps({k: v for k,v in result.items() if k != "dataset"}, indent=2))


if __name__ == "__main__":
    main()
