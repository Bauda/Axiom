"""Start or resume one frozen local migration trial."""

from ..interactive import main
from ..interactive import sealed as replay
from .study import STUDY


def sealed(root):
    return replay(STUDY, root)


if __name__ == "__main__":
    main(STUDY)
