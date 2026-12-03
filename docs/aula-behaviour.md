# What Aula was found to do

What Aula does that its answers alone do not tell, each finding with its date, its source and
whether it is proven. The sources are a guardian's diagnostics (pseudonymised answers that never
leave the machine they were taken on) and the scripts of Aula's own web app, which
`www.aula.dk/portal/` serves without a login. No value from an answer is written here.

Read this before assuming anything about how Aula behaves, and add every new finding to it.

## Reading

| Finding | Date | Source | Status |
| --- | --- | --- | --- |
| Reading `posts.getAllPosts` moves `profileLastSeenPostDate` to the moment it is read. The notifications of the posts stay, and the posts stay unread in Aula's app. | 2026-11-27, 2026-12-01 (twice) | diagnostics, `read_marks` | proven (three measurements) |
| Reading the threads (`messaging.getThreads`) or the notifications (`notifications.getNotificationsForActiveProfile`) changes no mark of what was seen. | 2026-11-27, 2026-12-01 | diagnostics, `read_marks` | proven |
| Whether reading one post alone (`posts.getById`) deletes its notifications is not known; nothing that reads everything asks it until it is. | 2026-12-01 | – | open |
| An album's pictures are asked with the children's institution profile ids alone in `filterInstProfileIds`. | 2026-12-01 | web app, `getFilterInstProfileIds` | proven |

## Threads

| Finding | Date | Source | Status |
| --- | --- | --- | --- |
| A thread has its own read mark (`read`, `lastReadMessageId`). "Markér som ulæst" sets it with `messaging.updateSubscriptionStatus`, after which the web app reads the notifications again. The body is the thread's `subscriptionId`, from the list of threads, in `subscriptionIds`, and `status` `Unread`, or `Read` to undo it, and nothing else. | 2026-12-01, 2026-12-02 | web app | proven |
| Each thread in `messaging.getThreads` carries `lastReadMessageId`, the newest message the guardian has read. Aula's web app opens a thread at its newest message and draws a line saying "Ulæst" under that message, where it is not the newest; with more than 4 unread messages out of sight, a banner takes the reader up to the line. | 2026-12-02 | web app (`firstUnreadMessage`, `unreadFromHere`); diagnostics, the field in the answers | proven |
| The list of threads is read a page at a time. The web app reads `messaging.getThreads` with `page` 0 first, and asks the next page, `page` one higher, when the foot of the list comes into view, while the page before said `moreMessagesExist` and no page is being read; it shows a spinner while it reads and "Der er ikke flere beskeder" once none is left. A thread already in the list is left out of a page added. | 2026-12-03 | web app (`LOAD_MORE_SUBSCRIPTIONS`, `MUTATE_APPEND_SUBSCRIPTIONS`, `onBottomReached`, `MESSAGE_NO_MORE_THREADS`) | proven |
| Whether reading a thread's messages (`messaging.getMessagesForThread`) moves its read mark is not known. | 2026-12-02 | – | open |
| Marking a thread unread makes Aula add a `NewMessagePrivateInbox` notification for it, though no message came. | 2026-12-01 | diagnostics, before and after | proven |
| A message's `attachments` each carry a `name`, a `status` (`pending`, `available` or `unavailable`) and one of `file` (its `url`), `media` (a picture or a video, its `file.url` and thumbnails), `link` (a `url` elsewhere, such as OneDrive or Google Drive) and `document` (one of Aula's own documents). The web app opens one only while it is `available`: a file or a picture at its `url`, a link after warning that it leaves Aula, a document in Aula's own document view where the guardian may see it, and a deleted document says it was deleted. | 2026-12-02 | web app (`onAttachmentClick`, `getAttachmentTitle`); diagnostics, the fields in the answers | proven; no link or document seen in the diagnostics |
| A notification of a message carries the message's text (`messageText`) and its sender's name. | 2026-11-27 | diagnostics | proven |

## Pictures

| Finding | Date | Source | Status |
| --- | --- | --- | --- |
| A new album gives one `Gallery` / `MediaAddedToAlbum` notification with an empty `mediaIds`. When pictures are added, the same notification (same id) gets a new `triggered`, still with an empty `mediaIds`, and each picture gets its own `Album` / `NewMedia` notification with its `mediaId`. | 2026-12-01 | diagnostics, three in a row | proven for one album of 20 pictures |
| Opening an album in Aula's app deletes its `AlbumShared` and `MediaAddedToAlbum` notifications; showing its pictures deletes the Badge `NewMedia` and `TaggedInMedia` notifications of the pictures loaded, page by page, newest first (12 of 20 at the first opening). | 2026-12-01 | web app (`removeGalleryNotification`, `clearNewMediaIndicators`); diagnostics before and after | proven |
| An album's pictures may be missing from `gallery.getMedia` in the first minutes after the album is created, while the album list already shows it. | 2026-12-01 | diagnostics | seen once, cause not proven |

