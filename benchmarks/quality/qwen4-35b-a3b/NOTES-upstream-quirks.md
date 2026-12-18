# Upstream quirks found while validating the harness (nothing in third-party code is patched)

1. **EvalPlus 0.3.1 (latest) – HumanEval/32 (`find_zero`) can never pass.** Its special oracle does `continue` without
   recording the test as passed, so every solution scores `fail` on base and plus. Even with that fixed, the canonical
   solution violates the oracle on 6 of 788 plus inputs (numerical conditioning), so plus would still fail. We stay
   bug-compatible so scores remain comparable with published EvalPlus numbers. Effect: HumanEval+ ceiling is 163/164
   (99.4%), combined ceiling 541/542. Guarded by `tests/test_ep_grader.py::upstream_quirk_HumanEval/32`.
2. **EvalPlus on macOS:** `resource.setrlimit(RLIMIT_AS)` raises `ValueError`, which kills every candidate process before
   it reports and scores every task as `timeout`. Worked around with `EVALPLUS_MAX_MEMORY_BYTES=-1` (see `ep_run.grade`);
   the memory cap is enforced by the process-tree watchdog in `sandbox.run` instead.
3. **LiveCodeBench / EvalPlus graders use `multiprocessing` (spawn on macOS):** the worker scripts must have a
   `__main__` guard, and the sandbox must allow AF_UNIX sockets inside the work dir only.
