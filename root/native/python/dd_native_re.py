"""Support the canonical envelope's exact SHA-256 pattern on MicroPython."""


class _DigestPattern:
    def fullmatch(self, value):
        if isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value):
            return self
        return None


class DigestRe:
    def __init__(self, native):
        self.native = native

    def compile(self, pattern, flags=0):
        if pattern == "[0-9a-f]{64}\\Z" and not flags:
            return _DigestPattern()
        return self.native.compile(pattern, flags)

    def __getattr__(self, name):
        return getattr(self.native, name)
