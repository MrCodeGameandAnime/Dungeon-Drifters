"""Native file capability for the shared profile coordinator."""

from uuid import uuid4

from app.persistence.coordinator import SaveCoordinator
from app.persistence.envelope import (
    parse_profile_envelope,
    serialize_profile_envelope,
)
from app.persistence.ports import (
    ProfileStoreError,
    ProfileStoreResult,
    ProfileStoreStatus,
)


class NativeProfileStore:
    def __init__(self, backend):
        self.backend = backend

    def inspect(self, profile_id):
        return self.load(profile_id)

    def load(self, profile_id):
        try:
            encoded = self.backend.read()
            if encoded is None:
                return ProfileStoreResult(ProfileStoreStatus.MISSING)
            envelope = parse_profile_envelope(encoded.encode("utf-8"))
            if envelope.profile_id != profile_id:
                raise ValueError("profile identity does not match")
            return ProfileStoreResult(ProfileStoreStatus.VALID, envelope)
        except (OSError, TypeError, ValueError):
            return ProfileStoreResult(ProfileStoreStatus.INVALID, error="Invalid local profile.")

    def save(self, envelope):
        try:
            encoded = serialize_profile_envelope(envelope).decode("utf-8")
            self.backend.write(encoded)
        except (OSError, TypeError, ValueError) as error:
            raise ProfileStoreError("The local profile could not be saved.") from error


class NativeSavePort:
    def __init__(self, backend=None):
        if backend is None:
            import _dd_platform as backend
        self.store = NativeProfileStore(backend)
        self.coordinator = None

    def _coordinator(self):
        if self.coordinator is None:
            profile_id = None
            try:
                encoded = self.store.backend.read()
                if encoded is not None:
                    profile_id = parse_profile_envelope(encoded.encode("utf-8")).profile_id
            except (OSError, TypeError, ValueError):
                pass
            # An invalid existing file is still rejected by the store on every operation.
            self.coordinator = SaveCoordinator(self.store, profile_id or uuid4())
        return self.coordinator

    def inspect(self):
        return self._coordinator().inspect()

    def save(self, game_state):
        return self._coordinator().save(game_state)

    def load(self):
        return self._coordinator().load()
