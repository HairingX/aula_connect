"""Reading the children's groups and the groups' contact lists into the models."""

from typing import Dict, List, TypedDict

from ..responses.get_contacts_response import (
    AulaContactAddressData,
    AulaContactData,
    AulaGetContactlistResponse,
    AulaGetGroupsByContextResponse,
)
from .aula_contact_models import AulaContact, AulaContactChild, AulaContactGuardian, AulaGroup
from .aula_parser import AulaParser


class _Reach(TypedDict):
    address: str | None
    home_phone: str | None
    mobile_phone: str | None
    work_phone: str | None
    email: str | None


class AulaContactParser(AulaParser):
    """Reads the groups and the contact lists."""

    @staticmethod
    def parse_groups_response(data: AulaGetGroupsByContextResponse) -> Dict[int, List[AulaGroup]]:
        """The groups in Aula's answer, by the child's profile id, each child's in Aula's order."""
        parse = AulaContactParser
        found: Dict[int, List[AulaGroup]] = {}
        for child in data.get("data") or []:
            profile_id = child.get("profileId")
            if not isinstance(profile_id, int):
                continue
            found[profile_id] = [
                AulaGroup(
                    id=group_id,
                    name=parse._parse_str(group.get("name")),
                    institution_code=parse._parse_str(group.get("institutionCode")),
                    default=group.get("showAsDefault") is True,
                )
                for group in child.get("groups") or []
                if isinstance(group_id := group.get("id"), int)
            ]
        return found

    @staticmethod
    def parse_contacts_response(data: AulaGetContactlistResponse) -> List[AulaContact]:
        """The people in Aula's answer, in its order; how to reach one is left out where Aula says
        the user may not see it."""
        return [
            AulaContactParser.parse_contact(contact)
            for contact in data.get("data") or []
            if isinstance(contact.get("id"), int)
        ]

    @staticmethod
    def parse_contact(contact: AulaContactData) -> AulaContact:
        """A person of a contact list: a guardian with their children, or a child with their guardians."""
        parse = AulaContactParser
        return AulaContact(
            id=parse._parse_int(contact.get("id")),
            name=parse._parse_str(contact.get("fullName")),
            first_name=parse._parse_str(contact.get("firstName")),
            role=parse._parse_str(contact.get("role")),
            **parse._reach(contact),
            children=[
                AulaContactChild(
                    id=related_id,
                    name=parse._parse_str(related.get("fullName")),
                    first_name=parse._parse_str(related.get("firstName")),
                    relation=parse._parse_str(related.get("relation")),
                    picture_url=parse._parse_picture_url(related.get("profilePicture")),
                )
                for related in contact.get("relations") or []
                if isinstance(related_id := related.get("id"), int) and related.get("role") == "child"
            ],
            guardians=[
                AulaContactGuardian(
                    id=related_id,
                    name=parse._parse_str(related.get("fullName")),
                    first_name=parse._parse_str(related.get("firstName")),
                    relation=parse._parse_str(related.get("relation")),
                    **parse._reach(related),
                    picture_url=parse._parse_picture_url(related.get("profilePicture")),
                )
                for related in contact.get("relations") or []
                if isinstance(related_id := related.get("id"), int) and related.get("role") == "guardian"
            ],
            picture_url=parse._parse_picture_url(contact.get("profilePicture")),
        )

    @staticmethod
    def _reach(contact: AulaContactData) -> _Reach:
        """How to reach someone, each way None where Aula says the user may not see it or has none."""
        shown = contact.get("currentUserCanViewContactInformation") is not False
        return {
            "address": AulaContactParser._address(contact.get("address")) if shown else None,
            "home_phone": (contact.get("homePhoneNumber") or None) if shown else None,
            "mobile_phone": (contact.get("mobilePhoneNumber") or None) if shown else None,
            "work_phone": (contact.get("workPhoneNumber") or None) if shown else None,
            "email": (contact.get("email") or None) if shown else None,
        }

    @staticmethod
    def _address(address: AulaContactAddressData | None) -> str | None:
        if not address or not address.get("street"):
            return None
        place = " ".join(str(part) for part in (address.get("postalCode"), address.get("postalDistrict")) if part)
        return ", ".join(part for part in (address.get("street") or "", place) if part)
