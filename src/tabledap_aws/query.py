"""Parser for tabledap queries (ERDDAP's EDDTable.parseUserDapQuery).

    ?var1,var2&constraint&constraint&function("args")

* the part before the first & is a comma-separated list of result variables (empty = all)
* constraints are  variable OP value  with OP one of  = != < <= > >= =~
* string values are JSON-style strings in double quotes
* time values are ISO 8601, epoch seconds, or now-7days style
* min(var) / max(var) (optionally +-N[units]) may be used as a value
* parts starting with "." (.draw= .jsonp= ...) are display commands, not constraints
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from urllib.parse import unquote_plus

from .catalog import Dataset
from .errors import QueryError
from .javafmt import from_json_string
from .model import INT_TYPES
from .timeutil import is_iso_date, iso_to_epoch, minmax_offset, now_to_epoch, unit_kind

# Order matters: ERDDAP looks for each operator in this order.
OPERATORS = ("!=", "=~", "<=", ">=", "=", "<", ">")
ORDER_BY_FUNCTIONS = (
    "orderBy", "orderByDescending", "orderByClosest", "orderByCount", "orderByLimit",
    "orderByMax", "orderByMin", "orderByMinMax", "orderByMean", "orderBySum",
)


@dataclass
class Constraint:
    var: str
    op: str
    value: object  # float for numeric/time (nan allowed), str for strings and regex
    raw: str = ""


@dataclass
class Function:
    name: str  # distinct | orderBy... | units | addVariablesWhere
    args: list[str] = field(default_factory=list)


@dataclass
class Query:
    result_vars: list[str]
    constraints: list[Constraint]
    functions: list[Function]
    display: dict[str, str]  # .jsonp, .draw, ...
    raw: str = ""

    @property
    def distinct(self) -> bool:
        return any(f.name == "distinct" for f in self.functions)

    @property
    def jsonp(self) -> str | None:
        return self.display.get(".jsonp")


def percent_decode(s: str) -> str:
    """Java's URLDecoder.decode, which ERDDAP uses: %XX decoding and '+' means space."""
    return unquote_plus(s)


def split_query(query: str) -> list[str]:
    """Table.getDapQueryParts: split on & outside double quotes, then percent-decode each part.

    Clients such as erddapy percent-encode the whole query, connecting &'s included.  ERDDAP
    copes by decoding everything first when no literal & is present; so do we.
    """
    if not query:
        return [""]
    still_encoded = True
    if "&" not in query:
        query = percent_decode(query)
        still_encoded = False
    parts, start, in_quote, i = [], 0, False, 0
    q = query + "&"
    n = len(q)
    while i < n:
        ch = q[i]
        if ch == "\\":
            i += 1  # the next character is backslash-escaped
        elif ch == '"':
            in_quote = not in_quote
        elif ch == "&" and not in_quote:
            part = q[start:i]
            parts.append(percent_decode(part) if still_encoded else part)
            start = i + 1
        i += 1
    if in_quote:
        raise QueryError("A closing doublequote is missing.")
    return parts


def _csv_args(s: str) -> list[str]:
    """Split a function's arguments: "a,b" or "name","value"."""
    s = s.strip()
    out, cur, in_q, i = [], [], False, 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and in_q and i + 1 < len(s):
            cur.append(s[i : i + 2])
            i += 2
            continue
        if ch == '"':
            in_q = not in_q
            cur.append(ch)
        elif ch == "," and not in_q:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    out.append("".join(cur))
    return [from_json_string(a.strip()) if a.strip().startswith('"') else a.strip() for a in out]


_JSONP = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")


