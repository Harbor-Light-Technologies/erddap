"""Time handling.  ERDDAP stores every timestamp as seconds since 1970-01-01T00:00:00Z."""
from __future__ import annotations

import calendar
import re
from datetime import datetime, timedelta, timezone

import numpy as np

from .errors import QueryError

TIME_UNITS = "seconds since 1970-01-01T00:00:00Z"

_ISO = re.compile(
    r"^(-?\d{4})-(\d{1,2})(?:-(\d{1,2})(?:[T ](\d{1,2})(?::(\d{1,2})(?::(\d{1,2})(?:[.,](\d+))?)?)?)?)?"
    r"\s*(Z|UTC|[+-]\d{1,2}(?::?\d{2})?)?$",
    re.IGNORECASE,
)


def is_iso_date(s: str) -> bool:
    return bool(re.match(r"^-?\d{4}-\d{1,2}", s))


def iso_to_epoch(s: str) -> float:
    """Calendar2.isoStringToEpochSeconds: YYYY-MM[-DD[Thh[:mm[:ss[.sss]]]]][Z|+hh:mm]."""
    s = s.strip()
    m = _ISO.match(s) or _ISO.match(re.sub(r" (\d{1,2}(?::?\d{2})?)$", r"+\1", s))
    if not m:
        raise QueryError(f'Invalid ISO date/time format: "{s}". It must be at least YYYY-MM.')
    y, mo, d, h, mi, sec, frac, tz = m.groups()
    try:
        dt = datetime(int(y), int(mo), int(d or 1), int(h or 0), int(mi or 0), int(sec or 0),
                      tzinfo=timezone.utc)
    except ValueError as e:
        raise QueryError(f'Invalid ISO date/time: "{s}" ({e}).') from None
    t = calendar.timegm(dt.timetuple()) + (float("0." + frac) if frac else 0.0)
    if tz and tz.upper() not in ("Z", "UTC"):
        sign = -1 if tz[0] == "-" else 1
        digits = tz[1:].replace(":", "")
        hh, mm = (int(digits[:-2]), int(digits[-2:])) if len(digits) > 2 else (int(digits), 0)
        t -= sign * (hh * 3600 + mm * 60)
    return t


_UNIT_SECONDS = {}
for names, kind in (
    (("ms", "msec", "msecs", "millis", "millisecond", "milliseconds"), "ms"),
    (("s", "sec", "secs", "second", "seconds"), "s"),
    (("m", "min", "mins", "minute", "minutes"), "min"),
    (("h", "hr", "hrs", "hour", "hours"), "h"),
    (("d", "day", "days"), "d"),
    (("week", "weeks"), "w"),
    (("mon", "mons", "month", "months"), "mon"),
    (("yr", "yrs", "year", "years"), "y"),
):
    for n in names:
        _UNIT_SECONDS[n] = kind

FIXED_SECONDS = {"ms": 0.001, "s": 1, "min": 60, "h": 3600, "d": 86400, "w": 7 * 86400,
                 "mon": 30 * 86400, "y": 360 * 86400}


def unit_kind(units: str) -> str | None:
    return _UNIT_SECONDS.get(units.strip().lower())


def _shift(dt: datetime, n: int, kind: str) -> datetime:
    if kind == "mon" or kind == "y":
        months = dt.year * 12 + (dt.month - 1) + (n if kind == "mon" else 12 * n)
        y, m = divmod(months, 12)
        day = min(dt.day, calendar.monthrange(y, m + 1)[1])
        return dt.replace(year=y, month=m + 1, day=day)
    return dt + timedelta(seconds=n * FIXED_SECONDS[kind])


def now_to_epoch(s: str, now: datetime | None = None) -> float:
    """Calendar2.nowStringToEpochSeconds: now[(+|-)N[units]].  Default units: seconds."""
    err = (
        f'Invalid "now" constraint: "{s}". Timestamp constraints with "now" must be in the form '
        '"now[+|-positiveInteger[millis|seconds|minutes|hours|days|months|years]]" (or singular units).'
    )
    low = s.lower()
    base = (now or datetime.now(timezone.utc)).replace(microsecond=0) + timedelta(seconds=1)
    if not low.startswith("now") or len(low) == 4:
        raise QueryError(err)
    if len(low) == 3:
        return base.timestamp()
    m = re.match(r"^now([+ -])(\d*)\s*([a-z]*)$", low)
    if not m:
        raise QueryError(err)
    sign, digits, units = m.groups()
    n = int(digits or "1") * (-1 if sign == "-" else 1)
    kind = unit_kind(units) if units else "s"
    if kind is None:
        raise QueryError(err)
    return _shift(base, n, kind).timestamp()


def minmax_offset(expr: str, base: float, is_time: bool) -> float:
    """Calendar2.parseMinMaxString: 'max(time)-10days' or 'min(depth)+5'."""
    cpo = expr.index(")")
    rest = expr[cpo + 1 :].strip()
    # a '+' in a URL decodes to a space, so "max(time) 1day" means "max(time)+1day"
    m = re.match(r"^([+-]?)\s*(\d+(?:\.\d+)?)\s*([A-Za-z]*)$", rest)
    if not m:
        raise QueryError(f'Invalid "{expr[:3]}()" constraint: "{expr}".')
    sign, num, units = m.groups()
    mult = -1 if sign == "-" else 1
    if not is_time:
        if units:
            raise QueryError(f'Invalid "{expr[:3]}()" constraint: "{expr}" (units are only for time).')
        return base + mult * float(num)
    kind = unit_kind(units) if units else "s"
    if kind is None:
        raise QueryError(f'Invalid "{expr[:3]}()" constraint: "{expr}".')
    if kind in ("mon", "y"):
        dt = datetime.fromtimestamp(base, timezone.utc)
        return _shift(dt, mult * int(float(num)), kind).timestamp()
    return base + mult * float(num) * FIXED_SECONDS[kind]


# -------------------------------------------------------------- formatting

# time_precision attribute -> (numpy datetime unit, suffix)
_PRECISION = {
    "1970-01": ("M", ""),
    "1970-01-01": ("D", ""),
    "1970-01-01T00Z": ("h", "Z"),
    "1970-01-01T00:00Z": ("m", "Z"),
    "1970-01-01T00:00:00Z": ("s", "Z"),
    "1970-01-01T00:00:00.0Z": ("ms", "Z"),
    "1970-01-01T00:00:00.00Z": ("ms", "Z"),
    "1970-01-01T00:00:00.000Z": ("ms", "Z"),
}


def epoch_array_to_iso(values: np.ndarray, precision: str | None = None, nan: str = "") -> list[str]:
    """Calendar2.epochSecondsToLimitedIsoStringT, vectorised."""
    unit, suffix = _PRECISION.get(precision or "", ("s", "Z"))
    vals = np.asarray(values, dtype=np.float64)
    bad = ~np.isfinite(vals)
    millis = np.where(bad, 0, np.rint(np.where(bad, 0, vals) * 1000)).astype("int64")
    out = np.datetime_as_string(millis.astype("datetime64[ms]"), unit=unit).tolist()
    trim = {"1970-01-01T00:00:00.0Z": 2, "1970-01-01T00:00:00.00Z": 1}.get(precision or "", 0)
    if trim:
        out = [s[:-trim] for s in out]
    if suffix:
        out = [s + suffix for s in out]
    if bad.any():
        for i in np.flatnonzero(bad).tolist():
            out[i] = nan
    return out


def epoch_to_iso(t: float, precision: str | None = None, nan: str = "") -> str:
    return epoch_array_to_iso(np.array([t]), precision, nan)[0]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
