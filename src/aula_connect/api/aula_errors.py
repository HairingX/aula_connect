"""The errors Aula's API client raises."""

class ParseError(Exception):
    """
    Exception raised when parsing the response from the server fails.
    """

class MethodRefusedError(ValueError):
    """A method of Aula's API that is not asked for the caller: one that does more than get, or
    that gets what may be marked sensitive."""

class AulaCredentialError(Exception):
    """
    Exception raised when the credentials were rejected.
    """

class AulaApiError(Exception):
    """
    Exception raised for non-credential API errors (e.g., unexpected HTTP status codes).
    Unlike AulaCredentialError, this does NOT trigger MitID re-authentication.
    """

class TabulexError(Exception):
    """Tabulex could not be logged in to, or refused or failed a request; the text holds none of its data."""

class WriteUnconfirmedError(AulaApiError, TabulexError):
    """A change that went out to Aula, or to Tabulex, and whose answer failed: no answer came, or
    one telling the server failed on its own side. It may or may not have been done."""

class NoSickReportRouteError(Exception):
    """No way is known to report the child sick: Aula's presence module does not let its guardian,
    and no widget of the login offers it."""

class SickReportFinalError(Exception):
    """The child is reported sick through a service where a report cannot be taken back."""

    def __init__(self, route: str) -> None:
        """The child is reported sick through `route`."""
        super().__init__(f"The child is reported sick through {route}, where a report cannot be taken back")
        self.route = route

class SickReportRouteNotSupportedError(Exception):
    """The child is reported sick through a widget's own service, which this library cannot use yet."""

    def __init__(self, route: str) -> None:
        """The child is reported sick through `route`."""
        super().__init__(f"The child is reported sick through {route}, which is not supported yet")
        self.route = route

class TimeSlotTakenError(AulaApiError):
    """The meeting time chosen is taken: full as Aula told it, or taken meanwhile, as Aula answered
    with its code 409."""
