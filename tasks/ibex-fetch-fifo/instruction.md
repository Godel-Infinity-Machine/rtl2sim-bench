# Calibrate the Ibex instruction fetch model

An instruction-fetch simulator disagrees with the Ibex RTL. Repair **only**
`/app/model.py`. Use the source in `/app/ibex/ibex_fetch_fifo.sv` as the
specification. The hardware has NUM_REQS=2, ResetAll=1, cheriot_force_uc_i=0,
and DII_SIM is undefined. A Python 3.12 standard-library environment is provided.

Run `cd /app && python3 probe.py` for public feedback. Each line of
`public.jsonl` contains a trace name and equal-length inputs and outputs.
Index 0 is the first cycle after reset. The public workloads are shorter
than the evaluation workloads. Aim to generalize to new stimulus sequences.

## Interface

Keep a zero-argument class `Model`. A new instance starts each trace with
an empty FIFO and PC zero. On every cycle the harness calls
`step(clear, addr, valid, word, fault, ready)` once. The six positional
arguments are unsigned integers corresponding to clear_i, in_addr_i,
in_valid_i, in_rdata_i, in_err_i and out_ready_i. The driver never pushes
on full unless clearing. Invalid words and their error pins may carry noise.
Addresses are halfword-aligned. All addresses and data wrap at 32 bits.

Return six integers in this order, sampled **before** the rising edge,
then retain the state after that edge for the next call.

| Index | Field | Scoring convention |
|---|---|---|
| 0 | out_addr_o | Current 32-bit PC, even on invalid cycles |
| 1 | busy_o | Unsigned 2-bit vector as an integer, even on invalid cycles |
| 2 | out_valid_o | Bit, independent of whether the receiver is ready |
| 3 | out_rdata_o | Zero when invalid or faulted. Zero-extend the low 16 bits for compressed instructions. Otherwise return the entire 32-bit instruction. |
| 4 | out_err_o | Zero when invalid |
| 5 | out_err_plus2_o | Zero unless valid and faulted |

A low instruction halfword with bits [1:0] unequal to 3 denotes a compressed
instruction when the first word is fault-free. A redirect affects next state.
The current cycle's outputs are still scored. Backpressure, mixed instruction
sizes, simultaneous events, faults and address wraparound are in scope.

## Submission and evaluation

Submit a self-contained regular Python file up to 64 KiB. Use a deterministic
online model. No I/O, subprocesses, fixture lookups, randomness or harness
changes. Do not print. Return integers, including 0 or 1 for bits.
The verifier runs Python in isolated mode with the standard library only.
It allows 5 CPU seconds, 10 wall seconds and 256 MiB for all 72 traces of
128 cycles. The reward is 1 exactly when all six fields on every cycle match,
and 0 otherwise. Public diagnostics are for development.