## Notifications

| Finding | Date | Source | Status |
| --- | --- | --- | --- |
| Aula's web app knows 62 notification event types in 10 areas, as `docs/aula-notifications.md` lists. | 2026-12-01 | web app | proven |
| The web app deletes a notification together with the other notification sharing the first two `:`-parts of its id, the same item as Badge and Alert. | 2026-12-01 | web app, `deleteSelectedNotifications` | proven |
| "Ryd notifikationer fra" clears per module with `notifications.deleteBadgeNotificationByModule`: `messages`, `calendar`, `overview` (the Posts and FileScanning areas), `gallery` (the Gallery area alone), `documents` and `presence`, after the warning "Du er ved at ryde ALLE notifikationer for de valgte områder." | 2026-12-01 | web app | proven |
| Clearing Galleri (`deleteBadgeNotificationByModule` with `gallery`) deletes the Album area's `NewMedia` badges too: after it, the unseen pictures were no longer unseen. The web app counts only the Gallery area under Galleri, which tells how the portal counts, not what Aula's server deletes. | 2026-12-01, 2026-12-02 | web app; the owner's test of clearing Galleri | proven |
| Every unread indicator of the web app counts Badge notifications alone (`notificationType` Badge): the badges on its menu and widgets, the unread messages, presence, documents, a post's new mark and its comments. Alert notifications feed only the bell list. Aula clears by Badge, so an Alert can outlive its Badge. | 2026-12-01 | web app (`calculateBadges`, `getWidgetBadgeCount`, `messageNotifications`, `isNew`) | proven |
| Only Badge notifications have been seen; no Alert. | 2026-11-27 to 2026-12-01 | diagnostics | seen |
| `relatedChildInstitutionProfileId` and `relatedChildName` have been empty in every notification seen. | 2026-11-27 to 2026-12-01 | diagnostics | seen |

## Calendar

| Finding | Date | Source | Status |
| --- | --- | --- | --- |
| An event read with `calendar.getEventById` lists its invitees (`invitees[].instProfile`, with the role `child` or `guardian`); a parental meeting listed the guardian's child among them, with `timeSlot.childRequired`. So the event tells which child it concerns where its notification does not. | 2026-12-01 | diagnostics | proven for one parental meeting |

## Komme/gå

