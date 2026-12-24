"""Cycle-level differential scorer. Run locally only with code you trust."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
FIELDS = ("pc", "busy", "valid", "instruction", "error", "plus2")
LIMITS = (0xFFFFFFFF, 3, 1, 0xFFFFFFFF, 1, 1)
RUNNER = """
import json, runpy, sys
try:
    import resource
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    if sys.platform == 'linux':
        resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
except ImportError:
    pass
model = runpy.run_path('submission.py')['Model']
def run(cycles):
    machine = model()
    return [list(machine.step(*sample)) for sample in cycles]
json.dump([run(seq) for seq in json.load(sys.stdin)], sys.stdout)
"""


def read_cases(path):
    cases = [json.loads(line) for line in path.read_text().splitlines()]
    if not cases or len({c["name"] for c in cases}) != len(cases):
        raise ValueError("empty or duplicate test set")
    for item in cases:
        if not item["inputs"] or len(item["inputs"]) != len(item["outputs"]):
            raise ValueError("invalid test length")
        for row in item["outputs"]:
            validate(row)
    return cases


def validate(row):
    if (type(row) is not list or len(row) != len(FIELDS)
            or any(type(x) is not int or not 0 <= x <= limit
                   for x, limit in zip(row, LIMITS))):
        raise ValueError("expected six bounded integer fields per cycle")


def predict(model, cases, timeout=10):
    if model.is_symlink() or not model.is_file() or model.stat().st_size > 65536:
        raise ValueError("expected a single regular model.py file of at most 64 KiB")
    # The child sees only pin sequences. A subprocess alone is not a sandbox.
    options = {}
    if os.name == "posix":
        options["start_new_session"] = True
        if os.geteuid() == 0:
            options.update(user=65534, group=65534, extra_groups=[])
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as output:
        root = Path(tmp)
        submission = root / "submission.py"
        submission.write_bytes(model.read_bytes())
        submission.chmod(0o444)
        root.chmod(0o711)
        payload = json.dumps([case["inputs"] for case in cases]).encode()
        with subprocess.Popen([sys.executable, "-I", "-B", "-S", "-c", RUNNER],
                              cwd=root, env={"PATH": os.defpath}, stdin=subprocess.PIPE,
                              stdout=output, stderr=subprocess.DEVNULL, **options) as proc:
            try:
                proc.communicate(payload, timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                if os.name == "posix":
                    os.killpg(proc.pid, signal.SIGKILL)
                else:
                    proc.kill()
                proc.wait()
                raise ValueError("candidate timed out") from exc
            if proc.returncode:
                raise ValueError("candidate crashed or exceeded a limit")
        if output.tell() > 4194304:
            raise ValueError("candidate output too large")
        output.seek(0)
        return json.load(output)


def score(cases, predictions, *, details=False):
    if type(predictions) is not list or len(predictions) != len(cases) or not cases:
        raise ValueError("wrong trace count")
    total = matched = passed = counts_equal = 0
    wrong = dict.fromkeys(FIELDS, 0)
    groups = {}
    first = None
    for case, actual in zip(cases, predictions):
        expected = case["outputs"]
        if type(actual) is not list or len(actual) != len(expected):
            raise ValueError("wrong cycle count")
        group = case["name"].split("-")[0]
        summary = groups.setdefault(group, {"cycles": 0, "correct": 0})
        counts = [0, 0]
        ok = True
        for t, (pins, want, got) in enumerate(zip(case["inputs"], expected, actual)):
            validate(got)
            total += 1
            summary["cycles"] += 1
            # A redirect cancels the apparent transfer on that edge.
            if not pins[0] and pins[5]:
                counts[0] += want[2]
                counts[1] += got[2]
            if got == want:
                matched += 1
                summary["correct"] += 1
            else:
                ok = False
                for field, x, y in zip(FIELDS, want, got):
                    wrong[field] += int(x != y)
                if details and first is None:
                    first = dict(trace=case["name"], cycle=t, pins=pins,
                                 expected=want, predicted=got)
        passed += int(ok)
        counts_equal += int(counts[0] == counts[1])
    result = dict(reward=int(passed == len(cases)), correct_cycles=matched, cycles=total,
                  cycle_accuracy=round(matched / total, 8), exact_traces=passed,
                  traces=len(cases), count_matched_traces=counts_equal,
                  errors=wrong, profiles=groups)
    if first:
        result["first_mismatch"] = first
    return result


def evaluate(model, data, *, details=False, timeout=10):
    cases = read_cases(data)
    try:
        return score(cases, predict(model, cases, timeout), details=details)
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        return {"reward": 0, "invalid": str(exc)[:160]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", nargs="?", type=Path, default=HERE / "model.py")
    parser.add_argument("--data", type=Path, default=HERE / "public.jsonl")
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate(args.model, args.data, details=args.details or args.data == HERE / "public.jsonl")
    report = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(report + "\n")
    print(report)
