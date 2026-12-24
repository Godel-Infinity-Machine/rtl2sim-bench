# Evaluation protocol · v0.1

## Ground truth

The reference is the unmodified [Ibex fetch FIFO at commit 35c95d7](https://github.com/lowRISC/ibex/blob/35c95d7a1324bcb6cd0a89c4276949301e8b4823/rtl/ibex_fetch_fifo.sv). The vendored Git blob is `0fcf36cfef6246eef513af631a328221697439a6`. The source, trace and candidate hashes are recorded in [ablation.json](../results/ablation.json).

The [standalone testbench](../rtl/tb.sv) sets NUM_REQS=2 and ResetAll=1. CHERIoT forcing and DII are off. The three-entry queue starts empty with PC zero. A local macro stub replaces the upstream assertion dependency. The bench explicitly checks the two full-queue constraints, gates incoming valid and records the actual pins. It samples combinational outputs before each rising edge. Invalid payloads and faulted instruction data are masked to zero. Only the low halfword of a compressed instruction is scored. See the [contract](../tasks/ibex-fetch-fifo/instruction.md).

The Python generator emits stimuli only. It never computes expected model outputs. Icarus Verilog 12.0 and Verilator 5.032 independently simulated all 9,600 canonical cycles. The normalized rows matched exactly. The oracle uses a deque and a 64-bit byte window to provide a separate implementation check. Agreement on finite traces is not a proof of equivalence.

## Splits and interventions

Six input profiles exercise bypass, backpressure, redirects, errors, mixed traffic and 32-bit address rollover. Within each profile, the public split contains two traces of 32 cycles. The held-out split contains twelve traces of 128 cycles. The same distributions are used with disjoint seeds and different horizons. Inputs are synthetic pin sequences, not program executions. No private datasets or user sessions are used.

Each of three interventions is either present or absent. The search space is deliberately small.

| Intervention | Observable effect |
|---|---|
| bypass | Make an arriving word available to the current combinational output. |
| pop | Release a word when its upper compressed halfword is consumed. |
| fault | Attribute errors to the second word only when the first word is fault-free. |

[The driver](../bench/demo.py) freezes two selections using public feedback. One maximizes traces with equal accepted transfer counts. The other maximizes the number of cycles on which all six outputs match. Ties prefer fewer edits, then enumeration order. Every candidate and a separate oracle are subsequently audited on the held-out data. No model weights change. In these variants the fault signal does not alter throughput. The experiment measures a specific blind spot of an aggregate score and makes no claim about general LLM performance.

The strict reward is 1 only if every output on every evaluated cycle is correct. Accuracy and the per-signal counters are diagnostic. Fields can fail together. A transfer counts only when ready and valid are set and clear is low.

## Reproduction

Run from the repository root. For example, on a Linux host with the appropriate packages:

```sh
python -m bench.generate
python -m bench.demo --check
python -m bench.generate --fresh 17
python -m bench.demo --heldout build/heldout-17.jsonl
```

The second held-out split has SHA-256 `ce574875d86363070c11cae7c0937dfaa33c597174b1ceb8e9ef6d78f1c72cb7`. Both RTL tools agreed on it. The two-fix candidate matched 72/72 counts and 36/72 full traces. The oracle matched every cycle. Use `--engine iverilog` for a faster single-engine pass. Only `--write` replaces canonical fixtures.

## Running a clean evaluation

1. Generate a fresh positive offset outside the agent workspace. In a disposable task copy, replace only `tests/heldout.jsonl` with that file. Keep the generator, oracle and held-out outputs outside the agent image.
2. Give the solver only `instruction.md` and the contents of `environment/`. The request is to edit `/app/model.py` with public feedback. Use a fresh environment for each trial.
3. Harbor 0.31.0 is configured to collect that artifact and use a fresh verifier environment. There the grading script restricts the tests directory and runs a child under UID 65534 when launched as root. The scorer supplies only inputs over stdin and checks shape, ranges, wall time, CPU time and output size on Linux. Isolation of untrusted programs still requires an external sandbox.
4. Retain the task revision, split hash, model, agent version, budget, trial count, per-trial reward, time and cost. Never use evaluation failures as repair feedback on the same split.

The repository includes one task. The canonical split is reproducible and visible to repository readers. Independent blind evaluations require fresh traces. The eight deterministic variants establish verifier behavior and do not estimate task difficulty for agents.
