"""Aula's notifications: a model for each kind Aula's own web app knows, under the area it is from.

Every field Aula may leave out, or send as null, is None where it does; a notification of an
event type or an area not known keeps the names Aula sent, with what every notification has.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, ClassVar


class NotificationEventType(StrEnum):
    """What happened, as a notification says; every type Aula's web app knows."""

    NEW_MESSAGE_PRIVATE_INBOX = "NewMessagePrivateInbox"
    NEW_MESSAGE_COMMON_INBOX = "NewMessageCommonInbox"
    NEW_SENSITIVE_MESSAGE_PRIVATE_INBOX = "NewSensitiveMessagePrivateInbox"
    NEW_SENSITIVE_MESSAGE_COMMON_INBOX = "NewSensitiveMessageCommonInbox"
    ADDED_TO_COMMON_INBOX = "AddedToCommonInbox"
    REMOVED_FROM_COMMON_INBOX = "RemovedFromCommonInbox"
    INVITED_TO_EVENT_NO_RESPONSE_REQUIRED = "InvitedToEventNoResponseRequired"
    INVITED_TO_EVENT_RESPONSE_REQUIRED = "InvitedToEventResponseRequired"
    EVENT_SUBSTITUTE_ADDED = "SubstituteAdded"
    EVENT_LESSON_NOTE_CHANGED = "LessonNoteChanged"
    INVITED_TO_REPEATING_EVENT = "InvitedToRepeatingEvent"
    EVENT_CHANGED_NO_RESPONSE_REQUIRED = "EventChangedNoResponseRequired"
    EVENT_CHANGED_RESPONSE_REQUIRED = "EventChangedResponseRequired"
    EVENT_CANCELLED_NO_REASON = "EventCancelledNoReason"
    INVITED_TO_PARENTAL_MEETING = "InvitedToParentalMeeting"
    INVITED_TO_SCHOOL_HOME_MEETING = "InvitedToSchoolHomeMeeting"
    INVITED_TO_PERFORMANCE_MEETING = "InvitedToPerformanceMeeting"
    GRANTED_RIGHTS_FOR_OTHER_CALENDAR = "GrantedRightsForOtherCalendar"
    REMOVED_RIGHTS_FOR_OTHERS_CALENDAR = "RemovedRightsForOthersCalendar"
    LOST_ROOM_BECAUSE_OF_EXTERNAL_SCHEDULING = "LostRoomBecauseOfExternalScheduling"
    SOMEONE_ELSE_RESPONDED_TO_EVENT = "SomeoneElseRespondedToEvent"
    SOMEONE_ELSE_REMOVED_YOUR_RESPONSE_TO_EVENT = "SomeoneElseRemovedYourResponseToEvent"
    POST_SHARED_WITH_ME = "PostSharedWithMe"
    POST_WAS_REMOVED_FROM_GROUP_BY_ADMIN = "PostWasRemovedFromGroupByAdmin"
    POST_WAS_DELETED = "PostWasDeleted"
    DASHBOARD_WAS_UPDATED = "DashboardWasUpdated"
    ALBUM_SHARED = "AlbumShared"
    NEW_MEDIA_IN_ALBUM = "NewMedia"
    MEDIA_ADDED_TO_ALBUM = "MediaAddedToAlbum"
    TAGGED_IN_MEDIA = "TaggedInMedia"
    NEW_COMMON_FILE = "NewCommonFile"
    UPDATED_SHARING_COMMON_FILE = "UpdatedSharingCommonFile"
    NEW_OR_UPDATED_COMMON_FILE = "NewOrUpdatedCommonFile"
    NEW_OR_UPDATED_SECURE_DOCUMENT = "NewOrUpdatedSecureDocument"
    VACATION_RESPONSE_REQUIRED = "VacationResponseRequired"
    VACATION_REQUEST_CANCELLED_NO_REASON = "VacationRequestCancelledNoReason"
    POST_WAS_REPORTED = "PostWasReported"
    MEDIA_WAS_REPORTED = "MediaWasReported"
    COMMENT_WAS_REPORTED = "CommentWasReported"
    EVENT_CANCELLED_BY_SOMEONE_ELSE = "EventCancelledBySomeoneElse"
    EVENT_CHANGED_BY_SOMEONE_ELSE = "EventChangedBySomeoneElse"
    WIDGET_NOTIFICATION = "WidgetNotification"
    INVITED_TO_EXCEPTION_EVENT = "InvitedToExceptionEvent"
    INVITED_TO_SINGLE_OCCURRENCE_OF_EVENT = "InvitedToSingleOccurrenceOfEvent"
    SINGLE_OCCURRENCE_EVENT_CANCELLED_NO_REASON = "SingleOccurrenceEventCancelledNoReason"
    INVITED_TO_SURVEY = "InvitedToSurvey"
    DELETION_RULES_INFO = "DeletionRulesInfo"
    RESOURCE_RESERVATION_DECLINED = "ResourceReservationDeclined"
    GENERAL_INFORMATION_SENT = "GeneralInformationSent"
    NEW_POST_COMMENT = "NewPostComment"
    FILE_SCAN_FAILED_POST = "FileScanFailedPost"
    FILE_SCAN_FAILED_EVENT = "FileScanFailedEvent"
    FILE_SCAN_FAILED_EVENT_OCCURRENCE_EXCEPTION = "FileScanFailedEventOccurrenceException"
    FILE_SCAN_FAILED_PRIVATE_INBOX_MESSAGE = "FileScanFailedPrivateInboxMessage"
    FILE_SCAN_FAILED_OTP_INBOX_MESSAGE = "FileScanFailedOtpInboxMessage"
    FILE_SCAN_FAILED_COMMON_INBOX_MESSAGE = "FileScanFailedCommonInboxMessage"
    FILE_SCAN_FAILED_INTERNAL_SECURE_DOCUMENT = "FileScanFailedInternalSecureDocument"
    FILE_SCAN_FAILED_EXTERNAL_SECURE_FILE = "FileScanFailedExternalSecureFile"
    FILE_SCAN_FAILED_ALBUM = "FileScanFailedAlbum"
    FILE_SCAN_FAILED_PROFILE_PICTURE = "FileScanFailedProfilePicture"
    FILE_SCAN_FAILED_COMMON_FILE = "FileScanFailedCommonFile"
    FAILED_ESDH_EXPORT = "FailedEsdhExport"
    CALENDAR_INVITED_TO_EVENT_RESPONSE_REQUIRED = "InvitedToEventResponseRequired"
    """Another name of INVITED_TO_EVENT_RESPONSE_REQUIRED."""
    MEDIA_NEW = "NewMedia"
    """Another name of NEW_MEDIA_IN_ALBUM."""
    MESSAGE_NEW_PRIVATE_INBOX = "NewMessagePrivateInbox"
    """Another name of NEW_MESSAGE_PRIVATE_INBOX."""
    POSTS_SHARED_WITH_ME = "PostSharedWithMe"
    """Another name of POST_SHARED_WITH_ME."""


