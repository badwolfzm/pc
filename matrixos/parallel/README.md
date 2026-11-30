# `mxparcc`: parallel C translation-unit driver

`mxparcc` is a first runnable parallel-build layer for MatrixOS. It invokes the
existing `mxcc` once per `.c` translation unit, compiles independent files
concurrently, and links the resulting objects with `mxcc`. The default job
limit is the CPU count, capped at the number of source files. Temporary object
files are removed after the link completes.

```sh
cd matrixos/frontend
make
cd ../parallel
python3 mxparcc.py --jobs 4 -o app --profile=matrixos path/to/main.c path/to/io.c
```

Pass the same `mxcc` flags that a normal build uses, for example `--tier=avx2`
or `--freestanding`. Use `--mxcc /absolute/path/to/mxcc` to select a driver.
The default is the `matrixos/frontend/build/mxcc` produced by the frontend
Makefile. `--jobs 1` gives a serial build. The final link uses the same flags
as the compile steps; flags which `mxcc` refuses remain refused.

## Scope and boundary

This parallelizes compilation across independent source files. It does not
split one C translation unit among cores, distribute work across multiple
Warden instances, or parallelize the resulting program at runtime. The C
language permits arbitrary control flow, pointer aliasing, I/O and data
dependencies, so a compiler cannot generally replace arbitrary machine code
with matrix multiplication while preserving behavior. Matrix multiplication
is useful for workloads that actually have that algebraic structure; those
kernels can be optimized separately. Runtime parallelization of general C
needs a separate, semantics-preserving transformation and a runtime with
multiple schedulable cores.

`mxparcc` is a host-side build tool. It does not yet run inside Warden or
produce an MXSB container by itself. It uses `mxcc` for every compile and the
final link, so the existing compiler policy remains the enforcement point.
