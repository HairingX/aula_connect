"""Aula's answers to presence.getPresenceTemplates and presence.getOverlappingPresenceTemplates, as far as they are read."""

from typing import List, NotRequired, TypedDict

from .common_data import AulaStatusData


class AulaSpareTimeActivityData(TypedDict):
    """When a child goes to a spare time activity on a day, and a note."""
    comment: NotRequired[str|None]
    endTime: NotRequired[str|None]
    startTime: NotRequired[str|None]


class AulaDayTemplateData(TypedDict):
    """A child's plan for one day: when it comes, how and when it goes."""
    activityType: NotRequired[int|None]
    byDate: NotRequired[str|None]
    comment: NotRequired[str|None]
    entryTime: NotRequired[str|None]
    exitTime: NotRequired[str|None]
    exitWith: NotRequired[str|None]
    id: NotRequired[int|None]
    isDefaultEntryTime: NotRequired[bool|None]
    isDefaultExitTime: NotRequired[bool|None]
    isOnVacation: NotRequired[bool|None]
    isPlannedTimesOutsideOpeningHours: NotRequired[bool|None]
    repeatFromDate: NotRequired[str|None]
    repeatPattern: NotRequired[str|None]
    repeatToDate: NotRequired[str|None]
    selfDeciderEndTime: NotRequired[str|None]
    selfDeciderStartTime: NotRequired[str|None]
    spareTimeActivity: NotRequired[AulaSpareTimeActivityData|None]


class AulaPresenceTemplateProfileData(TypedDict):
    """The child a week of plans is for."""
    id: NotRequired[int|None]


class AulaPresenceWeekTemplateData(TypedDict):
    """A child's plans, day by day."""
    dayTemplates: NotRequired[List[AulaDayTemplateData]|None]
    institutionProfile: NotRequired[AulaPresenceTemplateProfileData|None]


class AulaPresenceTemplatesData(TypedDict):
    """Each child's plans."""
    presenceWeekTemplates: NotRequired[List[AulaPresenceWeekTemplateData]|None]


class AulaGetPresenceTemplatesResponse(TypedDict):
    """The answer, with each child's plans."""
    data: AulaPresenceTemplatesData|None
    status: AulaStatusData


class AulaOverlappingPresenceTemplatesData(TypedDict):
    """The period of plans saved before that a repeated plan would overlap."""
    endDate: NotRequired[str|None]
    startDate: NotRequired[str|None]


class AulaGetOverlappingPresenceTemplatesResponse(TypedDict):
    """The answer: the period overlapped, or none where nothing is."""
    data: AulaOverlappingPresenceTemplatesData|None
    status: AulaStatusData
