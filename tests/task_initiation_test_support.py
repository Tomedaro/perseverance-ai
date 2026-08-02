"""Non-executing test-accounting helpers for task-initiation suites.

Importing this module produces no output, executes no tests, and imports
no production store or kernel module.  Every importing script process
gets an independent counter state.
"""

from __future__ import annotations

import sys
from typing import Any, Callable

PASSED: int = 0
FAILED: int = 0
SKIPPED: int = 0


def check(description: str, condition: bool) -> None:
    global PASSED, FAILED
    if condition:
        PASSED += 1
    else:
        FAILED += 1
        print(f"FAIL {description}")


def raises(exc_type: type, fn: Callable[..., Any], *a: Any, **kw: Any) -> None:
    try:
        fn(*a, **kw)
    except exc_type:
        check(f"{fn.__name__} raises {exc_type.__name__}", True)
    except Exception as e:
        check(
            f"{fn.__name__} raises {exc_type.__name__} (got {type(e).__name__})",
            False,
        )
    else:
        check(f"{fn.__name__} raises {exc_type.__name__}", False)


def raises_msg(
    exc_type: type,
    expected_message_substring: str,
    fn: Callable[..., Any],
    *a: Any,
    **kw: Any,
) -> None:
    try:
        fn(*a, **kw)
    except exc_type as e:
        check(
            f"{fn.__name__} raises {exc_type.__name__} with '{expected_message_substring}'",
            expected_message_substring in str(e),
        )
    except Exception as e:
        check(
            f"{fn.__name__} raises {exc_type.__name__} (got {type(e).__name__})",
            False,
        )
    else:
        check(f"{fn.__name__} raises {exc_type.__name__}", False)


def skip(reason: str) -> None:
    """Record and report an optional test that could not run."""
    global SKIPPED
    SKIPPED += 1
    print(f"SKIP {reason}")


def finish(label: str) -> None:
    """Print exact result counts for *label* and exit nonzero on failures."""
    print(
        f"=== {label}: {PASSED} passed, {FAILED} failed, "
        f"{SKIPPED} skipped ==="
    )
    if FAILED:
        raise SystemExit(1)
    print("ALL PASS")
