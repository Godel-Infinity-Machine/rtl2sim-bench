"""Measure how changing the public objective affects the selected simulator."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys
import tempfile

from . import HOLDOUT, PUBLIC, ROOT, RTL, TASK

sys.path.insert(0, str(TASK / "environment"))
from probe import evaluate  # noqa: E402

STARTER = TASK / "environment" / "model.py"
ORACLE = TASK / "solution" / "model.py"
# Controlled interventions on the starter. These are hand-written hypotheses.
FIXES = {
    "bypass": ("available = n", "available = len(self.words)"),
    "pop": ("if not short:", "if high or not short:"),
    "fault": ("plus2 = 0\n                    err |=",
              "plus2 = int(next_err and not err)\n                    err |="),
}


def variant(names):
    source = STARTER.read_text()
    for name in names:
        old, new = FIXES[name]
        if source.count(old) != 1:
            raise ValueError(f"unexpected starter for {name}")
        source = source.replace(old, new)
    return source


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_valid(result):
    if "invalid" in result:
        raise ValueError(result["invalid"])
    return result


def run(holdout=HOLDOUT):
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        # Rank by public data alone. Enumerate shortest patches first to break ties.
        for size in range(4):
            for names in itertools.combinations(FIXES, size):
                name = "+".join(names) or "starter"
                path = Path(temp) / (name + ".py")
                path.write_bytes(variant(names).encode())
                metrics = require_valid(evaluate(path, PUBLIC, details=True))
                rows.append(dict(candidate=name, sha256=sha(path), public=metrics))
        selected = {}
        for objective in ["count_matched_traces", "correct_cycles"]:
            winner = max(rows, key=lambda row: row["public"][objective])
            selected[objective] = winner["candidate"]
        # Selection is frozen. Now audit every intervention, including the reference.
        rows.append(dict(candidate="oracle", sha256=sha(ORACLE),
                         public=require_valid(evaluate(ORACLE, PUBLIC))))
        for row in rows:
            path = ORACLE if row["candidate"] == "oracle" else Path(temp) / (row["candidate"] + ".py")
            row["heldout"] = require_valid(evaluate(path, holdout))
    summary = dict(selected=selected, rtl_sha256=sha(RTL), public_sha256=sha(PUBLIC),
                   heldout_sha256=sha(holdout), candidates=rows)
    return summary


def table(summary):
    rows = ["Candidate             Public cycles   Held-out cycles    Counts   Exact   Reward"]
    for row in summary["candidates"]:
        p, h = row["public"], row["heldout"]
        rows.append(f"{row['candidate']:<20} {p['cycle_accuracy']:>12.2%} "
                    f"{h['cycle_accuracy']:>17.2%} {h['count_matched_traces']:>6}/72 "
                    f"{h['exact_traces']:>4}/72 {h['reward']:>7}")
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--heldout", type=Path, default=HOLDOUT)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true", help="update the checked-in report")
    mode.add_argument("--check", action="store_true", help="compare to the checked-in report")
    args = ap.parse_args()
    if args.heldout != HOLDOUT and (args.save or args.check):
        ap.error("--save/--check are reserved for the canonical split")
    summary = run(args.heldout)
    print(table(summary))
    for key, value in summary["selected"].items():
        print(f"Selected by public {key}: {value}")
    report = ROOT / "results" / "ablation.json"
    content = (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode()
    if args.save:
        report.write_bytes(content)
    if args.check and content != report.read_bytes():
        raise SystemExit("results differ from the checked-in report")
    if any(summary["candidates"][-1][split]["reward"] != 1 for split in ["public", "heldout"]):
        raise SystemExit("oracle disagreement")


if __name__ == "__main__":
    main()
