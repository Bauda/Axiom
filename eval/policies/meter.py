"""Measure proof queries in this single-threaded study, without changing answers."""

import time
from contextlib import contextmanager
from unittest.mock import patch

from axiom.verify import Budget


@contextmanager
def meter():
    original = Budget.query
    metrics = {"queries": 0, "solver_ms": 0.0}

    def query(self, *terms):
        start = time.perf_counter()
        before = self.calls
        try:
            return original(self, *terms)
        finally:
            metrics["queries"] += self.calls - before
            metrics["solver_ms"] += 1000 * (time.perf_counter() - start)

    with patch.object(Budget, "query", query):
        yield metrics
    metrics["solver_ms"] = round(metrics["solver_ms"], 3)
