# Aula's notifications

`notifications.getNotificationsForActiveProfile` answers with the user's notifications: each has
an area (`notificationArea`), an event type (`notificationEventType`), and is shown as a badge
on what it is about or as an alert (`notificationType`). Aula sends most notifications twice,
once of each type, as twins whose ids share their first two `:`-separated parts, such as
`NewMedia:123:Badge` and `NewMedia:123:Alert`.

`aula_connect.api.models.aula_notification_models` has a model for each of the 62 event types
Aula's own web app knows, and one for each of its 10 areas. Every notification has the fields of
`AulaNotification`: `notificationId`, `notificationArea`, `notificationEventType`,
`notificationType`, `expires`, `triggered`, `institutionCode`, `institutionProfileId` and
`relatedChildInstitutionProfileId`, which Aula sends of every kind it was seen to send, and its
web app reads of every notification.

- **Which model.** A notification is read into its event type's model where the type is known,
  whatever area Aula sends it from, as Aula's web app tells notifications apart by their type;
  else into its area's model, where the area is known; else into `AulaNotification`. An area, an
  event type or a type (`notificationType`) not known is kept as unknown (`AulaUnknown`), with the
  key and the value Aula sent.
- **Only what is known.** A model has the fields Aula was seen to send of its kind (`seen`, in the
  local diagnostics, `notification_shapes.json`) or its web app reads of it (`web`, in the scripts
  its page at https://www.aula.dk/portal/ loads), and no other. An event type has the model of an
  area only where Aula was seen to send it from that area, or its web app reads it under that
  area; the "Told by" column says which. An area's model has the fields Aula was seen to send in
  that area, or its web app reads of the notifications of that area.
- **No stand-ins.** A field Aula leaves out, sends as null, or sends as a value of another kind,
  such as a number as text, is None. Only a notification without an id is not read, as nothing
  can be done with it.

## Event types

<!-- The table below is checked against the models by the tests. -->

| Event type | Area | Told by | Model | Its own fields |
|---|---|---|---|---|
| `NewMedia` | Album | seen | `AulaNewMediaNotification` | - |
| `NewCommonFile` | Documents | web | `AulaNewCommonFileNotification` | - |
| `NewOrUpdatedCommonFile` | Documents | web | `AulaNewOrUpdatedCommonFileNotification` | - |
| `NewOrUpdatedSecureDocument` | Documents | web | `AulaNewOrUpdatedSecureDocumentNotification` | `documentId` |
| `UpdatedSharingCommonFile` | Documents | web | `AulaUpdatedSharingCommonFileNotification` | - |
| `MediaAddedToAlbum` | Gallery | seen | `AulaMediaAddedToAlbumNotification` | - |
| `NewMessagePrivateInbox` | Messages | seen | `AulaNewMessagePrivateInboxNotification` | - |
| `NewPostComment` | Posts | web | `AulaNewPostCommentNotification` | `commentId` |
| `PostSharedWithMe` | Posts | seen, web | `AulaPostSharedWithMeNotification` | - |
| `AddedToCommonInbox` | - | - | `AulaAddedToCommonInboxNotification` | `title`, `commonInboxId`, `commonInboxName` |
| `AlbumShared` | - | - | `AulaAlbumSharedNotification` | `albumId` |
| `CommentWasReported` | - | - | `AulaCommentWasReportedNotification` | `sharedGroupIds`, `commentId` |
| `DashboardWasUpdated` | - | - | `AulaDashboardWasUpdatedNotification` | - |
| `DeletionRulesInfo` | - | - | `AulaDeletionRulesInfoNotification` | `title`, `message` |
| `EventCancelledBySomeoneElse` | - | - | `AulaEventCancelledBySomeoneElseNotification` | `title`, `startTime`, `cancelledBy` |
| `EventCancelledNoReason` | - | - | `AulaEventCancelledNoReasonNotification` | `title`, `startTime`, `cancelledBy` |
| `EventChangedBySomeoneElse` | - | - | `AulaEventChangedBySomeoneElseNotification` | `title`, `eventId`, `occurrenceDateTime`, `updatedBy` |
| `EventChangedNoResponseRequired` | - | - | `AulaEventChangedNoResponseRequiredNotification` | `title`, `eventId`, `startTime`, `endTime`, `occurrenceDateTime` |
| `EventChangedResponseRequired` | - | - | `AulaEventChangedResponseRequiredNotification` | `title`, `eventId`, `startTime`, `endTime`, `occurrenceDateTime`, `isAllDayEvent`, `originalEventEndTime` |
| `FailedEsdhExport` | - | - | `AulaFailedEsdhExportNotification` | - |
| `FileScanFailedAlbum` | - | - | `AulaFileScanFailedAlbumNotification` | `title`, `albumId` |
| `FileScanFailedCommonFile` | - | - | `AulaFileScanFailedCommonFileNotification` | `title`, `commonFileId` |
| `FileScanFailedCommonInboxMessage` | - | - | `AulaFileScanFailedCommonInboxMessageNotification` | `title`, `threadId`, `commonInboxId` |
| `FileScanFailedEvent` | - | - | `AulaFileScanFailedEventNotification` | `title`, `eventId`, `occurrenceDateTime` |
| `FileScanFailedEventOccurrenceException` | - | - | `AulaFileScanFailedEventOccurrenceExceptionNotification` | `title`, `eventId`, `occurrenceDateTime` |
| `FileScanFailedExternalSecureFile` | - | - | `AulaFileScanFailedExternalSecureFileNotification` | `title`, `documentId` |
| `FileScanFailedInternalSecureDocument` | - | - | `AulaFileScanFailedInternalSecureDocumentNotification` | `title`, `documentId` |
| `FileScanFailedOtpInboxMessage` | - | - | `AulaFileScanFailedOtpInboxMessageNotification` | `title` |
| `FileScanFailedPost` | - | - | `AulaFileScanFailedPostNotification` | `title`, `postId` |
| `FileScanFailedPrivateInboxMessage` | - | - | `AulaFileScanFailedPrivateInboxMessageNotification` | `title`, `threadId` |
| `FileScanFailedProfilePicture` | - | - | `AulaFileScanFailedProfilePictureNotification` | `title`, `profilePictureInstitutionProfileId` |
| `GeneralInformationSent` | - | - | `AulaGeneralInformationSentNotification` | `title`, `content.html` |
| `GrantedRightsForOtherCalendar` | - | - | `AulaGrantedRightsForOtherCalendarNotification` | `title`, `otherCalendarPersonName` |
| `InvitedToEventNoResponseRequired` | - | - | `AulaInvitedToEventNoResponseRequiredNotification` | - |
| `InvitedToEventResponseRequired` | - | - | `AulaInvitedToEventResponseRequiredNotification` | `title`, `eventId`, `startTime`, `endTime`, `occurrenceDateTime`, `isAllDayEvent`, `originalEventEndTime` |
| `InvitedToExceptionEvent` | - | - | `AulaInvitedToExceptionEventNotification` | `title`, `eventId`, `startTime`, `endTime`, `occurrenceDateTime`, `isAllDayEvent`, `originalEventEndTime` |
| `InvitedToParentalMeeting` | - | - | `AulaInvitedToParentalMeetingNotification` | `title`, `eventId`, `startTime`, `endTime`, `occurrenceDateTime` |
| `InvitedToPerformanceMeeting` | - | - | `AulaInvitedToPerformanceMeetingNotification` | `title`, `eventId`, `startTime`, `endTime`, `occurrenceDateTime` |
| `InvitedToRepeatingEvent` | - | - | `AulaInvitedToRepeatingEventNotification` | `title`, `eventId`, `startTime`, `endTime`, `occurrenceDateTime`, `isAllDayEvent`, `originalEventEndTime`, `repeatingType`, `weekdayMask`, `dayInMonth`, `dailyInterval` |
| `InvitedToSchoolHomeMeeting` | - | - | `AulaInvitedToSchoolHomeMeetingNotification` | `title`, `eventId`, `startTime`, `endTime`, `occurrenceDateTime` |
| `InvitedToSingleOccurrenceOfEvent` | - | - | `AulaInvitedToSingleOccurrenceOfEventNotification` | `title`, `eventId`, `startTime`, `endTime`, `occurrenceDateTime`, `isAllDayEvent`, `originalEventEndTime` |
| `InvitedToSurvey` | - | - | `AulaInvitedToSurveyNotification` | `title`, `content.html`, `url` |
| `LessonNoteChanged` | - | - | `AulaLessonNoteChangedNotification` | `title`, `eventId`, `occurrenceDateTime`, `notificationMessage` |
| `LostRoomBecauseOfExternalScheduling` | - | - | `AulaLostRoomBecauseOfExternalSchedulingNotification` | `title`, `eventId`, `startTime`, `endTime`, `roomName` |
| `MediaWasReported` | - | - | `AulaMediaWasReportedNotification` | `sharedGroupIds`, `mediaId` |
| `NewMessageCommonInbox` | - | - | `AulaNewMessageCommonInboxNotification` | - |
| `NewSensitiveMessageCommonInbox` | - | - | `AulaNewSensitiveMessageCommonInboxNotification` | - |
| `NewSensitiveMessagePrivateInbox` | - | - | `AulaNewSensitiveMessagePrivateInboxNotification` | - |
| `PostWasDeleted` | - | - | `AulaPostWasDeletedNotification` | `title`, `postTitle` |
| `PostWasRemovedFromGroupByAdmin` | - | - | `AulaPostWasRemovedFromGroupByAdminNotification` | `title`, `postTitle`, `groupName` |
| `PostWasReported` | - | - | `AulaPostWasReportedNotification` | `sharedGroupIds`, `postId` |
| `RemovedFromCommonInbox` | - | - | `AulaRemovedFromCommonInboxNotification` | `title`, `commonInboxId`, `commonInboxName` |
| `RemovedRightsForOthersCalendar` | - | - | `AulaRemovedRightsForOthersCalendarNotification` | `title`, `otherCalendarPersonName` |
| `ResourceReservationDeclined` | - | - | `AulaResourceReservationDeclinedNotification` | `title`, `eventId`, `startTime`, `resourceName`, `occurrenceDate` |
| `SingleOccurrenceEventCancelledNoReason` | - | - | `AulaSingleOccurrenceEventCancelledNoReasonNotification` | `title`, `startTime`, `cancelledBy` |
| `SomeoneElseRemovedYourResponseToEvent` | - | - | `AulaSomeoneElseRemovedYourResponseToEventNotification` | `title`, `eventId`, `occurrenceDateTime`, `responderName` |
| `SomeoneElseRespondedToEvent` | - | - | `AulaSomeoneElseRespondedToEventNotification` | `title`, `eventId`, `occurrenceDateTime`, `responderName` |
| `SubstituteAdded` | - | - | `AulaSubstituteAddedNotification` | `title`, `eventId`, `occurrenceDateTime`, `notificationMessage` |
| `TaggedInMedia` | - | - | `AulaTaggedInMediaNotification` | - |
| `VacationRequestCancelledNoReason` | - | - | `AulaVacationRequestCancelledNoReasonNotification` | `title` |
| `VacationResponseRequired` | - | - | `AulaVacationResponseRequiredNotification` | `startDate`, `endDate`, `isPresenceTimesRequired`, `noteToGuardians`, `responseDeadline`, `vacationRegistrationResponseId`, `vacationRequestName`, `relatedChildName` |
| `WidgetNotification` | - | - | `AulaWidgetNotification` | `widgetId`, `widgetNotificationId`, `notificationMessage` |

`TaggedInMedia` names the picture or video only in its id, after the first `-` of its second
part, as Aula's web app reads it. Nothing is known of `DashboardWasUpdated`, `FailedEsdhExport`,
`InvitedToEventNoResponseRequired`, `NewMessageCommonInbox`,
`NewSensitiveMessagePrivateInbox` and `NewSensitiveMessageCommonInbox` but what every
notification has.

## Areas

| Area | Model | Its fields |
|---|---|---|
| Administration | `AulaAdministrationNotification` | `postId`, `commentId`, `mediaId` |
| Album | `AulaAlbumNotification` | `albumId`, `mediaId`, `relatedChildName` |
| Calendar | `AulaCalendarEventNotification` | - |
| Documents | `AulaDocumentNotification` | `commonFileId` |
| FileScanning | `AulaFileScanningNotification` | - |
| Gallery | `AulaGalleryNotification` | `albumId`, `albumName`, `mediaIds`, `relatedChildName` |
| Messages | `AulaMessageNotification` | `threadId`, `folderId`, `messageText`, `senderName`, `relatedInstitution` |
| Posts | `AulaPostNotification` | `postId`, `postTitle`, `groupId`, `groupName` |
| Presence | `AulaPresenceNotification` | - |
| Schedule | `AulaScheduleNotification` | - |

## Seen and cleared

Aula's web app deletes notifications as the user sees what they are about
(`Notifications.deleteNotifications`), and the library does as it does:

- **Twins.** `delete_notifications` deletes a notification with its twin, found among those last
  read by the first two parts of its id. Aula's web app takes every notification whose id holds
  those two parts; the library takes those whose first two parts are those, so that
  `PostSharedWithMe:501` never takes `PostSharedWithMe:5012` with it.
- **An album opened** deletes its notifications that it was shared (`AlbumShared`) or had
  pictures added (`MediaAddedToAlbum`), badges and alerts alike, and no others: `opened_album`
  selects them, and `mark_album_opened` deletes them.
- **Pictures shown** delete the badges of each picture or video new (`NewMedia`, by its
  `mediaId`) or the user is tagged in (`TaggedInMedia`, by the id its notification's id names),
  and not their alerts: `shown_media` selects them, and `mark_media_shown` deletes them.
- **Clearing a part of Aula** (Aula's "clear notifications from") deletes the badges of its areas, sent
  once by `notifications.deleteBadgeNotificationByModule`, which takes the part's name, not an
  area's: `messages` (Messages), `calendar` (Calendar), `overview` (Posts and FileScanning),
  `gallery` (Gallery), `documents` (Documents) and `presence` (Presence). An album's
  notifications (Album) are counted under no part.
