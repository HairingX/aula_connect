"""Reading Aula's answer to calendar.getEventById into the model."""

from datetime import date
from typing import Any, List, cast

from ..responses.get_event_by_id_response import (
    AulaEventDetailAnswerData,
    AulaEventDetailData,
    AulaEventDetailResourceData,
    AulaEventDetailTimeSlotData,
    AulaEventInviteeData,
    AulaGetEventByIdResponse,
)
from .aula_calendar_models import AulaCalendarEventTimeSlotEntryIndex
from .aula_event_detail_models import AulaEventBooking, AulaEventDetail, AulaEventInvitation, AulaEventTime, AulaEventTimeSlot
from .aula_open_enums import EVENT_RESPONSE, EVENT_TYPE
from .aula_parser import AulaParser


class AulaEventDetailParser(AulaParser):
    """Reads an event as Aula tells it alone."""

    @staticmethod
    def parse_response(data: AulaGetEventByIdResponse) -> AulaEventDetail:
        """The event in Aula's answer."""
        return AulaEventDetailParser.parse_event(data["data"])

    @staticmethod
    def parse_event(data: AulaEventDetailData) -> AulaEventDetail:
        """An event as Aula tells it alone."""
        parse = AulaEventDetailParser
        creator = data.get("creator") or {}
        time_slot = data.get("timeSlot")
        per_time = parse._parse_nullable_int_safe((time_slot or {}).get("numberOfParticipantsPerTimeSlot"))
        per_time = per_time if per_time is not None and per_time > 0 else 1
        time_slots = parse._time_slots(time_slot, per_time)
        return AulaEventDetail(
            id=parse._parse_int(data.get("id")),
            title=parse._parse_str(data.get("title")),
            type=EVENT_TYPE.read(parse._parse_str(data.get("type"))),
            all_day=parse._parse_bool(data.get("allDay")),
            start_datetime=parse._parse_datetime(data.get("startDateTime"), fix_timezone=False),
            end_datetime=parse._parse_datetime(data.get("endDateTime"), fix_timezone=False),
            description_html=parse._parse_str((data.get("description") or {}).get("html")),
            institution_name=parse._parse_str(data.get("institutionName")),
            location=parse._location(data.get("primaryResource"), data.get("primaryResourceText")),
            creator_name=parse._parse_str(creator.get("name")),
            creator_role=parse._parse_str(creator.get("institutionRole")),
            co_organizer_names=[parse._parse_str(organizer["instProfile"].get("fullName")) for organizer in data.get("coOrganizers", [])],
            invited_group_names=[parse._parse_str(invited["group"].get("name")) for invited in data.get("inviteeGroups", [])],
            invitations=[parse._invitation(invitee) for invitee in data.get("invitees", [])],
            response_required=parse._parse_bool(data.get("responseRequired")),
            response_deadline=parse._parse_nullable_datetime(data.get("responseDeadline"), fix_timezone=False),
            deadline_exceeded=parse._parse_bool(data.get("isDeadlineExceeded")),
            attachment_count=len(data.get("attachments", [])),
            private=parse._parse_bool(data.get("private")),
            deleted=parse._parse_bool(data.get("isDeleted")),
            bookings=parse._bookings(time_slot),
            has_time_slots=time_slot is not None,
            time_slots=time_slots,
            participants_per_time=per_time,
            asks_participants=data.get("doRequestNumberOfParticipants") is True,
            max_participants=parse._parse_nullable_int_safe(data.get("maximumNumberOfParticipants")),
            actual_participants=parse._parse_nullable_int_safe(data.get("actualNumberOfParticipants")),
            can_answer_for_series=data.get("canAnswerForSeries") is True,
            repeating=data.get("repeating") is not None,
            occurrence_date=parse._day(data.get("occurrenceDate")),
        )

    @staticmethod
    def _invitation(invitee: AulaEventInviteeData) -> AulaEventInvitation:
        parse = AulaEventDetailParser
        return AulaEventInvitation(
            institution_profile_id=parse._parse_int(invitee["instProfile"].get("id")),
            response=EVENT_RESPONSE.read(parse._parse_str(invitee.get("responseType"))),
            answered_at=parse._parse_nullable_datetime(invitee.get("responseDateTime"), fix_timezone=False),
            role=parse._parse_str(invitee["instProfile"].get("role")),
            adults=parse._parse_nullable_int_safe(invitee.get("numberOfAdultParticipants")),
            children=parse._parse_nullable_int_safe(invitee.get("numberOfChildParticipants")),
        )

    @staticmethod
    def _day(value: Any) -> date | None:
        """The day a value Aula sends as a date, or a date and time, begins with; None for anything else."""
        if not isinstance(value, str):
            return None
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None

    @staticmethod
    def _location(resource: AulaEventDetailResourceData | None, text: str | None) -> str | None:
        # Aula's portal shows a resource by its display name, and the text only without one.
        if resource and resource.get("displayName"):
            return AulaEventDetailParser._parse_str(resource.get("displayName"))
        return text or None

    @staticmethod
    def _profile_id(answer: AulaEventDetailAnswerData, key: str) -> int | None:
        profile: Any = answer.get(key)
        if not isinstance(profile, dict):
            return None
        return AulaEventDetailParser._parse_nullable_int_safe(cast(dict[str, Any], profile).get("id"))

    @staticmethod
    def _bookings(data: AulaEventDetailTimeSlotData | None) -> List[AulaEventBooking]:
        """Each time booked for a child; an answer naming no child, as a time blocked, is none."""
        parse = AulaEventDetailParser
        bookings: List[AulaEventBooking] = []
        for slot in (data or {}).get("timeSlots", []):
            times = [
                AulaCalendarEventTimeSlotEntryIndex(
                    start_datetime=parse._parse_datetime(index.get("startTime"), fix_timezone=False),
                    end_datetime=parse._parse_datetime(index.get("endTime"), fix_timezone=False),
                )
                for index in slot.get("timeSlotIndexes", [])
            ]
            location = parse._location(slot.get("primaryResource"), slot.get("primaryResourceText"))
            for answer in slot.get("answers", []):
                index = parse._parse_int(answer.get("selectedTimeSlotIndex"))
                child = parse._profile_id(answer, "concerningProfile")
                if child is not None and 0 <= index < len(times):
                    bookings.append(
                        AulaEventBooking(
                            concerning_profile_id=child,
                            institution_profile_id=parse._profile_id(answer, "instProfile"),
                            time=times[index],
                            location=location,
                        )
                    )
        return bookings

    @staticmethod
    def _time_slots(data: AulaEventDetailTimeSlotData | None, per_time: int) -> List[AulaEventTimeSlot]:
        parse = AulaEventDetailParser
        slots: List[AulaEventTimeSlot] = []
        for slot in (data or {}).get("timeSlots", []):
            answers = slot.get("answers", [])
            times: List[AulaEventTime] = []
            for index, entry in enumerate(slot.get("timeSlotIndexes", [])):
                here = [answer for answer in answers if parse._parse_int(answer.get("selectedTimeSlotIndex")) == index]
                # Aula's portal counts a time's answers once for each child, and a blocking once for each answer.
                taken = {
                    ("child", child) if (child := parse._profile_id(answer, "concerningProfile")) is not None else ("answer", parse._parse_int(answer.get("id")))
                    for answer in here
                }
                # Aula's portal takes an answer naming the child as its time, whoever booked it or blocked it.
                booked_for = [child for answer in here if (child := parse._profile_id(answer, "concerningProfile")) is not None]
                times.append(
                    AulaEventTime(
                        index=index,
                        start_datetime=parse._parse_datetime(entry.get("startTime"), fix_timezone=False),
                        end_datetime=parse._parse_datetime(entry.get("endTime"), fix_timezone=False),
                        free=max(per_time - len(taken), 0),
                        blocked=any(answer.get("instProfile") is None for answer in here),
                        booked_for=list(dict.fromkeys(booked_for)),
                    )
                )
            slots.append(
                AulaEventTimeSlot(
                    id=parse._parse_int(slot.get("id")),
                    times=times,
                    location=parse._location(slot.get("primaryResource"), slot.get("primaryResourceText")),
                )
            )
        return slots
