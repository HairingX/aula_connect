"""The models of Aula's data, and the parsers that read them from Aula's answers."""

from .constants import AulaCalendarEventType, AulaWeeklyPlanTaskType
from ..unknown import AulaUnknown, unknown_values
from .aula_calendar_models import AulaEventResponse, AulaLessonStatus
from .aula_message_thread_models import AulaMessageType
from .aula_open_enums import OPEN_ENUMS, OpenEnum, known_value
from .aula_parser import parse_person_label
from .aula_post_models import AulaOpeningHoursType
from .aula_presence_models import sick_route_of

from .aula_birthday_parser import AulaBirthdayParser
from .aula_calendar_parser import AulaCalendarParser
from .aula_event_detail_parser import AulaEventDetailParser
from .aula_message_thread_parser import AulaMessageThreadParser
from .aula_notification_parser import AulaNotificationParser
from .aula_presence_parser import AulaPresenceParser
from .aula_presence_plan_parser import AulaPresencePlanParser
from .aula_profile_parser import AulaProfileParser
from .aula_post_parser import AulaPostParser
from .aula_contact_parser import AulaContactParser
from .aula_gallery_parser import AulaGalleryParser
from .aula_vacation_parser import AulaVacationParser
from .aula_weekly_plan_parser import AulaWeeklyPlanParser
from .aula_easyiq_weekplan_parser import AulaEasyiqWeekplanParser
from .aula_newsletter_parser import AulaNewsletterParser

from .aula_birthday_models import (
    AulaBirthdayEvent,
)
from .aula_calendar_models import (
    AulaCalendarEvent,
    AulaCalendarEventLesson,
    AulaCalendarEventLessonParticipant,
    AulaCalendarEventResource,
    AulaCalendarEventTimeSlot,
    AulaCalendarEventTimeSlotEntry,
    AulaCalendarEventTimeSlotEntryAnswer,
    AulaCalendarEventTimeSlotEntryIndex,
)
from .aula_event_detail_models import (
    AulaEventBooking,
    AulaEventDetail,
    AulaEventInvitation,
    AulaEventTime,
    AulaEventTimeSlot,
    EVENT_ANSWERS,
    PARTICIPANTS_MAX,
)
from .aula_message_thread_models import (
    AulaMessage,
    AulaMessageText,
    AulaMessageThread,
    AulaMessageThreadPage,
    AulaThreadRecipient,
    AulaThreadRegardingChild,
)
from .aula_notification_models import(
    AulaNotification,
    AulaNotificationBase,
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
    AulaTaggedInMediaNotification,
    NotificationArea,
    NotificationModule,
    NotificationType,
    NotificationEventType,
    AREA_MODELS,
    MODULE_AREAS,
    NOTIFICATION_MODELS,
    AULA_NOTIFICATION_TYPES,
    notification_model,
    opened_album,
    shown_media,
    shown_media_id,
    tagged_media_id,
    twin_key,
)
from .aula_presence_models import (
    AulaPresenceActivityType,
    AulaPresenceConfiguration,
    AulaPresenceModuleType,
    AulaPresencePermission,
    AulaPresenceStatus,
    AulaSickReportCheck,
    AulaSickReportRoute,
)
from .aula_presence_plan_models import (
    AulaGoHomeWithChild,
    AulaPickupResponsibles,
    AulaPickupSuggestion,
    AulaPresencePlan,
    AulaPresencePlanChange,
    AulaPresencePlanOverlap,
    AulaRelatedPerson,
    AulaRepeatPattern,
    AulaSpareTimeActivity,
)
from .aula_contact_models import (
    AulaContact,
    AulaContactChild,
    AulaContactGuardian,
    AulaGroup,
)
from .aula_gallery_models import (
    AulaAlbum,
    AulaAlbumMedia,
    AulaMedia,
)
from .aula_post_models import (
    AulaClosedDay,
    AulaOpeningDay,
    AulaPost,
    AulaMediaType,
    AulaPostAttachment,
    AulaPosts,
)
from .aula_vacation_models import (
    AulaVacation,
    AulaVacationDay,
    AulaVacationRequest,
    AulaVacationRequestDetail,
)
from .aula_profile_models import (
    AulaChildProfile,
    AulaDailyOverview,
    AulaInstitutionGroup,
    AulaInstitutionProfile,
    AulaLocation,
    AulaLoginData,
    AulaProfile,
    AulaProfilePicture,
    AulaProfileRelation,
    AulaToken,
    AulaWidget,
)
from .aula_weekly_plan_models import(
    AulaWeeklyPlan,
    AulaDailyPlan,
    AulaDailyPlanTask
)
from .aula_easyiq_weekplan_models import (
    AulaEasyiqWeeklyPlan,
    AulaEasyiqDailyPlan,
    AulaEasyiqEvent,
)
from .aula_newsletter_models import (
    AulaNewsletter,
    AulaWeeklyNewsletter,
)

