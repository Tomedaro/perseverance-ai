#!/usr/bin/env python3
"""Runs test scripts side by side and prints the log of each one that fails.

    run_tests.py FILE...      these files
    run_tests.py --changed    only tests that use, directly or not, a file changed since the last commit

`--changed` is for the time between edits; the gate (dev/check.sh) always runs everything. It names every changed
program file that no test uses, so that silence never looks like success.
"""
from __future__ import annotations

import ast
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Slowest first, so that none of them starts last. The bridge test measures time and needs a calm machine.
FIRST = ["tests/home_smoke.py", "tests/day_smoke.py", "tests/tasknotes_reader_smoke.py", "tests/planning_smoke.py"]
ALONE = ["tests/task_initiation_bridge_smoke.py"]
# What a test uses without importing it: it starts a program, or runs a script of another language.
STARTS = {
    "tests/listen_smoke.py": ["python/ai_system/listen.py"],
    "tests/phone_catch_smoke.py": ["phone-catch/"],
    "tests/tasknotes_reader_smoke.py": ["integrations/tasknotes/"],
}
PROGRAMS = ("python/", "phone-catch/", "integrations/")  # the panel has its own check


def imports(path: Path) -> set[Path]:
    """The project files a Python file imports."""
    found = set()
    for node in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(node, ast.ImportFrom):
            package = "ai_system" if node.level else ""
            base = ".".join(p for p in (package, node.module) if p)
            names = [base, *(f"{base}.{a.name}" for a in node.names)]
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        else:
            continue
        for name in names:
            for folder in ("python", "tests"):
                file = ROOT / folder / (name.replace(".", "/") + ".py")
                if file.is_file():
                    found.add(file)
    return found


def uses(path: Path, seen: set[Path]) -> set[Path]:
    if path not in seen:
        seen.add(path)
        for file in imports(path):
            uses(file, seen)
    return seen


def changed_tests() -> tuple[list[str], list[str]]:
    """The tests that use a changed file, and the changed program files that no test uses."""
    listed = subprocess.run(["git", "status", "--porcelain", "--no-renames", "-uall"], cwd=ROOT, capture_output=True, text=True, check=True)
    changed = {line[3:] for line in listed.stdout.splitlines()}
    tests, used = [], set()
    for test in sorted((ROOT / "tests").glob("*_smoke.py")):
        name = str(test.relative_to(ROOT))
        mine = {str(f.relative_to(ROOT)) for f in uses(test, set())} & changed
        mine |= {c for c in changed if c.startswith(tuple(STARTS.get(name, ["\0"])))}
        if mine:
            tests.append(name)
            used |= mine
    return tests, sorted(c for c in changed - used if c.startswith(PROGRAMS) and not c.endswith(".md"))


def run(test: str) -> tuple[str, float, subprocess.CompletedProcess]:
    began = time.monotonic()
    env = {**os.environ, "PYTHONPATH": f"{ROOT}/python:{ROOT}/tests", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONTZPATH": ""}
    done = subprocess.run([sys.executable, test], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return test, time.monotonic() - began, done


def main() -> int:
    tests, unused = changed_tests() if sys.argv[1:] == ["--changed"] else (sys.argv[1:], [])
    if unused:
        print(f"NOTHING CHECKS {', '.join(unused)}")
    missing = [t for t in tests if not (ROOT / t).is_file()]
    if missing:
        sys.exit(f"no such test: {', '.join(missing)}")
    if not tests:
        print("No test uses what changed.")
        return 0
    began, failed = time.monotonic(), []
    alone = [t for t in tests if t in ALONE]
    rest = sorted((t for t in tests if t not in ALONE), key=lambda t: FIRST.index(t) if t in FIRST else len(FIRST))

    def report(result: tuple[str, float, subprocess.CompletedProcess]) -> None:
        test, seconds, done = result
        print(f"{'FAIL' if done.returncode else 'pass'} {seconds:5.1f}s {test}", flush=True)
        if done.returncode:
            failed.append(test)
            print(done.stdout, flush=True)

    for test in alone:
        report(run(test))
    with ThreadPoolExecutor(os.cpu_count() or 1) as pool:
        for result in pool.map(run, rest):
            report(result)
    print(f"{len(tests) - len(failed)} of {len(tests)} test files passed in {time.monotonic() - began:.0f}s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
