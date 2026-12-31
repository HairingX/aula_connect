"""Aula's answers to groups.getGroupsByContext and profiles.getContactlist, as far as they are read."""

from typing import List, NotRequired, TypedDict

from .common_data import AulaProfilePictureData, AulaStatusData


class AulaContextGroupData(TypedDict):
    """A group a child is in."""
    id: NotRequired[int|None]
    name: NotRequired[str|None]
    institutionCode: NotRequired[str|None]
    showAsDefault: NotRequired[bool|None]


class AulaChildGroupsData(TypedDict):
    """The groups of one child."""
    profileId: NotRequired[int|None]
    displayName: NotRequired[str|None]
    groups: NotRequired[List[AulaContextGroupData]|None]


class AulaGetGroupsByContextResponse(TypedDict):
    """The answer to groups.getGroupsByContext."""
    status: AulaStatusData
    data: NotRequired[List[AulaChildGroupsData]|None]


class AulaContactAddressData(TypedDict):
    """An address."""
    street: NotRequired[str|None]
    postalCode: NotRequired[int|None]
    postalDistrict: NotRequired[str|None]


class AulaContactData(TypedDict):
    """A person of a group's contact list, or one related to them."""
    id: NotRequired[int|None]
    profileId: NotRequired[int|None]
    fullName: NotRequired[str|None]
    firstName: NotRequired[str|None]
    role: NotRequired[str|None]
    relation: NotRequired[str|None]
    address: NotRequired[AulaContactAddressData|None]
    homePhoneNumber: NotRequired[str|None]
    mobilePhoneNumber: NotRequired[str|None]
    workPhoneNumber: NotRequired[str|None]
    email: NotRequired[str|None]
    currentUserCanViewContactInformation: NotRequired[bool|None]
    profilePicture: NotRequired[AulaProfilePictureData|None]
    relations: NotRequired[List["AulaContactData"]|None]


class AulaGetContactlistResponse(TypedDict):
    """The answer to profiles.getContactlist."""
    status: AulaStatusData
    data: NotRequired[List[AulaContactData]|None]
