"""Client for the Danish school platform Aula: MitID login, and the children's data as typed models."""

from importlib.metadata import PackageNotFoundError, version

from .anomaly import Anomaly, AnomalyKind
from .api.models.aula_open_enums import known_value
from .api.models.aula_parser import set_time_zone
from .api.unknown import AulaUnknown, unknown_values
from .client import AulaClient
from .login import AulaLoginClient

try:
    __version__ = version("aula_connect")
except PackageNotFoundError:  # pragma: no cover - only in a checkout that is not installed
    __version__ = "0.0.0"

__all__ = ["Anomaly", "AnomalyKind", "AulaClient", "AulaLoginClient", "AulaUnknown", "__version__", "known_value", "set_time_zone", "unknown_values"]
