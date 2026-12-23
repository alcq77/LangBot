"""Small scheduling contracts, independent of pipeline I/O."""

from dataclasses import dataclass

from ..api.http.context import ExecutionContext


@dataclass(frozen=True, eq=False)
class SteeringReservation:
    """A temporary exclusive claim on an admitted query, not its execution slot.

    Scope is captured before crossing any await and compared again before the
    external steering attempt. Equality is intentionally identity-based.
    """

    query: object
    scope: ExecutionContext
    session: object

    @property
    def cache_key(self) -> tuple[str, str]:
        return self.scope.workspace_uuid, self.scope.query_uuid

    @property
    def session_key(self):
        # SessionManager uses a generation-scoped six-part key. Tests and old
        # in-process implementations can supply a stable session object instead.
        return getattr(self.session, '_langbot_session_key', None) or id(self.session)
