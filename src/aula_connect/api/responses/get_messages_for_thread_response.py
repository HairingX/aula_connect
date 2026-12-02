"""Aula's answer to messaging.getMessagesForThread."""

from typing import NotRequired, TypedDict, List

from .common_data import AulaStatusData
from .get_all_posts_response import AulaPostFileData, AulaPostMediaData
from .get_message_threads_response import AulaThreadRecipientData, AulaMessageTextData

class AulaMessageLinkData(TypedDict):
    """A link to a file elsewhere, such as OneDrive or Google Drive."""
    url: NotRequired[str|None]

class AulaMessageDocumentData(TypedDict):
    """A document of Aula's own documents."""
    isDeleted: NotRequired[bool|None]

class AulaMessageAttachmentData(TypedDict):
    """What is attached to a message: a file, a picture or a video, a link or a document."""
    name: NotRequired[str|None]
    status: NotRequired[str|None]
    file: NotRequired[AulaPostFileData|None]
    media: NotRequired[AulaPostMediaData|None]
    link: NotRequired[AulaMessageLinkData|None]
    document: NotRequired[AulaMessageDocumentData|None]

class AulaMessageData(TypedDict):
    """A message."""
    attachments: NotRequired[List[AulaMessageAttachmentData]|None]
    canReplyToMessage: bool
    hasAttachments: bool
    id: str
    messageType: str
    sendDateTime: str
    sender: NotRequired[AulaThreadRecipientData|None]
    text: NotRequired[AulaMessageTextData|None]

class AulaMessagesForThreadData(TypedDict):
    """A page of a thread's messages."""
    extraRecipientsCount: NotRequired[int|None]
    hasSecureDocuments: bool
    id: int
    institutionCode: str
    isArchived: bool
    lastReadMessageId: str
    marked: bool
    messages: List[AulaMessageData]
    moreMessagesExist: bool
    muted: bool
    page: int
    recipients: List[AulaThreadRecipientData]
    sensitive: bool
    subject: str
    threadCreator: AulaThreadRecipientData
    threadStartedDateTime: str
    totalMessageCount: int

class AulaGetMessagesForThreadResponse(TypedDict):
    """The answer, with a page of messages."""
    data: AulaMessagesForThreadData
    status: AulaStatusData
    version: int
