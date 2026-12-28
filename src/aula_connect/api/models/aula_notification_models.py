"""Aula's notifications: a model for each event type Aula's own web app knows, and one for each area.

A model has only the fields Aula was seen to send of its kind, or its web app reads of it. Every
field is None where Aula leaves it out, or sends null or a value of another kind; a notification
of an event type and an area not known keeps them as unknown, with what every notification has.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, fields
from datetime import datetime
from enum import StrEnum
from typing import Any, ClassVar

from ..unknown import AulaUnknown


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
    """A part of Aula whose badge notifications Aula's portal clears at once ("clear notifications from")."""

    MESSAGES = "messages"
    """Messages."""
    CALENDAR = "calendar"
    """Calendar."""
    OVERVIEW = "overview"
    """Overview: the posts and the scanned files."""
    GALLERY = "gallery"
    """Gallery."""
    DOCUMENTS = "documents"
    """Documents."""
    PRESENCE = "presence"
    """Presence: coming and going."""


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


def _enum(key: str) -> Any:
    return _from(key, "enum")


def twin_key(notification_id: str) -> str:
    """What a notification shares with its twin, Aula's same notification shown the other way:
    the first two ':'-separated parts of its id."""
    return ":".join(notification_id.split(":")[:2])


@dataclass(kw_only=True)
class AulaNotification:
    """What every notification has; all that is read of one of an event type and an area not known.

    The area, the event type and the type are unknown where Aula names one not known.
    """

    NOTIFICATION_AREA: ClassVar[NotificationArea | None] = None
    """The area this model is for; None where Aula's web app ties it to none."""
    NOTIFICATION_EVENT_TYPE: ClassVar[NotificationEventType | None] = None
    """The event type this model is for; None for every event type not known."""

    notification_id: str = field(metadata={"aula": "notificationId", "read": "id"})
    notification_area: NotificationArea | AulaUnknown | None = _enum("notificationArea")
    notification_event_type: NotificationEventType | AulaUnknown | None = _enum("notificationEventType")
    notification_type: NotificationType | AulaUnknown | None = _enum("notificationType")
    expires: datetime | None = _time("expires")
    triggered: datetime | None = _time("triggered")
    institution_code: str | None = _str("institutionCode")
    institution_profile_id: int | None = _int("institutionProfileId")
    """The profile the notification is for, which Aula takes with it to delete it."""
    related_child_institution_profile_id: int | None = _int("relatedChildInstitutionProfileId")

    @property
    def area(self) -> NotificationArea | AulaUnknown | None:
        """The area; None where Aula sent none."""
        return self.notification_area

    @property
    def event_type(self) -> NotificationEventType | AulaUnknown | None:
        """The event type; None where Aula sent none."""
        return self.notification_event_type

    @property
    def twin_key(self) -> str:
        """What it shares with its twin, the same notification shown as a badge or as an alert."""
        return twin_key(self.notification_id)


def _known[E: StrEnum](kind: type[E], value: object) -> E | None:
    return next((member for member in kind if member == value), None)


# Areas, for a notification of an event type not known.


@dataclass(kw_only=True)
class AulaAdministrationNotification(AulaNotification):
    """A notification to a group's administrators, such as of what was reported."""

    NOTIFICATION_AREA = NotificationArea.ADMINISTRATION
    post_id: int | None = _int("postId")
    comment_id: int | None = _int("commentId")
    media_id: int | None = _int("mediaId")


@dataclass(kw_only=True)
class AulaAlbumNotification(AulaNotification):
    """A notification of a picture or a video in an album."""

    NOTIFICATION_AREA = NotificationArea.ALBUM
    album_id: int | None = _int("albumId")
    media_id: int | None = _int("mediaId")
    related_child_name: str | None = _str("relatedChildName")


@dataclass(kw_only=True)
class AulaCalendarEventNotification(AulaNotification):
    """A notification of the calendar."""

    NOTIFICATION_AREA = NotificationArea.CALENDAR


@dataclass(kw_only=True)
class AulaDocumentNotification(AulaNotification):
    """A notification of a document or a common file."""

    NOTIFICATION_AREA = NotificationArea.DOCUMENTS
    common_file_id: int | None = _int("commonFileId")


