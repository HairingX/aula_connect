"""Reading Aula's answer to presence.getPresenceConfigurationByChildIds into the model."""

from typing import List

from ..responses.get_presence_configuration_by_child_ids_response import (
    AulaChildPresenceConfigurationData,
    AulaGetPresenceConfigurationByChildIdsResponse,
)
from ..unknown import AulaUnknown
from .aula_open_enums import PRESENCE_PERMISSION
from .aula_parser import AulaParser
from .aula_presence_models import AulaPresenceConfiguration, AulaPresencePermission

GUARDIAN_DASHBOARD = "guardian_dashboard"
"""The dashboard a guardian sees, as Aula names it."""


class AulaPresenceParser(AulaParser):
    """Reads what a guardian may do in the presence module."""

    @staticmethod
    def parse_response(data: AulaGetPresenceConfigurationByChildIdsResponse) -> List[AulaPresenceConfiguration]:
        """Each child's configuration in Aula's answer."""
        return [AulaPresenceParser.parse_configuration(child) for child in data["data"]]

    @staticmethod
    def parse_configuration(data: AulaChildPresenceConfigurationData) -> AulaPresenceConfiguration:
        """A child's configuration on the guardian's dashboard, and the ways it may go home."""
        configuration = data.get("presenceConfiguration") or {}
        settings = configuration.get("dashboardModuleSettings") or []
        guardian = next((setting for setting in settings if setting.get("presenceDashboardContext") == GUARDIAN_DASHBOARD), None)
        modules: dict[str, AulaPresencePermission | AulaUnknown] = {
            AulaPresenceParser._parse_str(module.get("moduleType")): PRESENCE_PERMISSION.read(AulaPresenceParser._parse_str(module.get("permission")))
            for module in ((guardian or {}).get("presenceModules") or [])
        }
        parse = AulaPresenceParser._parse_bool
        return AulaPresenceConfiguration(
            child_id=AulaPresenceParser._parse_int(data.get("uniStudentId")),
            modules=modules,
            pickup=parse(configuration.get("pickup")),
            go_home_with=parse(configuration.get("goHomeWith")),
            self_decider=parse(configuration.get("selfDecider")),
            send_home=parse(configuration.get("sendHome")),
        )
