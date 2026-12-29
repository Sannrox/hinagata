#!/usr/bin/env python3
"""Fuzz the model graph reader for a bounded time (see fuzz/README.md).

The output may be public, so a failure names the input by hash only. The input
and the fuzzer's own log, which quotes it, stay in fuzz/artifacts/.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import pathlib
import random
import re
import subprocess
import sys
import tempfile

TARGET = "read_graph"
FUZZ_DIR = pathlib.Path(__file__).resolve().parent.parent / "fuzz"
LIMITS = [
    "-max_len=65536",
    "-timeout=10",
    "-malloc_limit_mb=64",
    "-rss_limit_mb=2048",
]


def fuzz_command(corpus: str, seconds: int, seed: int) -> list[str]:
    """New inputs go to `corpus`, the first directory; the seeds are only read."""
    return [
        *("cargo", "fuzz", "run", TARGET, corpus, f"seeds/{TARGET}", "--"),
        *LIMITS,
        f"-max_total_time={seconds}",
        f"-seed={seed}",
        "-print_final_stats=1",
    ]


def search(command: list[str], cwd: pathlib.Path, log: pathlib.Path, rerun: str) -> tuple[bool, str]:
    """Run the fuzzer with its output in `log`; whether it passed, and a report
    that quotes nothing from the log but numbers."""
    with log.open("wb") as handle:
        code = subprocess.run(command, cwd=cwd, stdout=handle, stderr=subprocess.STDOUT).returncode
    output = log.read_text(errors="replace")
    if code == 0:
        runs = re.search(r"^stat::number_of_executed_units:\s*(\d+)$", output, re.M)
        if runs is None or int(runs.group(1)) == 0:
            return False, f"{TARGET}: the fuzzer executed no inputs"
        return True, f"{TARGET}: {runs.group(1)} inputs, no failure"
    saved = re.findall(r"Test unit written to (.+)$", output, re.M)
    if not saved:
        return False, f"{TARGET}: the fuzzer exited with {code} and saved no input\nrerun: {rerun}"
    digest = hashlib.sha256((cwd / saved[-1]).read_bytes()).hexdigest()
    return False, f"{TARGET}: failing input sha256:{digest}\nsearch again: {rerun}"


def self_test() -> None:
    secret = b"\x3a\x07private-name"
    encoded = base64.b64encode(secret).decode()
    with tempfile.TemporaryDirectory() as tmp:
        cwd = pathlib.Path(tmp)
        (cwd / "crash-1").write_bytes(secret)

        def run(script: str) -> tuple[bool, str]:
            return search([sys.executable, "-c", script], cwd, cwd / "log", "RERUN")

        passed, report = run("print('stat::number_of_executed_units: 12')")
        assert passed and "12 inputs" in report, report
        passed, report = run("print('stat::number_of_executed_units: 0')")
        assert not passed, report
        # The fuzzer quotes the input in its own output; the report must not.
        passed, report = run(
            "print('panicked: private-name'); print('Test unit written to crash-1');"
            f"print('Base64: {encoded}'); raise SystemExit(77)"
        )
        assert not passed, report
        assert hashlib.sha256(secret).hexdigest() in report and "RERUN" in report, report
        assert "private-name" not in report and encoded not in report, report
        passed, report = run("print('private-name'); raise SystemExit(1)")
        assert not passed and "saved no input" in report and "private-name" not in report, report
    print("fuzz self-test passed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--seed", type=int, help="random seed of an earlier search")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    # libFuzzer reads 0 as "choose one" for both.
    if args.seconds < 1 or (args.seed is not None and args.seed < 1):
        parser.error("--seconds and --seed must be positive")
    seed = args.seed or random.randint(1, 2**32 - 1)
    # Built first, with visible output: a build failure has no input to hide.
    subprocess.run(["cargo", "fuzz", "build", TARGET], cwd=FUZZ_DIR, check=True)
    log = FUZZ_DIR / "artifacts" / TARGET / "last-run.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    rerun = f"python3 scripts/fuzz.py --seconds {args.seconds} --seed {seed}"
    with tempfile.TemporaryDirectory() as corpus:
        passed, report = search(fuzz_command(corpus, args.seconds, seed), FUZZ_DIR, log, rerun)
    print(report)
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