@dataclass(kw_only=True)
class AulaFileScanningNotification(AulaNotification):
    """A notification that Aula's scan refused a file."""

    NOTIFICATION_AREA = NotificationArea.FILE_SCANNING


@dataclass(kw_only=True)
class AulaGalleryNotification(AulaNotification):
    """A notification of the gallery, such as of pictures added to an album."""

    NOTIFICATION_AREA = NotificationArea.GALLERY
    album_id: int | None = _int("albumId")
    album_name: str | None = _str("albumName")
    media_ids: list[int] | None = _ints("mediaIds")
    related_child_name: str | None = _str("relatedChildName")


@dataclass(kw_only=True)
class AulaMessageNotification(AulaNotification):
    """A notification of the messages, such as of a new message."""

    NOTIFICATION_AREA = NotificationArea.MESSAGES
    thread_id: int | None = _int("threadId")
    folder_id: int | None = _int("folderId")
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
    """A notification about presence."""

    NOTIFICATION_AREA = NotificationArea.PRESENCE


@dataclass(kw_only=True)
class AulaScheduleNotification(AulaNotification):
    """A notification of the schedule."""

    NOTIFICATION_AREA = NotificationArea.SCHEDULE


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
"""The model of each area, for a notification of an event type not known."""


# Fields Aula's web app reads alike of several event types.


@dataclass(kw_only=True)
class _Titled(AulaNotification):
    title: str | None = _str("title")


@dataclass(kw_only=True)
class _Event(_Titled):
    event_id: int | None = _int("eventId")
    start_datetime: datetime | None = _time("startTime")
    end_datetime: datetime | None = _time("endTime")
    occurrence_datetime: datetime | None = _time("occurrenceDateTime")
    """The occurrence of a repeating event it is about."""


@dataclass(kw_only=True)
class _Invitation(_Event):
    is_all_day_event: bool | None = _bool("isAllDayEvent")
    original_end_datetime: datetime | None = _time("originalEventEndTime")


@dataclass(kw_only=True)
class _Cancelled(_Titled):
    start_datetime: datetime | None = _time("startTime")
    cancelled_by: str | None = _str("cancelledBy")


@dataclass(kw_only=True)
class _Responder(_Titled):
    event_id: int | None = _int("eventId")
    occurrence_datetime: datetime | None = _time("occurrenceDateTime")
    responder_name: str | None = _str("responderName")


@dataclass(kw_only=True)
class _Lesson(_Titled):
    event_id: int | None = _int("eventId")
    occurrence_datetime: datetime | None = _time("occurrenceDateTime")
    notification_message: str | None = _str("notificationMessage")
    """Aula's own words of what changed."""


@dataclass(kw_only=True)
class _OtherCalendar(_Titled):
    other_calendar_person_name: str | None = _str("otherCalendarPersonName")


@dataclass(kw_only=True)
class _CommonInbox(_Titled):
    common_inbox_id: int | None = _int("commonInboxId")
    common_inbox_name: str | None = _str("commonInboxName")


@dataclass(kw_only=True)
class _Reported(AulaNotification):
    shared_group_ids: list[int] | None = _ints("sharedGroupIds")
    """The groups what was reported is shared with."""


# Event types Aula's answers or web app tie to an area.


@dataclass(kw_only=True)
class AulaNewMessagePrivateInboxNotification(AulaMessageNotification):
    """A new message in the user's own inbox."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_MESSAGE_PRIVATE_INBOX


@dataclass(kw_only=True)
class AulaPostSharedWithMeNotification(AulaPostNotification):
    """A post was shared with the user."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.POST_SHARED_WITH_ME


@dataclass(kw_only=True)
class AulaNewPostCommentNotification(AulaPostNotification):
    """A new comment on a post."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_POST_COMMENT
    comment_id: int | None = _int("commentId")


@dataclass(kw_only=True)
class AulaNewMediaNotification(AulaAlbumNotification):
    """A new picture or video in an album."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_MEDIA_IN_ALBUM