def parse_query(ds: Dataset, query: str | None) -> Query:
    raw = query or ""
    parts = split_query(raw)
    result_vars: list[str] = []
    constraints: list[Constraint] = []
    functions: list[Function] = []
    display: dict[str, str] = {}

    first = parts[0] if parts else ""
    # ERDDAP: if part 0 looks like a constraint/function rather than a var list, treat it as one
    rest = parts[1:]
    if first and (first.startswith(".") or "(" in first or any(op in first for op in OPERATORS)):
        rest = parts
        first = ""
    if first.strip():
        for name in first.split(","):
            name = name.strip()
            if not name:
                continue
            if ds.var(name) is None:
                raise QueryError(_unrecognized(name, ds))
            if name in result_vars:
                raise QueryError(f"variable={name} is listed twice in the results variables list.")
            result_vars.append(name)
    explicit = bool(result_vars)
    if not explicit:
        result_vars = list(ds.var_names)

    for part in rest:
        if not part:
            continue
        if part.startswith("."):
            k, _, v = part.partition("=")
            display[k] = v
            continue
        if part == "distinct()":
            functions.append(Function("distinct"))
            continue
        m = re.match(r"^([A-Za-z]+)\((.*)\)$", part, re.S)
        if m and (m.group(1) in ORDER_BY_FUNCTIONS or m.group(1) in ("units", "addVariablesWhere")):
            fname, inner = m.groups()
            if not (inner.startswith('"') and inner.endswith('"') and len(inner) >= 2):
                raise QueryError(f'{fname}() arguments must be in double quotes: {part}')
            if fname == "addVariablesWhere":
                args = _csv_args(inner)
                if len(args) != 2:
                    raise QueryError("&addVariablesWhere() MUST have 2 parameters: attributeName "
                                     "and attributeValue.")
                for v in ds.variables:
                    a = ds.var_attrs(v, with_range=False).get(args[0])
                    if a and a.as_str() == args[1] and v.name not in result_vars:
                        result_vars.append(v.name)
                continue
            if fname == "units":
                args = _csv_args(inner)
                if args not in (["UDUNITS"], ["UCUM"]):
                    raise QueryError('units() must be units("UDUNITS") or units("UCUM").')
                functions.append(Function("units", args))
                continue
            args = [a.strip() for a in inner[1:-1].split(",")]
            if not inner[1:-1].strip():
                raise QueryError(f"{fname}: no csv.")
            functions.append(Function(fname, args))
            continue
        constraints.append(_parse_constraint(ds, part))

    # constraint variables that aren't result variables are still needed for filtering only
    for f in functions:
        if f.name.startswith("orderBy"):
            _check_order_by(ds, f, result_vars)

    jsonp = display.get(".jsonp")
    if jsonp is not None and not _JSONP.match(jsonp):
        raise QueryError("The .jsonp function name must be a series of 1 or more (period-separated) "
                         "words. For each word, the first character must be an ISO 8859 letter or "
                         '"_". The optional remaining characters must be ISO 8859 letters, digits, '
                         'or "_".')
    return Query(result_vars, constraints, functions, display, raw)


def _unrecognized(name: str, ds: Dataset) -> str:
    return f'Unrecognized variable="{name}".'


def order_by_key(arg: str) -> tuple[str, str | None]:
    """Split an orderBy argument 'time/1day' -> ('time', '1day')."""
    name, sep, interval = arg.partition("/")
    return name.strip(), (interval.strip() if sep else None)


def parse_interval(spec: str, is_time: bool) -> tuple[float, float, str | None]:
    """'2days' or '10' or '1month:5' -> (number, offset, calendar unit or None)."""
    spec, _, offset = spec.partition(":")
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*([A-Za-z]*)\s*$", spec)
    if not m:
        raise QueryError(f'Invalid orderBy interval "{spec}".')
    num, units = float(m.group(1)), m.group(2)
    if num <= 0:
        raise QueryError(f'Invalid orderBy interval "{spec}": the number must be positive.')
    off = 0.0
    if offset:
        om = re.match(r"^\s*([+-]?\d+(?:\.\d+)?)\s*([A-Za-z]*)\s*$", offset)
        if not om:
            raise QueryError(f'Invalid orderBy interval offset "{offset}".')
        off = float(om.group(1))
    if not units:
        return num, off, None
    kind = unit_kind(units)
    if kind is None or not is_time:
        raise QueryError(f'Invalid orderBy interval "{spec}": units are only allowed for time '
                         "variables and must be a time unit.")
    from .timeutil import FIXED_SECONDS

    if kind in ("mon", "y"):
        return num, off, kind
    return num * FIXED_SECONDS[kind], off * FIXED_SECONDS[kind], None