class NotificationType(StrEnum):
    """How Aula shows a notification: as a badge on what it is about, or as an alert."""

    ALERT = "Alert"
    BADGE = "Badge"


class NotificationArea(StrEnum):
    """The area of Aula a notification comes from; every area Aula's web app knows."""

    ADMINISTRATION = "Administration"
    ALBUM = "Album"
    CALENDAR = "Calendar"
    DOCUMENTS = "Documents"
    FILE_SCANNING = "FileScanning"
    GALLERY = "Gallery"
    MESSAGES = "Messages"
    POSTS = "Posts"
    PRESENCE = "Presence"
    SCHEDULE = "Schedule"


class NotificationModule(StrEnum):
    """A part of Aula whose badge notifications Aula's portal clears at once ("Ryd notifikationer fra")."""

    MESSAGES = "messages"
    """Beskeder."""
    CALENDAR = "calendar"
    """Kalender."""
    OVERVIEW = "overview"
    """Overblik."""
    GALLERY = "gallery"
    """Galleri."""
    DOCUMENTS = "documents"
    """Dokumenter."""
    PRESENCE = "presence"
    """Komme/gå."""


MODULE_AREAS: Mapping[NotificationModule, tuple[NotificationArea, ...]] = {
    NotificationModule.MESSAGES: (NotificationArea.MESSAGES,),
    NotificationModule.CALENDAR: (NotificationArea.CALENDAR,),
    NotificationModule.OVERVIEW: (NotificationArea.POSTS, NotificationArea.FILE_SCANNING),
    NotificationModule.GALLERY: (NotificationArea.GALLERY,),
    NotificationModule.DOCUMENTS: (NotificationArea.DOCUMENTS,),
    NotificationModule.PRESENCE: (NotificationArea.PRESENCE,),
}
"""The areas whose notifications Aula's portal counts under each part of it."""


