"""The weekly plans of Meebook."""

from dataclasses import dataclass
import datetime
from typing import List, Optional

from ..unknown import AulaUnknown
from .constants import AulaWeeklyPlanTaskType

@dataclass
class AulaDailyPlanTask:
    """A task/entry in a daily plan from the Meebook weekly plan API.

    author: Author of the task (likely the teacher, but not always populated)
    content: The task content/description (in younger classes, often describes the day's work/activities)
    group: The class/group name. Freeform text, e.g. `1A`, `1a matematik`
    id: Unique task ID
    pill: Subject label, e.g. `Matematik`, `Dansk`. Used as a category/tag in the Aula UI.
    type: Task type: an assignment that must be completed (shown with a clock icon in Aula), or an
        informational comment (shown with an info icon)
    editUrl: URL for editing the task in Meebook (optional)
    title: Task title, used for assignment-type tasks (optional)
    """
    author: str
    content: str
    group: str
    id: int
    pill: str
    type: AulaWeeklyPlanTaskType | AulaUnknown
    editUrl: Optional[str|None] = None
    title: Optional[str|None] = None

@dataclass
class AulaDailyPlan:
    """A day of a child's Meebook weekly plan."""
    date: datetime.date
    tasks: List[AulaDailyPlanTask]

@dataclass
class AulaWeeklyPlan:
    """A child's Meebook weekly plan, by day."""
    from_date: datetime.date
    name: str
    to_date: datetime.date
    unilogin: str
    daily_plans: List[AulaDailyPlan]