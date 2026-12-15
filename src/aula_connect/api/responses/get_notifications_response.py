"""Aula's answer to notifications.getNotificationsForActiveProfile."""

from typing import NotRequired, TypedDict, List

from .common_data import AulaStatusData

class AulaNotificationData(TypedDict):
    """A notification, with the fields every kind has and some of the kinds'."""
    expires: NotRequired[str|None]
    institutionCode: NotRequired[str|None]
    institutionProfileId: NotRequired[int|None]
    notificationArea: NotRequired[str|None]
    notificationEventType: NotRequired[str|None]
    notificationId: str
    notificationType: NotRequired[str|None]
    triggered: NotRequired[str|None]
    albumId: NotRequired[int|None]
    endTime: NotRequired[str|None]
    eventId: NotRequired[int|None]
    folderId: NotRequired[int|None]
    isAllDayEvent: NotRequired[bool|None]
    mediaId: NotRequired[int|None]
    mediaIds: NotRequired[List[int]|None]
    messageText: NotRequired[str|None]
    postId: NotRequired[int|None]
    postTitle: NotRequired[str|None]
    relatedChildName: NotRequired[str|None]
    relatedInstitution: NotRequired[str|None]
    senderName: NotRequired[str|None]
    startTime: NotRequired[str|None]
    threadId: NotRequired[int|None]
    title: NotRequired[str|None]

class AulaGetNotificationsResponse(TypedDict):
    """The answer, with the notifications."""
    data: List[AulaNotificationData]
    status: AulaStatusData
    version: int
