"""Development task inventory. Do not send target conditions to an agent."""

from .meters import burst, credits
from .priority import auction, rotation
from .stock import carton, seats
from .streams import packet, sequence
from .workflow import practice, review

APPS = (credits, burst, packet, sequence, review, practice, seats, carton, auction, rotation)