def _from(key: str, read: str) -> Any:
    """A field read from Aula's `key` - a path such as "content.html" - by the reader `read`; None by default."""
    return field(default=None, metadata={"aula": key, "read": read})


def _int(key: str) -> Any:
    return _from(key, "int")


def _str(key: str) -> Any:
    return _from(key, "str")


def _bool(key: str) -> Any:
    return _from(key, "bool")


def _time(key: str) -> Any:
    return _from(key, "datetime")


def _ints(key: str) -> Any:
    return _from(key, "ints")


def _bools(key: str) -> Any:
    return _from(key, "bools")


def twin_key(notification_id: str) -> str:
    """What a notification shares with its twin, Aula's same notification shown the other way:
    the first two ':'-separated parts of its id."""
    return ":".join(notification_id.split(":")[:2])


@dataclass(kw_only=True)
class AulaNotification:
    """What every notification has; all that is read of one of an area not known.

    The area, event type and type are the names Aula sent, known or not.
    """

    NOTIFICATION_AREA: ClassVar[NotificationArea | None] = None
    """The area this model is for; None for every area."""
    NOTIFICATION_EVENT_TYPE: ClassVar[NotificationEventType | None] = None
    """The event type this model is for; None for every event type of its area."""

    notification_id: str = field(metadata={"aula": "notificationId", "read": "id"})
    notification_area: str | None = _str("notificationArea")
    notification_event_type: str | None = _str("notificationEventType")
    notification_type: str | None = _str("notificationType")
    expires: datetime | None = _time("expires")
    triggered: datetime | None = _time("triggered")
    institution_code: str | None = _str("institutionCode")
    institution_profile_id: int | None = _int("institutionProfileId")
    """The profile the notification is for, which Aula takes with it to delete it."""
    related_child_institution_profile_id: int | None = _int("relatedChildInstitutionProfileId")
    related_child_name: str | None = _str("relatedChildName")

    @property
    def area(self) -> NotificationArea | None:
        """The area, where it is one known."""
        return _known(NotificationArea, self.notification_area)

    @property
    def event_type(self) -> NotificationEventType | None:
        """The event type, where it is one known."""
        return _known(NotificationEventType, self.notification_event_type)

    @property
    def twin_key(self) -> str:
        """What it shares with its twin, the same notification shown as a badge or as an alert."""
        return twin_key(self.notification_id)


def _known[E: StrEnum](kind: type[E], value: object) -> E | None:
    return next((member for member in kind if member == value), None)


# Areas.


@dataclass(kw_only=True)
class AulaAdministrationNotification(AulaNotification):
    """A notification to a group's administrators, such as of what was reported."""

    NOTIFICATION_AREA = NotificationArea.ADMINISTRATION
    shared_group_ids: list[int] | None = _ints("sharedGroupIds")
    """The groups what it is about is shared with."""


@dataclass(kw_only=True)
class AulaAlbumNotification(AulaNotification):
    """A notification of a picture or a video in an album."""

    NOTIFICATION_AREA = NotificationArea.ALBUM
    album_id: int | None = _int("albumId")
    media_id: int | None = _int("mediaId")
    related_institution: str | None = _str("relatedInstitution")


@dataclass(kw_only=True)
class AulaCalendarEventNotification(AulaNotification):
    """A notification of a calendar event, such as an invitation to answer."""

    NOTIFICATION_AREA = NotificationArea.CALENDAR
    event_id: int | None = _int("eventId")
    title: str | None = _str("title")
    start_datetime: datetime | None = _time("startTime")
    end_datetime: datetime | None = _time("endTime")
    is_all_day_event: bool | None = _bool("isAllDayEvent")
    occurrence_datetime: datetime | None = _time("occurrenceDateTime")
    """The occurrence of a repeating event it is about."""


@dataclass(kw_only=True)
class AulaDocumentNotification(AulaNotification):
    """A notification of a document or a common file."""

    NOTIFICATION_AREA = NotificationArea.DOCUMENTS
    document_id: int | None = _int("documentId")
    common_file_id: int | None = _int("commonFileId")


@dataclass(kw_only=True)
class AulaFileScanningNotification(AulaNotification):
    """A notification that Aula's scan refused a file put somewhere."""

    NOTIFICATION_AREA = NotificationArea.FILE_SCANNING


