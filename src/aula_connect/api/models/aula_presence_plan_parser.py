"""Reading Aula's planned coming and going, and who may fetch a child, into the models."""

from datetime import date, time
from typing import Any, List

from ..responses.get_pickup_responsibles_response import AulaGetGoHomeWithListResponse, AulaGetPickupResponsiblesResponse
from ..responses.get_presence_templates_response import (
    AulaDayTemplateData,
    AulaGetOverlappingPresenceTemplatesResponse,
    AulaGetPresenceTemplatesResponse,
)
from .aula_parser import AulaParser
from .aula_presence_models import AulaPresenceActivityType
from .aula_presence_plan_models import (
    AulaGoHomeWithChild,
    AulaPickupResponsibles,
    AulaPickupSuggestion,
    AulaPresencePlan,
    AulaPresencePlanOverlap,
    AulaRelatedPerson,
    AulaRepeatPattern,
    AulaSpareTimeActivity,
)


class AulaPresencePlanParser(AulaParser):
    """Reads the children's planned days, the overlap of a repeating plan, and who may fetch a child."""

    @staticmethod
    def parse_plans_response(data: AulaGetPresenceTemplatesResponse) -> List[AulaPresencePlan]:
        """Every child's planned days in Aula's answer, a child's in Aula's order."""
        weeks = (data.get("data") or {}).get("presenceWeekTemplates") or []
        return [
            AulaPresencePlanParser.parse_plan(AulaPresencePlanParser._parse_int((week.get("institutionProfile") or {}).get("id")), day)
            for week in weeks
            for day in week.get("dayTemplates") or []
        ]

    @staticmethod
    def parse_plan(child_id: int, data: AulaDayTemplateData) -> AulaPresencePlan:
        """The child's plan for one day; a way home or a repeat Aula names otherwise is taken as none."""
        parse = AulaPresencePlanParser
        activity = parse._parse_nullable_int_safe(data.get("activityType"))
        pattern = parse._parse_str(data.get("repeatPattern"))
        spare = data.get("spareTimeActivity")
        return AulaPresencePlan(
            id=parse._parse_nullable_int(data.get("id")),
            child_id=child_id,
            day=parse._parse_date(data.get("byDate")),
            activity_type=None if activity is None or activity not in set(AulaPresenceActivityType) else AulaPresenceActivityType(activity),
            entry_time=parse._clock(data.get("entryTime")),
            exit_time=parse._clock(data.get("exitTime")),
            exit_with=data.get("exitWith") or None,
            self_decider_start=parse._clock(data.get("selfDeciderStartTime")),
            self_decider_end=parse._clock(data.get("selfDeciderEndTime")),
            comment=data.get("comment") or None,
            spare_time_activity=None if not spare else AulaSpareTimeActivity(
                start_time=parse._clock(spare.get("startTime")),
                end_time=parse._clock(spare.get("endTime")),
                comment=spare.get("comment") or None,
            ),
            repeat_pattern=AulaRepeatPattern(pattern) if pattern in set(AulaRepeatPattern) else None,
            repeat_from=parse._day(data.get("repeatFromDate")),
            repeat_to=parse._day(data.get("repeatToDate")),
            on_vacation=parse._parse_bool(data.get("isOnVacation")),
            default_entry_time=parse._parse_bool(data.get("isDefaultEntryTime")),
            default_exit_time=parse._parse_bool(data.get("isDefaultExitTime")),
            outside_opening_hours=parse._parse_bool(data.get("isPlannedTimesOutsideOpeningHours")),
        )

    @staticmethod
    def parse_overlap_response(data: AulaGetOverlappingPresenceTemplatesResponse) -> AulaPresencePlanOverlap | None:
        """The period a repeating plan would overlap; None where Aula tells none."""
        overlap = data.get("data")
        start = AulaPresencePlanParser._day((overlap or {}).get("startDate"))
        if start is None:
            return None
        return AulaPresencePlanOverlap(start=start, end=AulaPresencePlanParser._day((overlap or {}).get("endDate")))

    @staticmethod
    def parse_pickup_responsibles_response(data: AulaGetPickupResponsiblesResponse) -> List[AulaPickupResponsibles]:
        """Who may fetch each child in Aula's answer."""
        parse = AulaPresencePlanParser
        return [
            AulaPickupResponsibles(
                child_id=parse._parse_int(child.get("uniStudentId")),
                related_persons=[
                    AulaRelatedPerson(
                        name=parse._parse_str(person.get("name")),
                        relation=person.get("relation") or None,
                        institution_profile_id=parse._parse_nullable_int(person.get("institutionProfileId")),
                    )
                    for person in child.get("relatedPersons") or []
                ],
                suggestions=[
                    AulaPickupSuggestion(
                        id=parse._parse_int(suggestion.get("id")),
                        name=parse._parse_str(suggestion.get("pickupName")),
                        child_id=parse._parse_int(suggestion.get("uniStudentId") or child.get("uniStudentId")),
                    )
                    for suggestion in child.get("pickupSuggestions") or []
                ],
            )
            for child in data["data"]
        ]

    @staticmethod
    def parse_go_home_with_response(data: AulaGetGoHomeWithListResponse) -> List[AulaGoHomeWithChild]:
        """The children a child may go home with, in Aula's order; one without a name is left out."""
        parse = AulaPresencePlanParser
        return [
            AulaGoHomeWithChild(name=parse._parse_str(child.get("fullName")), main_group=child.get("mainGroup") or None)
            for child in data.get("data") or []
            if child.get("fullName")
        ]

    @staticmethod
    def _day(value: Any) -> date | None:
        """A date, None for none or an empty text."""
        return AulaPresencePlanParser._parse_nullable_date(value or None)

    @staticmethod
    def _clock(value: Any) -> time | None:
        """A time of day, None for none or an empty text."""
        return AulaPresencePlanParser._parse_nullable_time(value or None, fix_timezone=False)