def _check_order_by(ds: Dataset, f: Function, result_vars: list[str]) -> None:
    args = list(f.args)
    if f.name == "orderByLimit":
        if not re.match(r"^\d+$", args[-1]):
            raise QueryError('orderByLimit: the last value must be the limitN (e.g., "10").')
        args = args[:-1]
    for i, a in enumerate(args):
        name, interval = order_by_key(a)
        v = ds.var(name)
        if v is None:
            raise QueryError(f'{f.name}: unknown variable "{name}".')
        if name not in result_vars:
            raise QueryError(f"{f.name} variable={name} isn't in the list of results variables.")
        if interval is not None:
            if f.name in ("orderBy", "orderByDescending") or v.is_string:
                if f.name == "orderByClosest" and i == len(args) - 1:
                    pass
                elif v.is_string:
                    raise QueryError(f'{f.name}: "{a}": rounding is only for numeric variables.')
            parse_interval(interval, v.is_time)
    if f.name == "orderByClosest":
        if len(args) < 1 or order_by_key(args[-1])[1] is None:
            if len(f.args) >= 2 and re.match(r"^\s*\d", f.args[-1]):
                return  # legacy form: orderByClosest("station,time,2 hours")
            raise QueryError('orderByClosest: the last variable must have an interval, e.g. '
                             '"time/2hours".')


def _parse_constraint(ds: Dataset, part: str) -> Constraint:
    quote = part.find('"')
    before = part if quote < 0 else part[:quote]
    if "~=" in before:
        raise QueryError("Use '=~' instead of '~=' in constraints.")
    op = None
    for cand in OPERATORS:
        po = before.find(cand)
        if po >= 0:
            op = cand
            break
    if op is None:
        raise QueryError(f'No operator found in constraint="{part}".')
    name = part[:po].strip()
    value = part[po + len(op):]
    v = ds.var(name)
    if v is None:
        raise QueryError(_unrecognized(name, ds))

    quoted = len(value) >= 2 and value.startswith('"') and value.endswith('"')
    if op == "=~":
        if not quoted:
            kind = "String" if v.is_string else "numeric"
            raise QueryError(f"For =~ constraints of {kind} variables, the right-hand-side value "
                             f"must be surrounded by double quotes. Bad constraint: {part}")
        pattern = from_json_string(value)
        from .javaregex import translate

        translate(pattern)  # raises a Query error if it isn't a valid Java regular expression
        return Constraint(name, op, pattern, part)

    if not v.is_string and (value.startswith("min(") or value.startswith("max(")):
        return Constraint(name, op, _minmax(ds, value), part)

    if v.is_time:
        if quoted:
            value = from_json_string(value)
        value = value.strip()
        if is_iso_date(value):
            return Constraint(name, op, iso_to_epoch(value), part)
        if value.lower().startswith("now"):
            return Constraint(name, op, now_to_epoch(value), part)
        if re.match(r"^-?\d{4}-\d", value) is None and " " in value:
            value = value.replace(" ", "+")
        return Constraint(name, op, _number(value, part), part)

    if v.is_string:
        if not quoted:
            raise QueryError("For constraints of String variables, the right-hand-side value must "
                             f"be surrounded by double quotes. Bad constraint: {part}")
        return Constraint(name, op, from_json_string(value), part)

    if quoted:
        value = from_json_string(value)
    value = value.strip()
    if v.dtype in INT_TYPES and re.match(r"^[+-]?\d+$", value):
        return Constraint(name, op, int(value), part)  # keep 64-bit integers exact
    return Constraint(name, op, _number(value, part), part)


def _number(value: str, part: str) -> float:
    if value in ("NaN", ""):
        return math.nan
    try:
        x = float(value)
    except ValueError:
        raise QueryError(f'Numeric tests of NaN must use "NaN", not value="{value}".') from None
    if math.isinf(x):
        raise QueryError(f'Numeric tests of NaN must use "NaN", not value="{value}".')
    return x


def _minmax(ds: Dataset, value: str) -> float:
    which = value[:3]
    cpo = value.find(")")
    if cpo < 0:
        raise QueryError(f"')' not found after \"{which}(\".")
    name = value[4:cpo]
    v = ds.var(name)
    if v is None:
        raise QueryError(_unrecognized(name, ds))
    mm = ds.minmax(name) if v.is_numeric else None
    if mm is None:
        raise QueryError(f'"{which}({name})" is not allowed because the {which}imum value '
                         "isn't known.")
    base = float(mm[0] if which == "min" else mm[1])
    if cpo != len(value) - 1:
        base = minmax_offset(value, base, v.is_time)
    return base
