"""The groups the children are in, and the contact lists of those groups."""

from dataclasses import dataclass, field
from typing import List


@dataclass
class AulaGroup:
    """A group a child is in, such as a class or an after-school club."""
    id: int
    name: str
    institution_code: str
    default: bool
    """Whether Aula's portal shows it first, as the child's own class."""


@dataclass
class AulaContactChild:
    """A child of a contact, as the contact list tells it."""
    id: int
    name: str
    first_name: str
    relation: str
    """What the contact is to the child, in Aula's words, such as `Mor` (mother); empty where Aula does not say."""
    picture_url: str | None = None
    """Where their picture is, for a while: Aula's links expire; None where they have none."""


@dataclass
class AulaContactGuardian:
    """A guardian of a child of a contact list, with what they have let Aula show of how to reach them."""
    id: int
    name: str
    first_name: str
    relation: str
    """What the guardian is to the child, in Aula's words, such as `Mor` (mother); empty where Aula does not say."""
    address: str | None
    """The street, the postal code and the district on one line."""
    home_phone: str | None
    mobile_phone: str | None
    work_phone: str | None
    email: str | None
    picture_url: str | None = None
    """Where their picture is, for a while: Aula's links expire; None where they have none."""


@dataclass
class AulaContact:
    """A person of a group's contact list, with what they have let Aula show of how to reach them."""
    id: int
    name: str
    first_name: str
    role: str
    """Their role in Aula: "guardian", "child" or "employee"."""
    address: str | None
    """The street, the postal code and the district on one line."""
    home_phone: str | None
    mobile_phone: str | None
    work_phone: str | None
    email: str | None
    children: List[AulaContactChild]
    """A guardian's children, as the list of guardians tells them."""
    guardians: List[AulaContactGuardian] = field(default_factory=lambda: list[AulaContactGuardian]())
    """A child's guardians, as the list of children tells them."""
    picture_url: str | None = None
    """Where their picture is, for a while: Aula's links expire; None where they have none."""
