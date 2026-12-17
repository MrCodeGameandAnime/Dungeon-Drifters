"""The SHA-256 interface used by the shared profile envelope."""

import _dd_platform


class sha256:
    def __init__(self, data):
        self._digest = _dd_platform.hash(data)

    def digest(self):
        return self._digest

    def hexdigest(self):
        return "".join("%02x" % value for value in self._digest)
