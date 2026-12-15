"""Conventional Python behavior control for the debit fixture."""

import sys

for line in sys.stdin:
    amount, debit = map(int, line.split())
    print(max(0, amount - debit))