@dataclass(kw_only=True)
class AulaMediaAddedToAlbumNotification(AulaGalleryNotification):
    """Pictures or videos were added to an album."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.MEDIA_ADDED_TO_ALBUM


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
    document_id: int | None = _int("documentId")


# Event types tied to no area.


@dataclass(kw_only=True)
class AulaNewMessageCommonInboxNotification(AulaNotification):
    """A new message in a common inbox the user shares."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_MESSAGE_COMMON_INBOX


@dataclass(kw_only=True)
class AulaNewSensitiveMessagePrivateInboxNotification(AulaNotification):
    """A new message marked sensitive in the user's own inbox."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_SENSITIVE_MESSAGE_PRIVATE_INBOX


@dataclass(kw_only=True)
class AulaNewSensitiveMessageCommonInboxNotification(AulaNotification):
    """A new message marked sensitive in a common inbox the user shares."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.NEW_SENSITIVE_MESSAGE_COMMON_INBOX


@dataclass(kw_only=True)
class AulaAddedToCommonInboxNotification(_CommonInbox):
    """The user was given a common inbox."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.ADDED_TO_COMMON_INBOX


@dataclass(kw_only=True)
class AulaRemovedFromCommonInboxNotification(_CommonInbox):
    """The user no longer shares a common inbox."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.REMOVED_FROM_COMMON_INBOX


@dataclass(kw_only=True)
class AulaInvitedToEventNoResponseRequiredNotification(AulaNotification):
    """An invitation to an event that asks no answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_EVENT_NO_RESPONSE_REQUIRED


@dataclass(kw_only=True)
class AulaInvitedToEventResponseRequiredNotification(_Invitation):
    """An invitation to an event that asks an answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_EVENT_RESPONSE_REQUIRED


@dataclass(kw_only=True)
class AulaSubstituteAddedNotification(_Lesson):
    """A lesson has a substitute teacher."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_SUBSTITUTE_ADDED


@dataclass(kw_only=True)
class AulaLessonNoteChangedNotification(_Lesson):
    """A lesson's note was changed."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_LESSON_NOTE_CHANGED


@dataclass(kw_only=True)
class AulaInvitedToRepeatingEventNotification(_Invitation):
    """An invitation to a repeating event, which asks an answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_REPEATING_EVENT
    repeating_type: str | None = _str("repeatingType")
    """How it repeats, such as weekly, daily or monthly."""
    weekday_mask: list[bool] | None = _bools("weekdayMask")
    """The days of the week it repeats on, as Aula marks them."""
    day_in_month: int | None = _int("dayInMonth")
    daily_interval: int | None = _int("dailyInterval")


@dataclass(kw_only=True)
class AulaEventChangedNoResponseRequiredNotification(_Event):
    """An event was changed, and asks no new answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CHANGED_NO_RESPONSE_REQUIRED


@dataclass(kw_only=True)
class AulaEventChangedResponseRequiredNotification(_Invitation):
    """An event was changed, and asks a new answer."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CHANGED_RESPONSE_REQUIRED


@dataclass(kw_only=True)
class AulaEventCancelledNoReasonNotification(_Cancelled):
    """An event was cancelled."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CANCELLED_NO_REASON


@dataclass(kw_only=True)
class AulaInvitedToParentalMeetingNotification(_Event):
    """An invitation to a parental meeting."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_PARENTAL_MEETING


@dataclass(kw_only=True)
class AulaInvitedToSchoolHomeMeetingNotification(_Event):
    """An invitation to a school-home meeting."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_SCHOOL_HOME_MEETING


@dataclass(kw_only=True)
class AulaInvitedToPerformanceMeetingNotification(_Event):
    """An invitation to a performance meeting."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_PERFORMANCE_MEETING


@dataclass(kw_only=True)
class AulaGrantedRightsForOtherCalendarNotification(_OtherCalendar):
    """The user was given rights to another person's calendar."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.GRANTED_RIGHTS_FOR_OTHER_CALENDAR


@dataclass(kw_only=True)
class AulaRemovedRightsForOthersCalendarNotification(_OtherCalendar):
    """The user lost rights to another person's calendar."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.REMOVED_RIGHTS_FOR_OTHERS_CALENDAR


@dataclass(kw_only=True)
class AulaLostRoomBecauseOfExternalSchedulingNotification(_Titled):
    """An event lost its room to a booking from outside Aula."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.LOST_ROOM_BECAUSE_OF_EXTERNAL_SCHEDULING
    event_id: int | None = _int("eventId")
    start_datetime: datetime | None = _time("startTime")
    end_datetime: datetime | None = _time("endTime")
    room_name: str | None = _str("roomName")


