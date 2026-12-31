"""Aula's message threads and their messages."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import List, Optional

from ..unknown import AulaUnknown
from .aula_post_models import AulaMediaType


class AulaMessageType(StrEnum):
    """What a message in a thread is."""
    RECIPIENTS_ADDED= "RecipientsAdded"
    RECIPIENTS_REMOVED = "RecipientsRemoved"
    MESSAGE = "Message"
    MESSAGE_EDITED = "MessageEdited"
    MESSAGE_DELETED = "MessageDeleted"
    AUTO_REPLY = "AutoReply"

@dataclass
class AulaThreadRecipient:
    """A sender or recipient of messages."""
    answer_directly_name: str
    full_name: str
    metadata: str
    role: str = ""
    """Their role in Aula: "employee", "guardian" or "child"; empty where Aula does not say."""
    institution_profile_id: int | None = None
    """The institution profile whose mailbox it is, where Aula says."""
    picture_url: str | None = None
    """Where their picture is, for a while: Aula's links expire; None where Aula tells of none."""

@dataclass
class AulaMessageText:
    """The text of a message."""
    html: str

class AulaAttachmentKind(StrEnum):
    """What is attached to a message."""
    FILE = "file"
    MEDIA = "media"
    """A picture or a video."""
    LINK = "link"
    """A link to a file elsewhere, such as OneDrive or Google Drive."""
    DOCUMENT = "document"
    """A document of Aula's own documents, opened in Aula alone."""


@dataclass
class AulaMessageAttachment:
    """What is attached to a message."""
    name: str
    kind: AulaAttachmentKind
    url: str | None
    """Where it opens, for a while, as Aula's links to files expire; None for a document, and
    for one Aula does not have available."""
    thumbnail_url: str | None = None
    """A small picture of a picture or a video."""
    media_type: AulaMediaType | AulaUnknown | None = None
    """What a medium is; None for anything else, and where Aula does not tell."""


@dataclass
class AulaMessage:
    """A message of a thread."""
    id: str
    message_type: AulaMessageType | AulaUnknown
    send_datetime: datetime
    can_reply_to_message: Optional[bool|None] = None
    has_attachments: Optional[bool|None] = None
    recipients: Optional[List[AulaThreadRecipient]|None] = None
    sender: Optional[AulaThreadRecipient|None] = None
    text: Optional[AulaMessageText|None] = None
    attachments: List[AulaMessageAttachment] = field(default_factory=lambda: list[AulaMessageAttachment]())

@dataclass
class AulaMessagePreview:
    """The newest message of a thread, as the list of threads shows it."""
    id: str
    send_datetime: datetime
    text: Optional[AulaMessageText|None] = None

@dataclass
class AulaThreadRegardingChild:
    """A child a thread is about."""
    display_name: str
    profile_id: int
    short_name: str

@dataclass
class AulaMessageThread:
    """A thread of messages."""
    extra_recipients_count: int
    id: int
    institution_code: str
    is_archived: bool
    is_thread_or_subscription_deleted: bool
    marked: bool
    muted: bool
    read: bool
    recipients: List[AulaThreadRecipient]
    regarding_children: List[AulaThreadRegardingChild]
    sensitive: bool
    started_datetime: datetime
    subject: str
    creator: Optional[AulaThreadRecipient|None] = None
    latest_message: Optional[AulaMessagePreview|None] = None
    last_read_message_id: str | None = None
    """The newest message the user has read, by the thread's own read mark; None where none."""
    subscription_id: int | None = None
    """The user's subscription to the thread, which its read mark belongs to; None where Aula
    sends none."""


@dataclass
class AulaMessageThreadPage:
    """A page of the user's threads, the newest first, and whether Aula has more after it."""
    threads: List[AulaMessageThread]
    more: bool
