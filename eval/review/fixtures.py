"""Each edit includes a failing example and a preservation example, both from zero."""

from dataclasses import dataclass

from ..policies.model import Application as App
from ..policies.model import rule as rule


@dataclass(frozen=True)
class Change:
    request: str
    rule: str
    desired: str
    difference: tuple
    keep: tuple


def change(request, rule_name, desired, *difference, keep):
    return Change(request, rule_name, desired, difference, keep)


__all__ = ["App", "change", "rule"]
