"""Plain-value helpers for in-memory state inspection."""

import math


STATE_SCHEMA_VERSION = 29


def to_plain_value(value, path="snapshot"):
    return _to_plain_value(value, path, [])


def _to_plain_value(value, path, path_segments):
    if value is None or isinstance(value, (str, bool, int)):
        return value

    if isinstance(value, float):
        if not math.isfinite(value):
            raise TypeError(f"{_render_path(path, path_segments)} contains a non-finite float")
        return value

    if isinstance(value, tuple):
        plain = list(value)
        for index, item in enumerate(value):
            path_segments.append(index)
            plain[index] = _to_plain_value(item, path, path_segments)
            path_segments.pop()
        return plain

    if isinstance(value, list):
        plain = list(value)
        for index, item in enumerate(value):
            path_segments.append(index)
            plain[index] = _to_plain_value(item, path, path_segments)
            path_segments.pop()
        return plain

    if isinstance(value, dict):
        plain = value.copy() if type(value) is dict else {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(
                    f"{_render_path(path, path_segments)} contains a non-string "
                    f"dictionary key: {key!r}"
                )
            path_segments.append(key)
            plain[key] = _to_plain_value(item, path, path_segments)
            path_segments.pop()
        return plain

    raise TypeError(
        f"{_render_path(path, path_segments)} contains unsupported value type: "
        f"{type(value).__name__}"
    )


def _render_path(path, path_segments):
    rendered = path
    for segment in path_segments:
        if isinstance(segment, str):
            rendered = f"{rendered}.{segment}"
        else:
            rendered = f"{rendered}[{segment}]"
    return rendered


def validate_plain_value(value, path="snapshot"):
    if value is None or isinstance(value, (str, bool, int)):
        return True

    if isinstance(value, float):
        if not math.isfinite(value):
            raise TypeError(f"{path} contains a non-finite float")
        return True

    if isinstance(value, list):
        for index, item in enumerate(value):
            validate_plain_value(item, f"{path}[{index}]")
        return True

    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"{path} contains a non-string dictionary key: {key!r}")
            validate_plain_value(item, f"{path}.{key}")
        return True

    if isinstance(value, tuple):
        raise TypeError(f"{path} contains unsupported value type: tuple")

    raise TypeError(f"{path} contains unsupported value type: {type(value).__name__}")
