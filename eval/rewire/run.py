"""Run the frozen call-selection experiment with the shared recorder."""

from .. import interactive
from .dialogue import ASSISTED, DEADLINE, REQUEST_TIMEOUT, Dialogue
from .feedback import bridge
from .study import inventory, plan, require_version, schedule


def preparation(menu, arm):
    return menu["seconds"] if arm in ASSISTED else 0


STUDY = interactive.Experiment(
    Dialogue,
    preparation,
    inventory,
    schedule,
    plan,
    require_version,
    bridge,
    DEADLINE,
    REQUEST_TIMEOUT,
)


def perform(root, job, task, menu, client, tool, session):
    return interactive.perform(STUDY, root, job, task, menu, client, tool, session)


def sealed(root):
    return interactive.sealed(STUDY, root)


if __name__ == "__main__":
    interactive.main(STUDY)