@dataclass(kw_only=True)
class AulaGalleryNotification(AulaNotification):
    """A notification of the gallery, such as of pictures added to an album."""

    NOTIFICATION_AREA = NotificationArea.GALLERY
    album_id: int | None = _int("albumId")
    media_ids: list[int] | None = _ints("mediaIds")
    related_institution: str | None = _str("relatedInstitution")


@dataclass(kw_only=True)
class AulaMessageNotification(AulaNotification):
    """A notification of the messages, such as of a new message."""

    NOTIFICATION_AREA = NotificationArea.MESSAGES
    thread_id: int | None = _int("threadId")
    folder_id: int | None = _int("folderId")
    common_inbox_id: int | None = _int("commonInboxId")
    """The common inbox it is about; None for the user's own."""
    message_text: str | None = _str("messageText")
    sender_name: str | None = _str("senderName")
    related_institution: str | None = _str("relatedInstitution")


@dataclass(kw_only=True)
class AulaPostNotification(AulaNotification):
    """A notification of a post."""

    NOTIFICATION_AREA = NotificationArea.POSTS
    post_id: int | None = _int("postId")
    title: str | None = _str("postTitle")
    group_id: int | None = _int("groupId")
    group_name: str | None = _str("groupName")


@dataclass(kw_only=True)
class AulaPresenceNotification(AulaNotification):
    """A notification about presence, such as a vacation request to answer."""

    NOTIFICATION_AREA = NotificationArea.PRESENCE
    start_datetime: datetime | None = _time("startDate")
    end_datetime: datetime | None = _time("endDate")
    is_presence_times_required: bool | None = _bool("isPresenceTimesRequired")
    message_text: str | None = _str("noteToGuardians")
    response_deadline: datetime | None = _time("responseDeadline")
    vacation_registration_response_id: int | None = _int("vacationRegistrationResponseId")
    vacation_request_name: str | None = _str("vacationRequestName")


@dataclass(kw_only=True)
class AulaScheduleNotification(AulaNotification):
    """A notification of a lesson of the schedule."""

    NOTIFICATION_AREA = NotificationArea.SCHEDULE
    event_id: int | None = _int("eventId")
    title: str | None = _str("title")
    start_datetime: datetime | None = _time("startTime")
    end_datetime: datetime | None = _time("endTime")
    occurrence_datetime: datetime | None = _time("occurrenceDateTime")
    notification_message: str | None = _str("notificationMessage")
    """Aula's own words of what changed."""


AREA_MODELS: Mapping[NotificationArea, type[AulaNotification]] = {
    model.NOTIFICATION_AREA: model
    for model in (
        AulaAdministrationNotification,
        AulaAlbumNotification,
        AulaCalendarEventNotification,
        AulaDocumentNotification,
        AulaFileScanningNotification,
        AulaGalleryNotification,
        AulaMessageNotification,
        AulaPostNotification,
        AulaPresenceNotification,
        AulaScheduleNotification,
    )
    if model.NOTIFICATION_AREA is not None
}
"""The model of each area, for a notification of an event type not known in it."""


# Messages.


@dataclass(kw_only=True)
class AulaNewMessagePrivateInboxNotification(AulaMessageNotification):
    """A new message in the user's own inbox."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_MESSAGE_PRIVATE_INBOX


@dataclass(kw_only=True)
class AulaNewMessageCommonInboxNotification(AulaMessageNotification):
    """A new message in a common inbox the user shares."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_MESSAGE_COMMON_INBOX


@dataclass(kw_only=True)
class AulaNewSensitiveMessagePrivateInboxNotification(AulaMessageNotification):
    """A new message marked sensitive in the user's own inbox."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_SENSITIVE_MESSAGE_PRIVATE_INBOX


@dataclass(kw_only=True)
class AulaNewSensitiveMessageCommonInboxNotification(AulaMessageNotification):
    """A new message marked sensitive in a common inbox the user shares."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_SENSITIVE_MESSAGE_COMMON_INBOX


@dataclass(kw_only=True)
class AulaAddedToCommonInboxNotification(AulaMessageNotification):
    """The user was given a common inbox."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.ADDED_TO_COMMON_INBOX
    common_inbox_name: str | None = _str("commonInboxName")


@dataclass(kw_only=True)
class AulaRemovedFromCommonInboxNotification(AulaMessageNotification):
    """The user no longer shares a common inbox."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.REMOVED_FROM_COMMON_INBOX
    common_inbox_name: str | None = _str("commonInboxName")


