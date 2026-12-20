#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

# bootstrap src on sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core import classify_queue, classify_batch, summarize

def load_input(path: Path):
    with path.open() as f:
        data = json.load(f)
    return data

def main():
    p = argparse.ArgumentParser(description="Queued job stall classifier")
    p.add_argument("--input", required=True, help="Path to JSON observation or list")
    p.add_argument("--stall-ratio", type=float, default=3.0)
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    data = load_input(Path(args.input))
    if isinstance(data, list):
        result = classify_batch(data, stall_ratio=args.stall_ratio)
    else:
        result = classify_queue(data, stall_ratio=args.stall_ratio)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(summarize(result))
        if "reasons" in result:
            for r in result["reasons"]:
                print(f"- {r}")

    # exit code mapping
    v = result["verdict"]
    if v in ("normal_queue", "already_allocated", "all_normal"):
        code = 0
    elif v in ("platform_congestion", "platform_incident", "unknown_no_signal", "needs_attention"):
        code = 1
    elif v in ("likely_stalled", "has_stalled", "inconclusive"):
        code = 2
    else:
        code = 1
    sys.exit(code)

if __name__ == "__main__":
    main()
