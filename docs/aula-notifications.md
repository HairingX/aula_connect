# Aula's notifications

`notifications.getNotificationsForActiveProfile` answers with the user's notifications: each has
an area (`notificationArea`), an event type (`notificationEventType`), and is shown as a badge
on what it is about or as an alert (`notificationType`). Aula sends most notifications twice,
once of each type, as twins whose ids share their first two `:`-separated parts, such as
`NewMedia:123:Badge` and `NewMedia:123:Alert`.

`aula_connect.api.models.aula_notification_models` has a model for each of the 62 event types
Aula's own web app knows, under a model of each of its 10 areas. Every notification has the
fields of `AulaNotification`: `notificationId`, `notificationArea`, `notificationEventType`,
`notificationType`, `expires`, `triggered`, `institutionCode`, `institutionProfileId`,
`relatedChildInstitutionProfileId` and `relatedChildName`.

- **Which model.** A notification is read into its event type's model where it comes from that
  type's area, or the type is tied to none; else into its area's model; else, of an area not
  known, into `AulaNotification`. The names Aula sent are kept as they are, known or not.
- **No stand-ins.** A field Aula leaves out, sends as null, or sends as a value of another kind,
  is None. Only a notification without an id is not read, as nothing can be done with it.
- **Where the fields come from.** Each field is one Aula's web app reads of a notification of
  that type or area (the scripts its page at https://www.aula.dk/portal/ loads), one seen in
  Aula's answers (`shapes.json`, and the shape of each kind apart in `notification_shapes.json`),
  or one the models had before. A field Aula sends that is not modelled is in the shapes.
- **Told by.** How the area of an event type is known: `seen`, Aula sent it so; `web`, Aula's web
  app reads it under that area; `name`, by what it is about, not yet seen; `-`, the web app ties
  it to no area.

## Event types

<!-- The table below is checked against the models by the tests. -->

| Event type | Area | Told by | Model | Its own fields |
|---|---|---|---|---|
| `CommentWasReported` | Administration | web | `AulaCommentWasReportedNotification` | `commentId` |
| `MediaWasReported` | Administration | name | `AulaMediaWasReportedNotification` | `mediaId` |
| `PostWasReported` | Administration | name | `AulaPostWasReportedNotification` | `postId` |
| `NewMedia` | Album | seen | `AulaNewMediaNotification` | - |
| `EventCancelledBySomeoneElse` | Calendar | name | `AulaEventCancelledBySomeoneElseNotification` | `cancelledBy` |
| `EventCancelledNoReason` | Calendar | name | `AulaEventCancelledNoReasonNotification` | `cancelledBy` |
| `EventChangedBySomeoneElse` | Calendar | name | `AulaEventChangedBySomeoneElseNotification` | `updatedBy` |
| `EventChangedNoResponseRequired` | Calendar | name | `AulaEventChangedNoResponseRequiredNotification` | - |
| `EventChangedResponseRequired` | Calendar | name | `AulaEventChangedResponseRequiredNotification` | `originalEventEndTime` |
| `GrantedRightsForOtherCalendar` | Calendar | name | `AulaGrantedRightsForOtherCalendarNotification` | `otherCalendarPersonName` |
| `InvitedToEventNoResponseRequired` | Calendar | name | `AulaInvitedToEventNoResponseRequiredNotification` | - |
| `InvitedToEventResponseRequired` | Calendar | name | `AulaInvitedToEventResponseRequiredNotification` | `originalEventEndTime` |
| `InvitedToExceptionEvent` | Calendar | name | `AulaInvitedToExceptionEventNotification` | `originalEventEndTime` |
| `InvitedToParentalMeeting` | Calendar | name | `AulaInvitedToParentalMeetingNotification` | - |
| `InvitedToPerformanceMeeting` | Calendar | name | `AulaInvitedToPerformanceMeetingNotification` | - |
| `InvitedToRepeatingEvent` | Calendar | name | `AulaInvitedToRepeatingEventNotification` | `originalEventEndTime`, `repeatingType`, `weekdayMask`, `dayInMonth`, `dailyInterval` |
| `InvitedToSchoolHomeMeeting` | Calendar | name | `AulaInvitedToSchoolHomeMeetingNotification` | - |
| `InvitedToSingleOccurrenceOfEvent` | Calendar | name | `AulaInvitedToSingleOccurrenceOfEventNotification` | `originalEventEndTime` |
| `LostRoomBecauseOfExternalScheduling` | Calendar | name | `AulaLostRoomBecauseOfExternalSchedulingNotification` | `roomName` |
| `RemovedRightsForOthersCalendar` | Calendar | name | `AulaRemovedRightsForOthersCalendarNotification` | `otherCalendarPersonName` |
| `ResourceReservationDeclined` | Calendar | name | `AulaResourceReservationDeclinedNotification` | `resourceName`, `occurrenceDate` |
| `SingleOccurrenceEventCancelledNoReason` | Calendar | name | `AulaSingleOccurrenceEventCancelledNoReasonNotification` | `cancelledBy` |
| `SomeoneElseRemovedYourResponseToEvent` | Calendar | name | `AulaSomeoneElseRemovedYourResponseToEventNotification` | `responderName` |
| `SomeoneElseRespondedToEvent` | Calendar | name | `AulaSomeoneElseRespondedToEventNotification` | `responderName` |
| `NewCommonFile` | Documents | web | `AulaNewCommonFileNotification` | - |
| `NewOrUpdatedCommonFile` | Documents | web | `AulaNewOrUpdatedCommonFileNotification` | - |
| `NewOrUpdatedSecureDocument` | Documents | web | `AulaNewOrUpdatedSecureDocumentNotification` | - |
| `UpdatedSharingCommonFile` | Documents | web | `AulaUpdatedSharingCommonFileNotification` | - |
| `FileScanFailedAlbum` | FileScanning | name | `AulaFileScanFailedAlbumNotification` | `albumId` |
| `FileScanFailedCommonFile` | FileScanning | name | `AulaFileScanFailedCommonFileNotification` | `commonFileId` |
| `FileScanFailedCommonInboxMessage` | FileScanning | name | `AulaFileScanFailedCommonInboxMessageNotification` | `threadId`, `commonInboxId` |
| `FileScanFailedEvent` | FileScanning | name | `AulaFileScanFailedEventNotification` | `eventId` |
| `FileScanFailedEventOccurrenceException` | FileScanning | name | `AulaFileScanFailedEventOccurrenceExceptionNotification` | `eventId`, `occurrenceDateTime` |
| `FileScanFailedExternalSecureFile` | FileScanning | name | `AulaFileScanFailedExternalSecureFileNotification` | `documentId` |
| `FileScanFailedInternalSecureDocument` | FileScanning | name | `AulaFileScanFailedInternalSecureDocumentNotification` | `documentId` |
| `FileScanFailedOtpInboxMessage` | FileScanning | name | `AulaFileScanFailedOtpInboxMessageNotification` | - |
| `FileScanFailedPost` | FileScanning | name | `AulaFileScanFailedPostNotification` | `postId` |
| `FileScanFailedPrivateInboxMessage` | FileScanning | name | `AulaFileScanFailedPrivateInboxMessageNotification` | `threadId` |
| `FileScanFailedProfilePicture` | FileScanning | name | `AulaFileScanFailedProfilePictureNotification` | `profilePictureInstitutionProfileId` |
| `AlbumShared` | Gallery | name | `AulaAlbumSharedNotification` | `albumName` |
| `MediaAddedToAlbum` | Gallery | name | `AulaMediaAddedToAlbumNotification` | - |
| `TaggedInMedia` | Gallery | name | `AulaTaggedInMediaNotification` | - |
| `AddedToCommonInbox` | Messages | name | `AulaAddedToCommonInboxNotification` | `commonInboxName` |
| `NewMessageCommonInbox` | Messages | name | `AulaNewMessageCommonInboxNotification` | - |
| `NewMessagePrivateInbox` | Messages | seen | `AulaNewMessagePrivateInboxNotification` | - |
| `NewSensitiveMessageCommonInbox` | Messages | name | `AulaNewSensitiveMessageCommonInboxNotification` | - |
| `NewSensitiveMessagePrivateInbox` | Messages | name | `AulaNewSensitiveMessagePrivateInboxNotification` | - |
| `RemovedFromCommonInbox` | Messages | name | `AulaRemovedFromCommonInboxNotification` | `commonInboxName` |
| `NewPostComment` | Posts | web | `AulaNewPostCommentNotification` | `commentId` |
| `PostSharedWithMe` | Posts | seen | `AulaPostSharedWithMeNotification` | - |
| `PostWasDeleted` | Posts | name | `AulaPostWasDeletedNotification` | - |
| `PostWasRemovedFromGroupByAdmin` | Posts | name | `AulaPostWasRemovedFromGroupByAdminNotification` | - |
| `VacationRequestCancelledNoReason` | Presence | name | `AulaVacationRequestCancelledNoReasonNotification` | `title` |
| `VacationResponseRequired` | Presence | seen | `AulaVacationResponseRequiredNotification` | - |
| `LessonNoteChanged` | Schedule | name | `AulaLessonNoteChangedNotification` | - |
| `SubstituteAdded` | Schedule | name | `AulaSubstituteAddedNotification` | - |
| `DashboardWasUpdated` | - | - | `AulaDashboardWasUpdatedNotification` | - |
| `DeletionRulesInfo` | - | - | `AulaDeletionRulesInfoNotification` | `message` |
| `FailedEsdhExport` | - | - | `AulaFailedEsdhExportNotification` | - |
| `GeneralInformationSent` | - | - | `AulaGeneralInformationSentNotification` | `title`, `content.html` |
| `InvitedToSurvey` | - | - | `AulaInvitedToSurveyNotification` | `title`, `content.html`, `url` |
| `WidgetNotification` | - | - | `AulaWidgetNotification` | `widgetId`, `widgetNotificationId`, `notificationMessage` |

`TaggedInMedia` names the picture or video only in its id, after the first `-` of its second
part, as Aula's web app reads it. The fields of `DashboardWasUpdated`, `FailedEsdhExport` and
`FileScanFailedOtpInboxMessage` are not known beyond those every notification has.

## Areas

| Area | Model | Its fields |
|---|---|---|
| Administration | `AulaAdministrationNotification` | `sharedGroupIds` |
| Album | `AulaAlbumNotification` | `albumId`, `mediaId`, `relatedInstitution` |
| Calendar | `AulaCalendarEventNotification` | `eventId`, `title`, `startTime`, `endTime`, `isAllDayEvent`, `occurrenceDateTime` |
| Documents | `AulaDocumentNotification` | `documentId`, `commonFileId` |
| FileScanning | `AulaFileScanningNotification` | - |
| Gallery | `AulaGalleryNotification` | `albumId`, `mediaIds`, `relatedInstitution` |
| Messages | `AulaMessageNotification` | `threadId`, `folderId`, `commonInboxId`, `messageText`, `senderName`, `relatedInstitution` |
| Posts | `AulaPostNotification` | `postId`, `postTitle`, `groupId`, `groupName` |
| Presence | `AulaPresenceNotification` | `startDate`, `endDate`, `isPresenceTimesRequired`, `noteToGuardians`, `responseDeadline`, `vacationRegistrationResponseId`, `vacationRequestName` |
| Schedule | `AulaScheduleNotification` | `eventId`, `title`, `startTime`, `endTime`, `occurrenceDateTime`, `notificationMessage` |


## Seen and cleared

Aula's web app deletes notifications as the user sees what they are about
(`Notifications.deleteNotifications`), and the library does as it does:

- **Twins.** A notification is deleted with its twin, found among those last read by the first
  two parts of its id. Aula's web app takes every notification whose id holds those two parts;
  the library takes those whose first two parts are those, so that `PostSharedWithMe:501` never
  takes `PostSharedWithMe:5012` with it.
- **An album opened** deletes its notifications that it was shared (`AlbumShared`) or had
  pictures added (`MediaAddedToAlbum`), of either type: `opened_album` selects them, and
  `mark_album_opened` deletes them.
- **Pictures shown** delete the badges of each picture or video new (`NewMedia`, by its
  `mediaId`) or the user is tagged in (`TaggedInMedia`, by the id its notification's id names):
  `shown_media` selects them, and `mark_media_shown` deletes them.
- **Clearing a part of Aula** ("Ryd notifikationer fra") deletes the badges of its areas, sent
  once by `notifications.deleteBadgeNotificationByModule`, which takes the part's name, not an
  area's: `messages` (Messages), `calendar` (Calendar), `overview` (Posts and FileScanning),
  `gallery` (Gallery), `documents` (Documents) and `presence` (Presence). An album's
  notifications (Album) are counted under no part.