| Finding | Date | Source | Status |
| --- | --- | --- | --- |
| A guardian's plans for coming and going (Komme/gå, the tab "Tider") are read with `presence.getPresenceTemplates`, a week at a time: `filterInstitutionProfileIds[]` the children, `fromDate` the ISO week's Monday and `toDate` its Sunday. Each child's `dayTemplates` lists its days, Monday to Friday, each with the id of the plan it is part of, its way home, its times, its comment, its spare time activity (`startTime`, `endTime`, `comment`) and its repeat (`repeatPattern`, `repeatFromDate`, `repeatToDate`). Times come back as `HH:MM:SS`. | 2026-12-03 | Aula's web app scripts (`LOAD_PRESENCE_TIMES`) | proven; whether a day without a plan is listed is not known |
| A plan is saved with `presence.updatePresenceTemplate`, for one child from the day chosen, with the body `institutionProfileId`, `byDate`, `presenceActivity`, `comment` (at most 250 characters, or null), `repeatPattern` (`never`, `weekly` or `every_2_weeks`), `expiresAt` (the repeat's last day, or null for no end) and, only where a spare time activity is chosen, `spareTimeActivity` with `startDate`, `endDate` (times `HH:mm`, despite the names) and `comment`. No id is sent. | 2026-12-03 | Aula's web app scripts (`preparePresenceTemplateParams`, `UPDATE_PRESENCE_TEMPLATE`) | proven |
| `presenceActivity` is `{}` where no way home is chosen, and otherwise `activityType` and the way's own times: 0 "Hentes af" `pickup` (`entryTime`, `exitTime`, `exitWith`), 1 "Selvbestemmer" `selfDecider` (`entryTime`, `exitStartTime`, `exitEndTime`), 2 "Send hjem" `sendHome` (`entryTime`, `exitTime`) and 3 "Gå hjem med" `goHomeWith` (`entryTime`, `exitTime`, `exitWith`). `entryTime` is sent only where the guardian dashboard's `drop_off_time` is `editable`, and `exitTime` only where `pickup_times` is; otherwise null. The numbers 4 to 8 are not offered in the planner. | 2026-12-03 | Aula's web app scripts (`preparePresenceTemplateParams`, the enum of exit types) | proven |
| The ways home offered follow the child's `presenceConfiguration` booleans `pickup`, `goHomeWith`, `selfDecider` and `sendHome`; the spare time activity is offered only where `spare_time_activity` is `editable`. | 2026-12-03 | Aula's web app scripts (`MUTATE_PRESENCE_CONFIGURATIONS`) | proven |
| The web app refuses to save a plan without an entry time where it may be changed, without an exit time for ways 0, 2 and 3 where it may be changed, without `exitWith` for ways 0 and 3, with an entry not before the exit, with a self-decider interval whose end is not after its start or that starts before the entry, with a comment over 250 characters, or for a day that has passed. It plans weekdays only, from this week to a year ahead, never on a closed day, a day on vacation or outside the opening hours. | 2026-12-03 | Aula's web app scripts (`validateEditingTemplate`, the week picker) | proven |
| A day is planned, and a plan's repeat deleted, only for a child whose `hasCustodyOrExtendedAccess` is true in `getProfilesByLogin`'s `children`; a guardian without it sees the plans without a pen. The bin that deletes a repeat is drawn without that check; whether Aula refuses it is not known. | 2026-12-03 | Aula's web app scripts (`GET_HAS_CUSTODY_OR_EXTENDED_ACCESS`) | proven; Aula's refusal inferred |
| A repeat every other week falls on the weeks of the same parity, by ISO week number, as its first day ("Gentages i lige/ulige uger"). That a repeat falls on its first day's weekday alone is inferred from each day having its own plan. | 2026-12-03 | Aula's web app scripts | proven; the weekday inferred |
| One day of a series is changed alone by saving that day with `repeatPattern` `never`; the form keeps the series' end, so `expiresAt` may be sent with `never`. That Aula then lets the day override the series is inferred. | 2026-12-03 | Aula's web app scripts | proven; Aula's merge inferred |
| Before a repeat is saved, the web app asks `presence.getOverlappingPresenceTemplates` with `startDate`, `endDate` (left out where there is no end, as a null parameter is not sent), `institutionProfileId` and `repeatPattern`, and warns that the plans of the period `startDate` to `endDate`, or from `startDate` with no end, will be overwritten. That Aula answers null where nothing overlaps, and that it overwrites, is inferred from the page. | 2026-12-03 | Aula's web app scripts (`LOAD_OVERLAPPING_PRESENCE_TEMPLATES`) | proven; the null and the overwrite inferred |
| A repeat is deleted from a day on with `presence.deleteRepeatingPresenceTemplate`, the body `presentTemplateId` (Aula's spelling; the day's plan id) and `deleteFromDay`. A plan that does not repeat is never deleted, only changed. | 2026-12-03 | Aula's web app scripts (`DELETE_REPEATING_PRESENCE_TEMPLATE`) | proven |
| Who may fetch a child is read with `presence.getPickupResponsibles`, `uniStudentIds[]`: the people Aula relates to it (`relatedPersons`, "Forældre") and the names saved (`pickupSuggestions`, "Andre", each with its `id`). A name of 2 to 100 characters is saved for children with `presence.savePickupNames`, the body `uniStudentIds` and `pickupName`, and one saved is deleted with `presence.deletePickupResponsible`, the body `presencePickupSuggestionId`; the related persons are never deleted. Both need custody. | 2026-12-03 | Aula's web app scripts (`SAVE_PICKUP_RESPONSIBLES`, `DELETE_PICKUP_RESPONSIBLES`) | proven |
| The children a child may go home with are read with `presence.getGoHomeWithList`, `institutionProfileId` the child, by a guardian too; a plan names one as "fullName (mainGroup)". The field names are the page's; no answer has been seen. | 2026-12-03 | Aula's web app scripts (`LOAD_GO_HOME_WITH_LIST`) | proven; the answer's fields not seen |
| `presence.getTemplateForDate` (`childId`, `date`) and `presence.updateCheckoutActivity` are asked only by the staff's editor, never by a guardian's page. | 2026-12-03 | Aula's web app scripts (`presence_employee`) | proven |

## Logging in

| Finding | Date | Source | Status |
| --- | --- | --- | --- |
| The login check detects a new version of Aula's API (an answer of 410), a login that has expired (an answer of 403), and keeps the session the widgets log in with alive. | 2026-11-30 | git history | proven |
| When Aula itself checks a child out at night is not known. | – | – | open |
