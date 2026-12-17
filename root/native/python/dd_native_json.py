"""Canonical JSON and strict object loading for the MicroPython profile codec."""

import json as _base
import math
import sys

JSONDecodeError = ValueError


def install():
    sys.modules["json"] = sys.modules[__name__]


def _quoted(value):
    escapes = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f",
               "\n": "\\n", "\r": "\\r", "\t": "\\t"}
    parts = ['"']
    for char in value:
        if char in escapes:
            parts.append(escapes[char])
        elif ord(char) < 32:
            parts.append("\\u%04x" % ord(char))
        else:
            parts.append(char)
    parts.append('"')
    return "".join(parts)


def _canonical(value):
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return _quoted(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite JSON number")
        return repr(value)
    if isinstance(value, list):
        return "[" + ",".join(_canonical(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(_quoted(key) + ":" + _canonical(value[key])
                              for key in sorted(value)) + "}"
    raise TypeError("unsupported JSON value")


def dumps(value, **options):
    if not options:
        return _base.dumps(value)
    if options != {"ensure_ascii": False, "allow_nan": False,
                   "sort_keys": True, "separators": (",", ":")}:
        raise TypeError("unsupported JSON options")
    return _canonical(value)


class _PairsReader:
    def __init__(self, text, hook):
        self.text, self.hook, self.pos = text, hook, 0

    def space(self):
        while self.pos < len(self.text) and self.text[self.pos] in " \r\n\t":
            self.pos += 1

    def take(self, char):
        self.space()
        if self.pos < len(self.text) and self.text[self.pos] == char:
            self.pos += 1
            return True
        return False

    def scalar(self):
        self.space()
        start = self.pos
        if self.pos < len(self.text) and self.text[self.pos] == '"':
            self.pos += 1
            while self.pos < len(self.text):
                char = self.text[self.pos]
                self.pos += 1
                if char == "\\":
                    self.pos += 1
                elif char == '"':
                    return _base.loads(self.text[start:self.pos])
        else:
            while self.pos < len(self.text) and self.text[self.pos] not in " \r\n\t,]}:":
                self.pos += 1
            if self.pos > start:
                return _base.loads(self.text[start:self.pos])
        raise ValueError("invalid JSON")

    def value(self, depth=0):
        if depth > 128:
            raise ValueError("JSON nesting too deep")
        if self.take("{"):
            pairs = []
            if not self.take("}"):
                while True:
                    key = self.scalar()
                    if not isinstance(key, str) or not self.take(":"):
                        raise ValueError("invalid JSON object")
                    pairs.append((key, self.value(depth + 1)))
                    if self.take("}"):
                        break
                    if not self.take(","):
                        raise ValueError("invalid JSON object")
            return self.hook(pairs)
        if self.take("["):
            values = []
            if not self.take("]"):
                while True:
                    values.append(self.value(depth + 1))
                    if self.take("]"):
                        break
                    if not self.take(","):
                        raise ValueError("invalid JSON array")
            return values
        return self.scalar()


def loads(text, object_pairs_hook=None):
    if object_pairs_hook is None:
        return _base.loads(text)
    reader = _PairsReader(text, object_pairs_hook)
    result = reader.value()
    reader.space()
    if reader.pos != len(text):
        raise ValueError("trailing JSON data")
    return result
