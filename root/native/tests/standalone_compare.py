"""Compare the unchanged standalone probe against two source trees."""

import argparse
import importlib.util
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", required=True, type=Path)
    parser.add_argument("--micropython", required=True, type=Path)
    parser.add_argument("--bootstrap", required=True, type=Path)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("heap_sweep", args.tool)
    sweep = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = sweep
    spec.loader.exec_module(sweep)
    args.output.mkdir(parents=True, exist_ok=False)
    records = []
    for name, source in (("baseline", args.baseline), ("candidate", args.candidate)):
        for heap in (1488, 1216):
            for run in range(1, 4):
                result = sweep.run_probe(args.micropython, args.bootstrap, source, heap)
                label = "%s-%s-%s" % (name, heap, run)
                (args.output / (label + ".stdout")).write_text(result.stdout, encoding="utf-8")
                (args.output / (label + ".stderr")).write_text(result.stderr, encoding="utf-8")
                record = {key: getattr(result, key) for key in (
                    "classification", "returncode", "last_stage", "last_route_node",
                    "failure_type", "failure_message", "lowest_free", "highest_alloc",
                    "final_free", "final_alloc", "teardown_free", "teardown_alloc")}
                record["run"] = label
                records.append(record)
                print("DD_NATIVE|STANDALONE|" + json.dumps(record), flush=True)
    (args.output / "summary.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