@dataclass(kw_only=True)
class AulaSomeoneElseRespondedToEventNotification(_Responder):
    """Someone else answered an event on the user's behalf."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.SOMEONE_ELSE_RESPONDED_TO_EVENT


@dataclass(kw_only=True)
class AulaSomeoneElseRemovedYourResponseToEventNotification(_Responder):
    """Someone else took back the user's answer to an event."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.SOMEONE_ELSE_REMOVED_YOUR_RESPONSE_TO_EVENT


@dataclass(kw_only=True)
class AulaPostWasRemovedFromGroupByAdminNotification(_Titled):
    """An administrator took a post off a group."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.POST_WAS_REMOVED_FROM_GROUP_BY_ADMIN
    post_title: str | None = _str("postTitle")
    group_name: str | None = _str("groupName")


@dataclass(kw_only=True)
class AulaPostWasDeletedNotification(_Titled):
    """A post was deleted."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.POST_WAS_DELETED
    post_title: str | None = _str("postTitle")


@dataclass(kw_only=True)
class AulaDashboardWasUpdatedNotification(AulaNotification):
    """A dashboard was changed."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.DASHBOARD_WAS_UPDATED


@dataclass(kw_only=True)
class AulaAlbumSharedNotification(AulaNotification):
    """An album was shared with the user."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.ALBUM_SHARED
    album_id: int | None = _int("albumId")


_TAGGED_MEDIA = re.compile(r"\d+")


def tagged_media_id(notification_id: str) -> int | None:
    """The picture or video a notification's id names after the first '-' of its second
    ':'-separated part, as Aula's portal reads a TaggedInMedia notification's; None for none."""
    parts = notification_id.split(":")
    pieces = parts[1].split("-") if len(parts) > 1 else []
    found = _TAGGED_MEDIA.match(pieces[1]) if len(pieces) > 1 else None
    return int(found.group()) if found else None


@dataclass(kw_only=True)
class AulaTaggedInMediaNotification(AulaNotification):
    """The user, or a child of theirs, was tagged in a picture or a video."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.TAGGED_IN_MEDIA

    @property
    def tagged_media_id(self) -> int | None:
        """The picture or video, which Aula names only in the notification's id: after the
        first '-' of its second ':'-separated part; None where it names none."""
        return tagged_media_id(self.notification_id)


@dataclass(kw_only=True)
class AulaVacationResponseRequiredNotification(AulaNotification):
    """A vacation request asks the guardian whether the child comes."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.VACATION_RESPONSE_REQUIRED
    start_datetime: datetime | None = _time("startDate")
    end_datetime: datetime | None = _time("endDate")
    is_presence_times_required: bool | None = _bool("isPresenceTimesRequired")
    message_text: str | None = _str("noteToGuardians")
    response_deadline: datetime | None = _time("responseDeadline")
    vacation_registration_response_id: int | None = _int("vacationRegistrationResponseId")
    vacation_request_name: str | None = _str("vacationRequestName")
    related_child_name: str | None = _str("relatedChildName")


@dataclass(kw_only=True)
class AulaVacationRequestCancelledNoReasonNotification(_Titled):
    """A vacation request was deleted."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.VACATION_REQUEST_CANCELLED_NO_REASON


@dataclass(kw_only=True)
class AulaPostWasReportedNotification(_Reported):
    """A post was reported."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.POST_WAS_REPORTED
    post_id: int | None = _int("postId")


@dataclass(kw_only=True)
class AulaMediaWasReportedNotification(_Reported):
    """A picture or a video was reported."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.MEDIA_WAS_REPORTED
    media_id: int | None = _int("mediaId")


@dataclass(kw_only=True)
class AulaCommentWasReportedNotification(_Reported):
    """A comment was reported."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.COMMENT_WAS_REPORTED
    comment_id: int | None = _int("commentId")


