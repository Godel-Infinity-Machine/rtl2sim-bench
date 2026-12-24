"""Build cycle-accurate fixtures. No Python model participates in label creation."""
import argparse
import hashlib
import json
import random
import subprocess
import tempfile
from pathlib import Path

from . import HOLDOUT, PUBLIC, ROOT, RTL

# Each profile uses mixed 16/32-bit instructions. Parameters are percentages.
#               word offered, consumer ready, redirect, fault, compressed
PROFILES = {
    "bypass": (58, 100, 2, 0, 22),
    "pressure": (95, 37, 1, 1, 74),
    "redirect": (83, 62, 21, 3, 50),
    "fault": (72, 74, 4, 21, 54),
    "mixed": (72, 69, 5, 4, 46),
    "boundary": (64, 84, 7, 4, 25),
}


def workload(seed, length, profile):
    rng = random.Random(seed)
    offer, ready, jump, fault, compressed = PROFILES[profile]

    def chance(percent):
        return int(rng.randrange(100) < percent)

    def halfword():
        low = rng.randrange(3) if chance(compressed) else 3
        return (rng.getrandbits(14) << 2) | low

    for t in range(length):
        clear = 1 if t == 0 else chance(jump)
        addr = rng.getrandbits(31) << 1 if clear else 0
        if profile == "boundary" and clear:
            addr = 0xFFFFFFE2 + 4 * rng.randrange(8)
        word = halfword() | (halfword() << 16)
        yield [clear, addr, chance(offer), word, chance(fault), chance(ready)]


def cases(offset=0):
    for split, count, length, base in [
        ("public", 2, 32, 12400), ("heldout", 12, 128, 82300 + 1000 * offset)
    ]:
        for idx, name in enumerate(PROFILES):
            for k in range(count):
                seed = base + idx * 100 + k
                yield split, f"{name}-{seed}", list(workload(seed, length, name))


def simulate(engine, directory, stimuli):
    out = directory / "sim.vvp"
    sources = [str(RTL), str(ROOT / "rtl/tb.sv")]
    include = "-I" + str(ROOT / "rtl")
    if engine == "iverilog":
        build = ["iverilog", "-g2012", include, "-s", "tb", "-o", str(out)]
        run = ["vvp", str(out)]
    else:
        obj = directory / "obj"
        build = ["verilator", "--binary", "--timing", "--top-module", "tb",
                 "-j", "2", include, "--Mdir", str(obj)]
        run = [str(obj / "Vtb")]
    p = subprocess.run(build + sources, capture_output=True, text=True, timeout=240)
    if p.returncode:
        raise RuntimeError(p.stdout + p.stderr)
    p = subprocess.run(run + ["+file=" + str(stimuli)], capture_output=True,
                       text=True, timeout=60)
    if p.returncode:
        raise RuntimeError((p.stdout + p.stderr)[-1400:])
    rows = []
    for line in p.stdout.splitlines():
        if line.startswith("ROW "):
            _, accepted, pc, busy, valid, data, err, plus = line.split()
            rows.append([int(accepted), int(pc, 16), int(busy), int(valid),
                         int(data, 16), int(err), int(plus)])
    return rows


def collect(engines, offset=0):
    workloads = list(cases(offset))
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        path = directory / "stimuli.txt"
        with path.open("w", encoding="ascii") as f:
            for _, _, cycles in workloads:
                for i, (c, a, v, d, e, r) in enumerate(cycles):
                    f.write(f"{int(i == 0)} {c} {a:08x} {v} {d:08x} {e} {r}\n")
        expected = sum(len(cycles) for _, _, cycles in workloads)
        rows = None
        for engine in engines:
            result = simulate(engine, directory, path)
            if len(result) != expected:
                raise RuntimeError(f"{engine} returned {len(result)}/{expected} rows")
            if rows is not None and rows != result:
                i = next(i for i, pair in enumerate(zip(rows, result)) if pair[0] != pair[1])
                raise RuntimeError(f"RTL engines disagree at row {i}: {rows[i]} vs {result[i]}")
            print(f"{engine}: {expected:,} sampled cycles")
            rows = result

    output = {"public": [], "heldout": []}
    stream = iter(rows)
    for split, name, cycles in workloads:
        outputs = []
        for cycle in cycles:
            accepted, *observed = next(stream)
            # Save actual pins after the testbench's upstream capacity gate.
            cycle[2] = accepted
            outputs.append(observed)
        item = dict(name=name, inputs=cycles, outputs=outputs)
        output[split].append(json.dumps(item, separators=(",", ":")) + "\n")
    return {key: "".join(lines).encode("ascii") for key, lines in output.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["iverilog", "verilator", "both"], default="both")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="replace the canonical caches")
    mode.add_argument("--fresh", type=int, metavar="OFFSET", help="write a new evaluation split")
    args = parser.parse_args()
    if args.fresh is not None and args.fresh <= 0:
        parser.error("fresh offset must be positive")
    engines = ["iverilog", "verilator"] if args.engine == "both" else [args.engine]
    data = collect(engines, args.fresh or 0)
    destinations = {"public": PUBLIC, "heldout": HOLDOUT}
    if args.fresh:
        destinations = {"heldout": ROOT / "build" / f"heldout-{args.fresh}.jsonl"}
    for split, path in destinations.items():
        value = data[split]
        if args.write or args.fresh:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(value)
        elif value != path.read_bytes():
            raise SystemExit(f"Cache differs from RTL: {path}")
        print(f"{path.relative_to(ROOT)} sha256={hashlib.sha256(value).hexdigest()}")


if __name__ == "__main__":
    main()