# Calendar.


@dataclass(kw_only=True)
class AulaInvitedToEventNoResponseRequiredNotification(AulaCalendarEventNotification):
    """An invitation to an event that asks no answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_EVENT_NO_RESPONSE_REQUIRED


@dataclass(kw_only=True)
class AulaInvitedToEventResponseRequiredNotification(AulaCalendarEventNotification):
    """An invitation to an event that asks an answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_EVENT_RESPONSE_REQUIRED
    original_end_datetime: datetime | None = _time("originalEventEndTime")


@dataclass(kw_only=True)
class AulaInvitedToRepeatingEventNotification(AulaCalendarEventNotification):
    """An invitation to a repeating event, which asks an answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_REPEATING_EVENT
    original_end_datetime: datetime | None = _time("originalEventEndTime")
    repeating_type: str | None = _str("repeatingType")
    """How it repeats, such as weekly, daily or monthly."""
    weekday_mask: list[bool] | None = _bools("weekdayMask")
    """The days of the week it repeats on, as Aula marks them."""
    day_in_month: int | None = _int("dayInMonth")
    daily_interval: int | None = _int("dailyInterval")


@dataclass(kw_only=True)
class AulaEventChangedNoResponseRequiredNotification(AulaCalendarEventNotification):
    """An event was changed, and asks no new answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CHANGED_NO_RESPONSE_REQUIRED


@dataclass(kw_only=True)
class AulaEventChangedResponseRequiredNotification(AulaCalendarEventNotification):
    """An event was changed, and asks a new answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CHANGED_RESPONSE_REQUIRED
    original_end_datetime: datetime | None = _time("originalEventEndTime")


@dataclass(kw_only=True)
class AulaEventCancelledNoReasonNotification(AulaCalendarEventNotification):
    """An event was cancelled."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CANCELLED_NO_REASON
    cancelled_by: str | None = _str("cancelledBy")


@dataclass(kw_only=True)
class AulaInvitedToParentalMeetingNotification(AulaCalendarEventNotification):
    """An invitation to a parental meeting."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_PARENTAL_MEETING


@dataclass(kw_only=True)
class AulaInvitedToSchoolHomeMeetingNotification(AulaCalendarEventNotification):
    """An invitation to a school-home meeting."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_SCHOOL_HOME_MEETING


@dataclass(kw_only=True)
class AulaInvitedToPerformanceMeetingNotification(AulaCalendarEventNotification):
    """An invitation to a performance meeting."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_PERFORMANCE_MEETING


@dataclass(kw_only=True)
class AulaGrantedRightsForOtherCalendarNotification(AulaCalendarEventNotification):
    """The user was given rights to another person's calendar."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.GRANTED_RIGHTS_FOR_OTHER_CALENDAR
    other_calendar_person_name: str | None = _str("otherCalendarPersonName")


@dataclass(kw_only=True)
class AulaRemovedRightsForOthersCalendarNotification(AulaCalendarEventNotification):
    """The user lost rights to another person's calendar."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.REMOVED_RIGHTS_FOR_OTHERS_CALENDAR
    other_calendar_person_name: str | None = _str("otherCalendarPersonName")


@dataclass(kw_only=True)
class AulaLostRoomBecauseOfExternalSchedulingNotification(AulaCalendarEventNotification):
    """An event lost its room to a booking from outside Aula."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.LOST_ROOM_BECAUSE_OF_EXTERNAL_SCHEDULING
    room_name: str | None = _str("roomName")


@dataclass(kw_only=True)
class AulaSomeoneElseRespondedToEventNotification(AulaCalendarEventNotification):
    """Someone else answered an event on the user's behalf."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.SOMEONE_ELSE_RESPONDED_TO_EVENT
    responder_name: str | None = _str("responderName")


@dataclass(kw_only=True)
class AulaSomeoneElseRemovedYourResponseToEventNotification(AulaCalendarEventNotification):
    """Someone else took back the user's answer to an event."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.SOMEONE_ELSE_REMOVED_YOUR_RESPONSE_TO_EVENT
    responder_name: str | None = _str("responderName")


@dataclass(kw_only=True)
class AulaEventCancelledBySomeoneElseNotification(AulaCalendarEventNotification):
    """Someone else cancelled an event."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CANCELLED_BY_SOMEONE_ELSE
    cancelled_by: str | None = _str("cancelledBy")


@dataclass(kw_only=True)
class AulaEventChangedBySomeoneElseNotification(AulaCalendarEventNotification):
    """Someone else changed an event."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CHANGED_BY_SOMEONE_ELSE
    updated_by: str | None = _str("updatedBy")