@dataclass(kw_only=True)
class AulaEventCancelledBySomeoneElseNotification(_Cancelled):
    """Someone else cancelled an event."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CANCELLED_BY_SOMEONE_ELSE


@dataclass(kw_only=True)
class AulaEventChangedBySomeoneElseNotification(_Titled):
    """Someone else changed an event."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.EVENT_CHANGED_BY_SOMEONE_ELSE
    event_id: int | None = _int("eventId")
    occurrence_datetime: datetime | None = _time("occurrenceDateTime")
    updated_by: str | None = _str("updatedBy")


@dataclass(kw_only=True)
class AulaWidgetNotification(AulaNotification):
    """A notification a widget, a service of its own in Aula, gave."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.WIDGET_NOTIFICATION
    widget_id: str | None = _str("widgetId")
    widget_notification_id: str | None = _str("widgetNotificationId")
    """The widget's own id of it."""
    notification_message: str | None = _str("notificationMessage")


@dataclass(kw_only=True)
class AulaInvitedToExceptionEventNotification(_Invitation):
    """An invitation to an occurrence of a repeating event that differs from the others."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_EXCEPTION_EVENT


@dataclass(kw_only=True)
class AulaInvitedToSingleOccurrenceOfEventNotification(_Invitation):
    """An invitation to one occurrence of a repeating event."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_SINGLE_OCCURRENCE_OF_EVENT


@dataclass(kw_only=True)
class AulaSingleOccurrenceEventCancelledNoReasonNotification(_Cancelled):
    """One occurrence of a repeating event was cancelled."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.SINGLE_OCCURRENCE_EVENT_CANCELLED_NO_REASON


@dataclass(kw_only=True)
class AulaInvitedToSurveyNotification(_Titled):
    """An invitation to answer a survey."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.INVITED_TO_SURVEY
    content_html: str | None = _str("content.html")
    url: str | None = _str("url")
    """Where the survey is answered."""


@dataclass(kw_only=True)
class AulaDeletionRulesInfoNotification(_Titled):
    """Aula tells when it deletes what."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.DELETION_RULES_INFO
    message: str | None = _str("message")


@dataclass(kw_only=True)
class AulaResourceReservationDeclinedNotification(_Titled):
    """A booking of a resource, such as a room, for an event was declined."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.RESOURCE_RESERVATION_DECLINED
    event_id: int | None = _int("eventId")
    start_datetime: datetime | None = _time("startTime")
    resource_name: str | None = _str("resourceName")
    occurrence_date: datetime | None = _time("occurrenceDate")


@dataclass(kw_only=True)
class AulaGeneralInformationSentNotification(_Titled):
    """General information sent to the users."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.GENERAL_INFORMATION_SENT
    content_html: str | None = _str("content.html")


@dataclass(kw_only=True)
class AulaFileScanFailedPostNotification(_Titled):
    """A file put on a post was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_POST
    post_id: int | None = _int("postId")


@dataclass(kw_only=True)
class AulaFileScanFailedEventNotification(_Titled):
    """A file put on an event was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_EVENT
    event_id: int | None = _int("eventId")
    occurrence_datetime: datetime | None = _time("occurrenceDateTime")


@dataclass(kw_only=True)
class AulaFileScanFailedEventOccurrenceExceptionNotification(_Titled):
    """A file put on an occurrence of a repeating event was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_EVENT_OCCURRENCE_EXCEPTION
    event_id: int | None = _int("eventId")
    occurrence_datetime: datetime | None = _time("occurrenceDateTime")


@dataclass(kw_only=True)
class AulaFileScanFailedPrivateInboxMessageNotification(_Titled):
    """A file put on a message in the user's own inbox was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_PRIVATE_INBOX_MESSAGE
    thread_id: int | None = _int("threadId")


@dataclass(kw_only=True)
class AulaFileScanFailedOtpInboxMessageNotification(_Titled):
    """A file put on a message in a group home's inbox was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_OTP_INBOX_MESSAGE


@dataclass(kw_only=True)
class AulaFileScanFailedCommonInboxMessageNotification(_Titled):
    """A file put on a message in a common inbox was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_COMMON_INBOX_MESSAGE
    thread_id: int | None = _int("threadId")
    common_inbox_id: int | None = _int("commonInboxId")


@dataclass(kw_only=True)
class AulaFileScanFailedInternalSecureDocumentNotification(_Titled):
    """A file put on a secure document was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_INTERNAL_SECURE_DOCUMENT
    document_id: int | None = _int("documentId")


