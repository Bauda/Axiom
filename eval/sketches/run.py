"""Collect real editor interactions before executing any one-turn branches."""

from .. import interactive
from ..rewire.dialogue import DEADLINE, REQUEST_TIMEOUT
from .feedback import bridge
from .study import editor, inventory, plan, require_version, schedule


def preparation(menu, arm):
    return menu["axiom"]["seconds"] if arm == "menu" else 0


STUDY = interactive.Experiment(
    editor,
    preparation,
    inventory,
    schedule,
    plan,
    require_version,
    bridge,
    DEADLINE,
    REQUEST_TIMEOUT,
)


def sealed(root):
    return interactive.sealed(STUDY, root)


if __name__ == "__main__":
    interactive.main(STUDY)
