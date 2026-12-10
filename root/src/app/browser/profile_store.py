"""Local profile persistence adapter used by the browser runtime."""

from uuid import UUID

from app.persistence.envelope import (
    ProfileEnvelope,
    SyncState,
    parse_profile_envelope,
    serialize_profile_envelope,
)
from app.persistence.ports import (
    ProfileStoreError,
    ProfileStoreResult,
    ProfileStoreStatus,
)


BROWSER_PROFILE_ID = UUID("d4d4d4d4-0000-4000-8000-000000000001")
BROWSER_PROFILE_KEY = "dungeon-drifters.profile.v1." + str(BROWSER_PROFILE_ID)


def _is_missing_storage_value(value):
    if value is None:
        return True
    try:
        from pyodide.ffi import jsnull
    except ImportError:
        return False
    return value is jsnull


def get_browser_storage():
    try:
        from js import localStorage
    except ImportError:
        return None
    return localStorage


class BrowserLocalProfileStore:
    """Store the canonical local profile envelope in browser localStorage."""

    def __init__(self, storage):
        self._storage = storage
        self._write_authorized = False

    def authorize_existing_profile(self):
        """Allow writes after an explicit Continue or replacement decision."""
        if self.load(BROWSER_PROFILE_ID).status is not ProfileStoreStatus.VALID:
            return False
        self._write_authorized = True
        return True

    def revoke_write_authorization(self):
        self._write_authorized = False

    def inspect(self, profile_id):
        result = self.load(profile_id)
        if result.status is ProfileStoreStatus.VALID:
            return ProfileStoreResult(status=ProfileStoreStatus.VALID)
        return result

    def load(self, profile_id):
        if profile_id != BROWSER_PROFILE_ID:
            return ProfileStoreResult(status=ProfileStoreStatus.MISSING)
        try:
            encoded = self._storage.getItem(BROWSER_PROFILE_KEY)
        except Exception:
            return ProfileStoreResult(
                status=ProfileStoreStatus.INVALID,
                error="The browser save could not be read.",
            )
        if _is_missing_storage_value(encoded):
            return ProfileStoreResult(status=ProfileStoreStatus.MISSING)
        try:
            envelope = parse_profile_envelope(str(encoded).encode("utf-8"))
        except (TypeError, ValueError):
            return ProfileStoreResult(
                status=ProfileStoreStatus.INVALID,
                error="The browser save is invalid and was not loaded.",
            )
        if (
            envelope.profile_id != BROWSER_PROFILE_ID
            or envelope.account_id is not None
            or envelope.remote_revision is not None
            or envelope.sync_state is not SyncState.LOCAL_ONLY
        ):
            return ProfileStoreResult(
                status=ProfileStoreStatus.INVALID,
                error="The browser save has an unsupported profile state.",
            )
        return ProfileStoreResult(
            status=ProfileStoreStatus.VALID,
            envelope=envelope,
        )

    def save(self, envelope):
        if not isinstance(envelope, ProfileEnvelope):
            raise TypeError("envelope must be a ProfileEnvelope")
        if (
            envelope.profile_id != BROWSER_PROFILE_ID
            or envelope.account_id is not None
            or envelope.remote_revision is not None
            or envelope.sync_state is not SyncState.LOCAL_ONLY
        ):
            raise ProfileStoreError("browser storage accepts local-only profiles")
        encoded = serialize_profile_envelope(envelope).decode("utf-8")
        current = self.load(BROWSER_PROFILE_ID)
        if current.status is ProfileStoreStatus.INVALID:
            raise ProfileStoreError("existing browser profile is invalid")
        if current.status is ProfileStoreStatus.VALID:
            if not self._write_authorized:
                raise ProfileStoreError(
                    "existing browser profile requires an explicit startup decision"
                )
            previous = current.envelope
            if envelope.local_sequence < previous.local_sequence:
                raise ProfileStoreError("local profile sequence cannot go backwards")
            if envelope.local_sequence == previous.local_sequence and (
                envelope.client_save_id != previous.client_save_id
                or envelope.payload_sha256 != previous.payload_sha256
            ):
                raise ProfileStoreError(
                    "a changed local payload requires a new sequence and save ID"
                )
            if (
                envelope.local_sequence > previous.local_sequence
                and envelope.client_save_id == previous.client_save_id
            ):
                raise ProfileStoreError("a new local sequence requires a new save ID")
        try:
            self._storage.setItem(BROWSER_PROFILE_KEY, encoded)
        except Exception as error:
            raise ProfileStoreError("browser profile could not be saved") from error
        committed = self.load(BROWSER_PROFILE_ID)
        if (
            committed.status is not ProfileStoreStatus.VALID
            or committed.envelope != envelope
        ):
            raise ProfileStoreError("saved browser profile did not validate after commit")
        self._write_authorized = True

    def list_profiles(self):
        result = self.load(BROWSER_PROFILE_ID)
        if result.status is ProfileStoreStatus.VALID:
            return (BROWSER_PROFILE_ID,)
        return ()