@dataclass(kw_only=True)
class AulaInvitedToExceptionEventNotification(AulaCalendarEventNotification):
    """An invitation to an occurrence of a repeating event that differs from the others."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_EXCEPTION_EVENT
    original_end_datetime: datetime | None = _time("originalEventEndTime")


@dataclass(kw_only=True)
class AulaInvitedToSingleOccurrenceOfEventNotification(AulaCalendarEventNotification):
    """An invitation to one occurrence of a repeating event."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_SINGLE_OCCURRENCE_OF_EVENT
    original_end_datetime: datetime | None = _time("originalEventEndTime")


@dataclass(kw_only=True)
class AulaSingleOccurrenceEventCancelledNoReasonNotification(AulaCalendarEventNotification):
    """One occurrence of a repeating event was cancelled."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.SINGLE_OCCURRENCE_EVENT_CANCELLED_NO_REASON
    cancelled_by: str | None = _str("cancelledBy")


@dataclass(kw_only=True)
class AulaResourceReservationDeclinedNotification(AulaCalendarEventNotification):
    """A booking of a resource, such as a room, for an event was declined."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.RESOURCE_RESERVATION_DECLINED
    resource_name: str | None = _str("resourceName")
    occurrence_date: datetime | None = _time("occurrenceDate")


# Schedule.


@dataclass(kw_only=True)
class AulaSubstituteAddedNotification(AulaScheduleNotification):
    """A lesson has a substitute teacher."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_SUBSTITUTE_ADDED


@dataclass(kw_only=True)
class AulaLessonNoteChangedNotification(AulaScheduleNotification):
    """A lesson's note was changed."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_LESSON_NOTE_CHANGED


# Posts.


@dataclass(kw_only=True)
class AulaPostSharedWithMeNotification(AulaPostNotification):
    """A post was shared with the user."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.POST_SHARED_WITH_ME


@dataclass(kw_only=True)
class AulaPostWasRemovedFromGroupByAdminNotification(AulaPostNotification):
    """An administrator took a post off a group."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.POST_WAS_REMOVED_FROM_GROUP_BY_ADMIN


@dataclass(kw_only=True)
class AulaPostWasDeletedNotification(AulaPostNotification):
    """A post was deleted."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.POST_WAS_DELETED


@dataclass(kw_only=True)
class AulaNewPostCommentNotification(AulaPostNotification):
    """A new comment on a post."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_POST_COMMENT
    comment_id: int | None = _int("commentId")


# Gallery and albums.


@dataclass(kw_only=True)
class AulaAlbumSharedNotification(AulaGalleryNotification):
    """An album was shared with the user."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.ALBUM_SHARED
    album_name: str | None = _str("albumName")


@dataclass(kw_only=True)
class AulaMediaAddedToAlbumNotification(AulaGalleryNotification):
    """Pictures or videos were added to an album."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.MEDIA_ADDED_TO_ALBUM


_TAGGED_MEDIA = re.compile(r"\d+")


@dataclass(kw_only=True)
class AulaTaggedInMediaNotification(AulaGalleryNotification):
    """The user, or a child of theirs, was tagged in a picture or a video."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.TAGGED_IN_MEDIA

    @property
    def tagged_media_id(self) -> int | None:
        """The picture or video, which Aula names only in the notification's id: after the
        first '-' of its second ':'-separated part; None where it names none."""
        return tagged_media_id(self.notification_id)


def tagged_media_id(notification_id: str) -> int | None:
    """The picture or video a notification's id names after the first '-' of its second
    ':'-separated part, as Aula's portal reads a TaggedInMedia notification's; None for none."""
    parts = notification_id.split(":")
    pieces = parts[1].split("-") if len(parts) > 1 else []
    found = _TAGGED_MEDIA.match(pieces[1]) if len(pieces) > 1 else None
    return int(found.group()) if found else None


@dataclass(kw_only=True)
class AulaNewMediaNotification(AulaAlbumNotification):
    """A new picture or video in an album."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_MEDIA_IN_ALBUM


# Documents.


