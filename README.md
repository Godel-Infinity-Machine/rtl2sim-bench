# RTL2Sim-Bench

[![RTL differential tests](https://github.com/Godel-Infinity-Machine/rtl2sim-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/Godel-Infinity-Machine/rtl2sim-bench/actions/workflows/ci.yml)

**Can a coding agent repair a simulator that gets the instruction count right but the fault location wrong?**

One runnable calibration task for the [lowRISC Ibex](https://github.com/lowRISC/ibex) RISC-V fetch FIFO. A solver edits a Python cycle model using SystemVerilog and public traces. An independent verifier checks six signals on every held-out cycle.

[中文说明](README.zh-CN.md) · [Task](tasks/ibex-fetch-fifo/instruction.md) · [Experiment data](results/ablation.json) · [Reproduction notes](docs/protocol.md)

## Try it

From the repository root with Python 3.10+ and the standard library:

```sh
python -m bench.demo --check
```

Open [docs/index.html](docs/index.html) locally in a browser. Select **Bypass + pop**, inspect `mixed-12800` at cycle 2, then switch to **All three fixes**. The viewer embeds measured predictions on public inputs and aggregate holdout metrics. No API key, server, GPU or simulator is needed for replay.

![Ibex RTL and the partially repaired simulator disagree on the Plus2 flag at cycle 2](docs/preview.png)

## What the verifier catches

The experiment exhausts eight combinations of three hand-written fixes. Selection uses **12 public traces** only. We then audit every variant on **72 new traces**. A transfer counts when the fetch output is valid, the consumer is ready and there is no redirect.

| Simulator | Traces with matching transfer count | Correct cycles | Exact traces | Reward |
|---|---:|---:|---:|---:|
| Starter | 10 / 72 | 1,153 / 9,216 | 0 / 72 | 0 |
| Bypass + pop | 72 / 72 | 9,117 / 9,216 | 41 / 72 | 0 |
| All three fixes | 72 / 72 | 9,216 / 9,216 | 72 / 72 | 1 |
| Independent Python oracle | 72 / 72 | 9,216 / 9,216 | 72 / 72 | 1 |

The count-only objective ties two models and favors the smaller patch. Its **99 wrong cycles** all miss `out_err_plus2_o`. This bit distinguishes a fault on the second half of an instruction that spans two words. Cycle-level selection resolves the tie. The binary verifier requires every scored field to match. These numbers describe controlled code variants. Agent pass rates are unmeasured.

## Reproduce or extend

| Goal | Command from the project root |
|---|---|
| Run the regression suite | `python -m unittest discover -s tests -v` |
| Inspect the starter's first public error | `python tasks/ibex-fetch-fifo/environment/probe.py` |
| Check a trusted model on public inputs | `python tasks/ibex-fetch-fifo/environment/probe.py my_model.py` |
| Rebuild the offline viewer | `python -m bench.report` |
| Cross-check cached labels with both RTL engines | `python -m bench.generate` |
| Generate fresh holdout inputs | `python -m bench.generate --fresh 17` |
| Evaluate the second split | `python -m bench.demo --heldout build/heldout-17.jsonl` |

RTL regeneration requires Icarus Verilog, Verilator 5, Make and a C++ compiler. Each engine runs the same SystemVerilog testbench. A difference in any row fails the check. [Full protocol and scope](docs/protocol.md).

## Coding-agent evaluation

[The Harbor task](tasks/ibex-fetch-fifo) includes a starter image, instructions, an oracle and a separate verifier. For an oracle smoke test on a Docker host with Python 3.12:

```sh
python -m pip install harbor==0.31.0
harbor run -p tasks/ibex-fetch-fifo -a oracle
harbor run -p tasks/ibex-fetch-fifo -a nop
```

Expected rewards are 1 and 0. The [CI workflow](.github/workflows/ci.yml) checks both Harbor trials, including the separate verifier handoff and exact cycle counts. Run untrusted agents only in isolated environments. The local probe executes Python code and is intended for trusted submissions.

## Scope and attribution

This is an independent, module-level adaptation of the cached RTL comparison approach in [BOOMerang](https://arxiv.org/abs/2611.25438) and [CHIA's gem5 alignment example](https://github.com/ucb-bar/chia/tree/main/examples/gem5_align). The implementation targets one Ibex block. It does not run gem5, BOOM or CHIA, measure full-core IPC, or train a language model.

Apache-2.0. The unmodified Ibex source retains its [upstream license and notices](tasks/ibex-fetch-fifo/environment/ibex/). See [NOTICE](NOTICE).
