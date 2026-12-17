"""Copy the plain save-document values used by the DD persistence codec."""


def deepcopy(value):
    if isinstance(value, dict):
        return {deepcopy(key): deepcopy(item) for key, item in value.items()}
    if isinstance(value, list):
        return [deepcopy(item) for item in value]
    if isinstance(value, tuple):
        return tuple(deepcopy(item) for item in value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError("native save copy requires a plain value")
