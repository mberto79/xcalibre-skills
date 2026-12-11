---
name: julia-benchmarking
description: Use when benchmarking Julia performance, especially when isolating a representative subproblem from a larger application and separating compilation, allocation, data movement, and steady-state runtime.
---

# Julia Benchmarking

- Benchmark extracted kernels or data slices that preserve the real bottleneck, not only full applications.
- Separate first-run compilation from warmed steady-state timings; warm up at least once with the same types, backend, sizes and control path as the measured case.
- For full simulations, `@time run!(...)` wall time is acceptable after a one-iteration `run!` warmup; then rebuild the configuration with the target iteration count and reinitialise all fields with `initialise!` before measuring.
- Time setup, update and apply phases separately; total time alone hides the cause.
- Track allocations and data movement, especially CPU/GPU transfers and sparse-matrix conversions.
- Prefer representative serialized inputs so runs are deterministic and fast to repeat.
- Compare against the baseline in the same process or with equivalent warmup, and treat surprising speedups or slowdowns as suspect until repeated.
- Change one variable at a time and keep the benchmark command in the final report.
- After performance changes, validate correctness with the focused test and, when feasible, the full workflow.