@dataclass(kw_only=True)
class AulaFileScanFailedExternalSecureFileNotification(_Titled):
    """A secure file put in Aula was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_EXTERNAL_SECURE_FILE
    document_id: int | None = _int("documentId")


@dataclass(kw_only=True)
class AulaFileScanFailedAlbumNotification(_Titled):
    """A file put in an album was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_ALBUM
    album_id: int | None = _int("albumId")


@dataclass(kw_only=True)
class AulaFileScanFailedProfilePictureNotification(_Titled):
    """A profile picture was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_PROFILE_PICTURE
    profile_picture_institution_profile_id: int | None = _int("profilePictureInstitutionProfileId")


@dataclass(kw_only=True)
class AulaFileScanFailedCommonFileNotification(_Titled):
    """A common file was refused."""

    NOTIFICATION_EVENT_TYPE = NotificationEventType.FILE_SCAN_FAILED_COMMON_FILE
    common_file_id: int | None = _int("commonFileId")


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


_SENT_AS: Mapping[str, tuple[str, str | None]] = {
    "bool": ("bool", None), "bools": ("list", "bool"), "datetime": ("str", None), "enum": ("str", None),
    "id": ("str", None), "int": ("int", None), "ints": ("list", "int"), "str": ("str", None),
}
"""What Aula sends for each way a field is read: its type, and that of a list's items."""


def fields_read() -> dict[str, list[str]]:
    """The places a model reads in Aula's list of notifications, each with the type it is read as,
    such as "data[].documentId"."""
    found: dict[str, list[str]] = {}
    for model in {AulaNotification, *AREA_MODELS.values(), *NOTIFICATION_MODELS.values()}:
        for item in fields(model):
            *objects, name = item.metadata["aula"].split(".")
            at = "data[]"
            for part in objects:
                at = f"{at}.{part}"
                found[at] = ["object"]
            sent, items = _SENT_AS[item.metadata["read"]]
            found[f"{at}.{name}"] = [sent]
            if items is not None:
                found[f"{at}.{name}[]"] = [items]
    return found


def notification_model(area: object, event_type: object) -> type[AulaNotification]:
    """The model a notification of `area` and `event_type`, as Aula names them, is read into:
    its event type's where that is known, whatever its area; else its area's, where that is
    known; else the one every notification has."""
    known_type = _known(NotificationEventType, event_type)
    if known_type is not None:
        return NOTIFICATION_MODELS[known_type]
    known_area = _known(NotificationArea, area)
    return AulaNotification if known_area is None else AREA_MODELS[known_area]


def shown_media_id(notification: AulaNotification) -> int | None:
    """The picture or video a notification of a new one, or of one the user is tagged in, is about."""
    if isinstance(notification, AulaTaggedInMediaNotification):
        return notification.tagged_media_id
    return notification.media_id if isinstance(notification, AulaNewMediaNotification) else None


def opened_album(notifications: Iterable[AulaNotification], album_id: int) -> list[AulaNotification]:
    """The notifications Aula's portal deletes when the album `album_id` is opened: those that it
    was shared or had pictures added, shown either way."""
    return [
        found for found in notifications
        if isinstance(found, AulaAlbumSharedNotification | AulaMediaAddedToAlbumNotification) and found.album_id == album_id
    ]


def shown_media(notifications: Iterable[AulaNotification], media_ids: Iterable[int]) -> list[AulaNotification]:
    """The notifications Aula's portal deletes when the pictures and videos `media_ids` are shown:
    the badges of each new one and of each the user is tagged in, and no others."""
    shown = set(media_ids)
    return [
        found for found in notifications
        if found.notification_type == NotificationType.BADGE and (media_id := shown_media_id(found)) is not None and media_id in shown
    ]


AULA_NOTIFICATION_TYPES = AulaNotification
"""Any notification; each is an `AulaNotification`."""

AulaNotificationBase = AulaNotification
"""Another name of AulaNotification."""
