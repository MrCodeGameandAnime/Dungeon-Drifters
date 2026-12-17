"""UTC-only datetime support for the local profile envelope."""

import _dd_platform


class _UTC:
    def total_seconds(self):
        return 0


class timezone:
    utc = _UTC()


class datetime:
    def __init__(self, parts, microsecond=0, tzinfo=None):
        self.parts = tuple(parts)
        self.microsecond = microsecond
        self.tzinfo = tzinfo

    @classmethod
    def now(cls, tz=None):
        if tz is not timezone.utc:
            raise ValueError("only UTC timestamps are supported")
        return cls(_dd_platform.gmtime(_dd_platform.time())[:6], tzinfo=tz)

    @classmethod
    def strptime(cls, value, fmt):
        if fmt != "%Y-%m-%dT%H:%M:%S.%fZ" or len(value) != 27:
            raise ValueError("invalid UTC timestamp")
        if (value[4], value[7], value[10], value[13], value[16], value[19], value[26]) != (
            "-", "-", "T", ":", ":", ".", "Z"
        ):
            raise ValueError("invalid UTC timestamp")
        digits = value[:4] + value[5:7] + value[8:10] + value[11:13] + value[14:16] + value[17:19] + value[20:26]
        if any(c < "0" or c > "9" for c in digits):
            raise ValueError("invalid UTC timestamp")
        year, month, day = int(value[:4]), int(value[5:7]), int(value[8:10])
        hour, minute, second = int(value[11:13]), int(value[14:16]), int(value[17:19])
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        days = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        if not (1 <= year <= 9999 and 1 <= month <= 12 and 1 <= day <= days[month - 1]
                and hour < 24 and minute < 60 and second < 60):
            raise ValueError("invalid UTC timestamp")
        return cls((year, month, day, hour, minute, second), int(value[20:26]))

    def replace(self, tzinfo=None):
        if tzinfo is not timezone.utc:
            raise ValueError("only UTC timestamps are supported")
        return datetime(self.parts, self.microsecond, tzinfo)

    def utcoffset(self):
        return self.tzinfo

    def astimezone(self, tz):
        if self.tzinfo is not timezone.utc or tz is not timezone.utc:
            raise ValueError("only UTC timestamps are supported")
        return self

    def strftime(self, fmt):
        if fmt != "%Y-%m-%dT%H:%M:%S.%fZ":
            raise ValueError("unsupported timestamp format")
        y, m, d, h, minute, s = self.parts
        return "%04d-%02d-%02dT%02d:%02d:%02d.%06dZ" % (y, m, d, h, minute, s, self.microsecond)

    def __eq__(self, other):
        return (isinstance(other, datetime) and self.parts == other.parts
                and self.microsecond == other.microsecond and self.tzinfo is other.tzinfo)
