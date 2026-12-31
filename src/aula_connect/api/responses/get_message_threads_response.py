"""Aula's answer to messaging.getThreads."""

from typing import List, NotRequired, TypedDict

from .common_data import AulaProfilePictureData, AulaStatusData

class AulaMessageTextData(TypedDict):
    """The text of a message."""
    html: str

class AulaMailBoxOwnerData(TypedDict):
    """Whose mailbox a sender or recipient is: their institution profile and role."""
    id: NotRequired[int|None]
    portalRole: NotRequired[str|None]

class AulaThreadRecipientData(TypedDict):
    """A sender or recipient."""
    answerDirectlyName: str
    fullName: str
    metadata: str
    mailBoxOwner: NotRequired[AulaMailBoxOwnerData|None]
    profilePicture: NotRequired[AulaProfilePictureData|None]

class AulaThreadChildData(TypedDict):
    """A child a thread is about."""
    displayName: str
    profileId: int
    shortName: str

class AulaThreadLatestMessageData(TypedDict):
    """The newest message of a thread."""
    id: str
    sendDateTime: str
    text: AulaMessageTextData

class AulaThreadData(TypedDict):
    """A thread."""
    creator: AulaThreadRecipientData
    extraRecipientsCount: int
    id: int
    institutionCode: str
    isArchived: bool
    isThreadOrSubscriptionDeleted: bool
    lastReadMessageId: NotRequired[str|None]
    latestMessage: AulaThreadLatestMessageData
    marked: bool
    muted: bool
    read: bool
    recipients: List[AulaThreadRecipientData]
    regardingChildren: List[AulaThreadChildData]
    sensitive: bool
    startedTime: str
    subject: str
    subscriptionId: NotRequired[int|None]

class AulaThreadsData(TypedDict):
    """A page of threads."""
    moreMessagesExist: bool
    page: int
    threads: List[AulaThreadData]

class AulaGetMessageThreadsResponse(TypedDict):
    """The answer, with a page of threads."""
    data: AulaThreadsData
    status: AulaStatusData
    version: int
