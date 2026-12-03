"""Aula's answers to presence.getPickupResponsibles and presence.getGoHomeWithList, as far as they are read."""

from typing import List, NotRequired, TypedDict

from .common_data import AulaStatusData


class AulaRelatedPersonData(TypedDict):
    """A person Aula relates to a child, such as a parent."""
    institutionProfileId: NotRequired[int|None]
    name: NotRequired[str|None]
    relation: NotRequired[str|None]


class AulaPickupSuggestionData(TypedDict):
    """A name a guardian saved as one who may fetch a child."""
    id: NotRequired[int|None]
    pickupName: NotRequired[str|None]
    uniStudentId: NotRequired[int|None]


class AulaChildPickupResponsiblesData(TypedDict):
    """Who may fetch one child."""
    pickupSuggestions: NotRequired[List[AulaPickupSuggestionData]|None]
    relatedPersons: NotRequired[List[AulaRelatedPersonData]|None]
    uniStudentId: NotRequired[int|None]


class AulaGetPickupResponsiblesResponse(TypedDict):
    """The answer, with who may fetch each child."""
    data: List[AulaChildPickupResponsiblesData]
    status: AulaStatusData


class AulaGoHomeWithData(TypedDict):
    """A child another child may go home with."""
    fullName: NotRequired[str|None]
    mainGroup: NotRequired[str|None]


class AulaGetGoHomeWithListResponse(TypedDict):
    """The answer, with the children a child may go home with."""
    data: List[AulaGoHomeWithData]|None
    status: AulaStatusData