# Add other imports here as needed

__all__ = [
    #constants
    'AulaCalendarEventType',

    #parsers
    'AulaBirthdayParser',
    'AulaCalendarParser',
    'AulaEventDetailParser',
    'AulaMessageThreadParser',
    'AulaNotificationParser',
    'AulaPresenceParser',
    'AulaPresencePlanParser',
    'AulaProfileParser',
    'AulaPostParser',
    'AulaContactParser',
    'AulaGalleryParser',
    'AulaVacationParser',
    'AulaWeeklyPlanParser',
    'AulaEasyiqWeekplanParser',
    'AulaNewsletterParser',

    #models
    #birthday
    'AulaBirthdayEvent',
    #calendar
    'AulaCalendarEvent',
    'AulaCalendarEventLesson',
    'AulaCalendarEventLessonParticipant',
    'AulaCalendarEventResource',
    'AulaCalendarEventTimeSlot',
    'AulaCalendarEventTimeSlotEntry',
    'AulaCalendarEventTimeSlotEntryAnswer',
    'AulaCalendarEventTimeSlotEntryIndex',
    'AulaEventBooking',
    'AulaEventDetail',
    'AulaEventInvitation',
    'AulaEventTime',
    'AulaEventTimeSlot',
    'EVENT_ANSWERS',
    'PARTICIPANTS_MAX',
    #message
    'AulaMessage',
    'AulaMessageText',
    'AulaMessageThread',
    'AulaMessageThreadPage',
    'AulaThreadRecipient',
    'AulaThreadRegardingChild',
    #notification
    'AulaNotification',
    'AulaNotificationBase',
    'AulaAdministrationNotification',
    'AulaAlbumNotification',
    'AulaCalendarEventNotification',
    'AulaDocumentNotification',
    'AulaFileScanningNotification',
    'AulaGalleryNotification',
    'AulaMessageNotification',
    'AulaPostNotification',
    'AulaPresenceNotification',
    'AulaScheduleNotification',
    'AulaTaggedInMediaNotification',
    'NotificationArea',
    'NotificationModule',
    'NotificationType',
    'NotificationEventType',
    'AREA_MODELS',
    'MODULE_AREAS',
    'NOTIFICATION_MODELS',
    'AULA_NOTIFICATION_TYPES',
    'notification_model',
    'opened_album',
    'shown_media',
    'shown_media_id',
    'tagged_media_id',
    'twin_key',
    #presence
    'AulaPresenceActivityType',
    'AulaPresenceConfiguration',
    'AulaPresenceModuleType',
    'AulaPresencePermission',
    'AulaPresenceStatus',
    'AulaSickReportCheck',
    'AulaSickReportRoute',
    #presence plans
    'AulaGoHomeWithChild',
    'AulaPickupResponsibles',
    'AulaPickupSuggestion',
    'AulaPresencePlan',
    'AulaPresencePlanChange',
    'AulaPresencePlanOverlap',
    'AulaRelatedPerson',
    'AulaRepeatPattern',
    'AulaSpareTimeActivity',
    #posts
    'AulaClosedDay',
    'AulaOpeningDay',
    'AulaAlbum',
    'AulaContact',
    'AulaContactChild',
    'AulaContactGuardian',
    'AulaGroup',
    'AulaAlbumMedia',
    'AulaMedia',
    'AulaPost',
    'AulaMediaType',
    'AulaPostAttachment',
    'AulaPosts',
    #vacation
    'AulaVacation',
    'AulaVacationDay',
    'AulaVacationRequest',
    'AulaVacationRequestDetail',
    #profile
    'AulaChildProfile',
    'AulaDailyOverview',
    'AulaInstitutionGroup',
    'AulaInstitutionProfile',
    'AulaLocation',
    'AulaLoginData',
    'AulaProfile',
    'AulaProfilePicture',
    'AulaProfileRelation',
    'AulaToken',
    'AulaWidget',
    #weekly_plan (Meebook)
    'AulaWeeklyPlan',
    'AulaDailyPlan',
    'AulaDailyPlanTask',
    #easyiq_weekplan
    'AulaEasyiqWeeklyPlan',
    'AulaEasyiqDailyPlan',
    'AulaEasyiqEvent',
    #newsletter (MinUddannelse)
    'AulaNewsletter',
    'AulaWeeklyNewsletter',

    #enumerations read from Aula, and their unknown values
    'AulaWeeklyPlanTaskType',
    'AulaOpeningHoursType',
    'AulaLessonStatus',
    'AulaEventResponse',
    'AulaMessageType',
    'AulaUnknown',
    'OPEN_ENUMS',
    'OpenEnum',
    'known_value',
    'unknown_values',
    'parse_person_label',
    'sick_route_of',
]