@dataclass(kw_only=True)
class AulaNewCommonFileNotification(AulaDocumentNotification):
    """A new common file."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_COMMON_FILE


@dataclass(kw_only=True)
class AulaUpdatedSharingCommonFileNotification(AulaDocumentNotification):
    """A common file is shared otherwise."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.UPDATED_SHARING_COMMON_FILE


@dataclass(kw_only=True)
class AulaNewOrUpdatedCommonFileNotification(AulaDocumentNotification):
    """A common file is new or was changed."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_OR_UPDATED_COMMON_FILE


@dataclass(kw_only=True)
class AulaNewOrUpdatedSecureDocumentNotification(AulaDocumentNotification):
    """A secure document is new or was changed."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_OR_UPDATED_SECURE_DOCUMENT


# Presence.


@dataclass(kw_only=True)
class AulaVacationResponseRequiredNotification(AulaPresenceNotification):
    """A vacation request asks the guardian whether the child comes."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.VACATION_RESPONSE_REQUIRED


@dataclass(kw_only=True)
class AulaVacationRequestCancelledNoReasonNotification(AulaPresenceNotification):
    """A vacation request was deleted."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.VACATION_REQUEST_CANCELLED_NO_REASON
    title: str | None = _str("title")


# Administration.


@dataclass(kw_only=True)
class AulaPostWasReportedNotification(AulaAdministrationNotification):
    """A post was reported."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.POST_WAS_REPORTED
    post_id: int | None = _int("postId")


@dataclass(kw_only=True)
class AulaMediaWasReportedNotification(AulaAdministrationNotification):
    """A picture or a video was reported."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.MEDIA_WAS_REPORTED
    media_id: int | None = _int("mediaId")


@dataclass(kw_only=True)
class AulaCommentWasReportedNotification(AulaAdministrationNotification):
    """A comment was reported."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.COMMENT_WAS_REPORTED
    comment_id: int | None = _int("commentId")


# File scanning.


@dataclass(kw_only=True)
class AulaFileScanFailedPostNotification(AulaFileScanningNotification):
    """A file put on a post was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_POST
    post_id: int | None = _int("postId")


@dataclass(kw_only=True)
class AulaFileScanFailedEventNotification(AulaFileScanningNotification):
    """A file put on an event was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_EVENT
    event_id: int | None = _int("eventId")


@dataclass(kw_only=True)
class AulaFileScanFailedEventOccurrenceExceptionNotification(AulaFileScanningNotification):
    """A file put on an occurrence of a repeating event was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_EVENT_OCCURRENCE_EXCEPTION
    event_id: int | None = _int("eventId")
    occurrence_datetime: datetime | None = _time("occurrenceDateTime")


@dataclass(kw_only=True)
class AulaFileScanFailedPrivateInboxMessageNotification(AulaFileScanningNotification):
    """A file put on a message in the user's own inbox was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_PRIVATE_INBOX_MESSAGE
    thread_id: int | None = _int("threadId")


@dataclass(kw_only=True)
class AulaFileScanFailedOtpInboxMessageNotification(AulaFileScanningNotification):
    """A file put on a message in a group home's inbox was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_OTP_INBOX_MESSAGE


@dataclass(kw_only=True)
class AulaFileScanFailedCommonInboxMessageNotification(AulaFileScanningNotification):
    """A file put on a message in a common inbox was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_COMMON_INBOX_MESSAGE
    thread_id: int | None = _int("threadId")
    common_inbox_id: int | None = _int("commonInboxId")


@dataclass(kw_only=True)
class AulaFileScanFailedInternalSecureDocumentNotification(AulaFileScanningNotification):
    """A file put on a secure document was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_INTERNAL_SECURE_DOCUMENT
    document_id: int | None = _int("documentId")


@dataclass(kw_only=True)
class AulaFileScanFailedExternalSecureFileNotification(AulaFileScanningNotification):
    """A secure file put in Aula was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_EXTERNAL_SECURE_FILE
    document_id: int | None = _int("documentId")


@dataclass(kw_only=True)
class AulaFileScanFailedAlbumNotification(AulaFileScanningNotification):
    """A file put in an album was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_ALBUM
    album_id: int | None = _int("albumId")


@dataclass(kw_only=True)
class AulaFileScanFailedProfilePictureNotification(AulaFileScanningNotification):
    """A profile picture was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_PROFILE_PICTURE
    profile_picture_institution_profile_id: int | None = _int("profilePictureInstitutionProfileId")


@dataclass(kw_only=True)
class AulaFileScanFailedCommonFileNotification(AulaFileScanningNotification):
    """A common file was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_COMMON_FILE
    common_file_id: int | None = _int("commonFileId")


