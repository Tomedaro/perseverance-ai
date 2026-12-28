"""Tests of the engines read the same scratch vault many times; the pinned reader takes about half a second each time.

Its answer depends only on its arguments and the files, so one answer is reused while neither changes. Tests of the
reader itself do not use this.
"""
from __future__ import annotations

from pathlib import Path
from unittest import mock

from ai_system import tasknotes_reader
from tasknotes_reader_smoke import digest


def reuse_reads():
    real, known = tasknotes_reader._collect, {}

    def collect(argv, seconds):
        root = argv[argv.index("/tmp/collection") - 1]
        key = (digest(Path(root)), *(a for a in argv if a != root))
        if key not in known:
            known[key] = real(argv, seconds)
        return known[key]

    return mock.patch.object(tasknotes_reader, "_collect", collect)
