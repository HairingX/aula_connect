"""Reading Aula's message threads and messages into the models."""

from typing import List

from ..responses.get_messages_for_thread_response import *
from ..responses.get_message_threads_response import *
from ..utils.list_utils import list_without_none

from .aula_message_thread_models import AulaAttachmentKind, AulaMessage, AulaMessageAttachment, AulaMessagePreview, AulaMessageText, AulaMessageThread, AulaThreadRecipient, AulaThreadRegardingChild
from .aula_open_enums import MESSAGE_MEDIA_TYPE, MESSAGE_TYPE
from .aula_parser import AulaParser

class AulaMessageThreadParser(AulaParser):

    """Reads Aula's message threads and messages."""
    @staticmethod
    def parse_message_contact(data: AulaThreadRecipientData | None) -> AulaThreadRecipient :
        """A sender or recipient; raises ValueError for no data."""
        if not data: raise ValueError()
        owner = data.get("mailBoxOwner") or {}
        result = AulaThreadRecipient(
            answer_directly_name = AulaMessageThreadParser._parse_str(data.get("answerDirectlyName")),
            full_name = AulaMessageThreadParser._parse_str(data.get("fullName")),
            metadata = AulaMessageThreadParser._parse_str(data.get("metadata")),
            role = AulaMessageThreadParser._parse_str(owner.get("portalRole") or ""),
            institution_profile_id = AulaMessageThreadParser._parse_nullable_int(owner.get("id")),
            picture_url = AulaMessageThreadParser._parse_picture_url(data.get("profilePicture")),
        )
        return result

    @staticmethod
    def parse_message_contacts(data: List[AulaThreadRecipientData] | None) -> List[AulaThreadRecipient]:
        """The senders or recipients."""
        if data is None: return []
        return list_without_none(map(AulaMessageThreadParser.parse_message_contact, data))

    @staticmethod
    def parse_message_thread_regarding_child(data: AulaThreadChildData | None) -> AulaThreadRegardingChild:
        """A child a thread is about; raises ValueError for no data."""
        if not data: raise ValueError()
        result = AulaThreadRegardingChild(
            display_name = AulaMessageThreadParser._parse_str(data.get("displayName")),
            profile_id = AulaMessageThreadParser._parse_int(data.get("profileId")),
            short_name = AulaMessageThreadParser._parse_str(data.get("shortName")),
        )
        return result

    @staticmethod
    def parse_message_thread_regarding_children(data: List[AulaThreadChildData] | None) -> List[AulaThreadRegardingChild]:
        """The children a thread is about."""
        if data is None: return []
        return list_without_none(map(AulaMessageThreadParser.parse_message_thread_regarding_child, data))

    @staticmethod
    def parse_message_text(data: AulaMessageTextData | None) -> AulaMessageText | None:
        """The text of a message, None for no data."""
        if not data: return None
        result = AulaMessageText(
            html = AulaMessageThreadParser._parse_str(data.get("html")),
        )
        return result

    @staticmethod
    def parse_message(data: AulaMessageData | None) -> AulaMessage | None:
        """A message; None for one of Aula's own with no sender, such as a recipient removed or a
        message deleted; raises ValueError for no data."""
        if not data: raise ValueError()
        if not data.get("sender"): return None
        result = AulaMessage(
            can_reply_to_message = AulaMessageThreadParser._parse_nullable_bool(data.get("canReplyToMessage")),
            has_attachments = AulaMessageThreadParser._parse_nullable_bool(data.get("hasAttachments")),
            id = AulaMessageThreadParser._parse_str(data.get("id")),
            message_type = MESSAGE_TYPE.read(data.get("messageType")),
            send_datetime = AulaMessageThreadParser._parse_datetime(data.get("sendDateTime"), fix_timezone=False),
            sender = AulaMessageThreadParser.parse_message_contact(data.get("sender")),
            text = AulaMessageThreadParser.parse_message_text(data.get("text")),
            attachments = list_without_none(map(AulaMessageThreadParser.parse_attachment, data.get("attachments") or [])),
        )
        return result

    @staticmethod
    def parse_attachment(data: AulaMessageAttachmentData) -> AulaMessageAttachment | None:
        """What is attached to a message, with where it opens only while Aula has it available,
        as Aula's web app opens it; None for a document deleted, or one of no kind known."""
        parse = AulaMessageThreadParser
        available = data.get("status") == "available"
        media, file, link, document = data.get("media"), data.get("file"), data.get("link"), data.get("document")
        if media:
            kind, url = AulaAttachmentKind.MEDIA, (media.get("file") or {}).get("url")
        elif file:
            kind, url = AulaAttachmentKind.FILE, file.get("url")
        elif link:
            kind, url = AulaAttachmentKind.LINK, link.get("url")
        elif document is not None and document.get("isDeleted") is not True:
            kind, url = AulaAttachmentKind.DOCUMENT, None
        else:
            return None
        return AulaMessageAttachment(
            name=parse._parse_str(data.get("name") or (file or (media or {}).get("file") or {}).get("name")),
            kind=kind,
            url=(url or None) if available else None,
            thumbnail_url=(media.get("largeThumbnailUrl") or media.get("thumbnailUrl") or None) if media else None,
            media_type=MESSAGE_MEDIA_TYPE.read_nullable(media.get("mediaType")) if media else None,
        )

    @staticmethod
    def parse_message_preview(data: AulaThreadLatestMessageData | None) -> AulaMessagePreview | None:
        """The newest message of a thread; raises ValueError for no data."""
        if not data: raise ValueError()
        result = AulaMessagePreview(
            id = AulaMessageThreadParser._parse_str(data.get("id")),
            send_datetime = AulaMessageThreadParser._parse_datetime(data.get("sendDateTime"), fix_timezone=False),
            text = AulaMessageThreadParser.parse_message_text(data.get("text")),
        )
        return result

    @staticmethod
    def parse_messages(data: List[AulaMessageData] | None) -> List[AulaMessage]:
        """The messages."""
        if data is None: return []
        return list_without_none(map(AulaMessageThreadParser.parse_message, data))

    @staticmethod
    def parse_messages_response(data: AulaGetMessagesForThreadResponse | None) -> List[AulaMessage]:
        """The messages of Aula's answer to messaging.getMessagesForThread."""
        if data is None: return []
        return AulaMessageThreadParser.parse_messages(data["data"]["messages"])

    @staticmethod
    def parse_message_thread(data: AulaThreadData | None) -> AulaMessageThread | None:
        """A thread, None for no data."""
        if not data: return None
        result = AulaMessageThread(
            creator = AulaMessageThreadParser.parse_message_contact(data.get("creator")),
            extra_recipients_count = AulaMessageThreadParser._parse_int(data.get("extraRecipientsCount", 0)),
            id = AulaMessageThreadParser._parse_int(data.get("id", 0)),
            institution_code = AulaMessageThreadParser._parse_str(data.get("institutionCode")),
            is_archived = data.get("isArchived") == True,
            is_thread_or_subscription_deleted = data.get("isThreadOrSubscriptionDeleted") == True,
            latest_message = AulaMessageThreadParser.parse_message_preview(data.get("latestMessage")),
            last_read_message_id = str(data.get("lastReadMessageId") or "") or None,
            subscription_id = subscription if isinstance(subscription := data.get("subscriptionId"), int) else None,
            marked = data.get("marked") == True,
            muted = data.get("muted") == True,
            read = data.get("read") == True,
            recipients = AulaMessageThreadParser.parse_message_contacts(data.get("recipients")),
            regarding_children = AulaMessageThreadParser.parse_message_thread_regarding_children(data.get("regardingChildren")),
            sensitive = data.get("sensitive") == True,
            started_datetime = AulaMessageThreadParser._parse_datetime(data.get("startedTime"), fix_timezone=False),
            subject = AulaMessageThreadParser._parse_str(data.get("subject")),
        )
        return result

    @staticmethod
    def parse_message_threads(data: List[AulaThreadData] | None) -> List[AulaMessageThread]:
        """The threads, leaving out those with no data."""
        if data is None: return []
        return list_without_none(map(AulaMessageThreadParser.parse_message_thread, data))

    @staticmethod
    def parse_message_threads_response(data: AulaGetMessageThreadsResponse | None) -> List[AulaMessageThread]:
        """The threads of Aula's answer to messaging.getThreads."""
        if data is None: return []
        return AulaMessageThreadParser.parse_message_threads(data["data"]["threads"])