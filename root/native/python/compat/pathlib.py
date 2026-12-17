"""The native host owns file access; external legacy-file import is not exposed."""


class Path:
    def __init__(self, path):
        raise NotImplementedError("external legacy-file import is unavailable on this host")