# Event types Aula's web app ties to no area.


@dataclass(kw_only=True)
class AulaDashboardWasUpdatedNotification(AulaNotification):
    """A dashboard was changed."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.DASHBOARD_WAS_UPDATED


@dataclass(kw_only=True)
class AulaWidgetNotification(AulaNotification):
    """A notification a widget, a service of its own in Aula, gave."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.WIDGET_NOTIFICATION
    widget_id: str | None = _str("widgetId")
    widget_notification_id: str | None = _str("widgetNotificationId")
    """The widget's own id of it."""
    notification_message: str | None = _str("notificationMessage")


@dataclass(kw_only=True)
class AulaInvitedToSurveyNotification(AulaNotification):
    """An invitation to answer a survey."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_SURVEY
    title: str | None = _str("title")
    content_html: str | None = _str("content.html")
    url: str | None = _str("url")
    """Where the survey is answered."""


@dataclass(kw_only=True)
class AulaDeletionRulesInfoNotification(AulaNotification):
    """Aula tells when it deletes what."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.DELETION_RULES_INFO
    message: str | None = _str("message")


@dataclass(kw_only=True)
class AulaGeneralInformationSentNotification(AulaNotification):
    """General information sent to the users."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.GENERAL_INFORMATION_SENT
    title: str | None = _str("title")
    content_html: str | None = _str("content.html")


@dataclass(kw_only=True)
class AulaFailedEsdhExportNotification(AulaNotification):
    """An export to a records system (ESDH) failed."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FAILED_ESDH_EXPORT


def _kinds(model: type[AulaNotification]) -> Iterable[type[AulaNotification]]:
    for kind in model.__subclasses__():
        yield kind
        yield from _kinds(kind)


NOTIFICATION_MODELS: Mapping[NotificationEventType, type[AulaNotification]] = {
    kind.NOTIFICATION_EVENT_TYPE: kind for kind in _kinds(AulaNotification) if kind.NOTIFICATION_EVENT_TYPE is not None
}
"""The model of each event type."""


def notification_model(area: object, event_type: object) -> type[AulaNotification]:
    """The model a notification of `area` and `event_type`, as Aula names them, is read into.

    It is the event type's where the type is known and it comes from the type's own area, or
    the type has none; else its area's, where the area is known; else the one every
    notification has.
    """
    known_type = _known(NotificationEventType, event_type)
    kind = None if known_type is None else NOTIFICATION_MODELS[known_type]
    if kind is not None and kind.NOTIFICATION_AREA in (None, area):
        return kind
    known_area = _known(NotificationArea, area)
    return AulaNotification if known_area is None else AREA_MODELS[known_area]


def shown_media_id(notification: AulaNotification) -> int | None:
    """The picture or video a notification is about, as Aula's portal tells it to know which are new."""
    if notification.notification_event_type == NotificationEventType.TAGGED_IN_MEDIA:
        return tagged_media_id(notification.notification_id)
    return notification.media_id if isinstance(notification, AulaAlbumNotification) else None


def opened_album(notifications: Iterable[AulaNotification], album_id: int) -> list[AulaNotification]:
    """The notifications opening the album `album_id` deletes in Aula's portal: those that it was
    shared or had pictures added."""
    types = (NotificationEventType.ALBUM_SHARED, NotificationEventType.MEDIA_ADDED_TO_ALBUM)
    return [
        found for found in notifications
        if found.notification_event_type in types and isinstance(found, AulaAlbumNotification | AulaGalleryNotification) and found.album_id == album_id
    ]


def shown_media(notifications: Iterable[AulaNotification], media_ids: Iterable[int]) -> list[AulaNotification]:
    """The badges showing the pictures and videos `media_ids` deletes in Aula's portal: those of
    each new and of each the user is tagged in."""
    shown = set(media_ids)
    types = (NotificationEventType.NEW_MEDIA_IN_ALBUM, NotificationEventType.TAGGED_IN_MEDIA)
    return [
        found for found in notifications
        if found.notification_event_type in types and found.notification_type == NotificationType.BADGE and shown_media_id(found) in shown
    ]


AULA_NOTIFICATION_TYPES = AulaNotification
"""Any notification; each is an `AulaNotification`."""

AulaNotificationBase = AulaNotification
"""Another name of AulaNotification."""
