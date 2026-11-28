"""Java regular expressions in Python.

ERDDAP evaluates `=~` constraints with java.util.regex, so requests written for other
ERDDAP servers use Java's syntax and rules.  `translate` rewrites a Java pattern for the
third-party `regex` module (which, unlike the standard `re`, has possessive quantifiers,
atomic groups, variable-length look-behind, Unicode properties and character-class set
operations) and fixes up the places where Java's meaning differs:

* \\d \\w \\s \\b are ASCII-only in Java (unless (?U) is given)
* .  does not match any of Java's line terminators  \\n \\r \\u0085 \\u2028 \\u2029
* \\p{Lower}, \\p{Alpha}, ... POSIX classes are ASCII-only; \\p{IsLatin}, \\p{InGreek},
  \\p{javaLowerCase}, \\pL forms
* \\Q...\\E quoting, \\h \\v \\R \\z \\Z \\e \\cX \\0nn \\uhhhh \\x{h...}
* (?<name>...) groups and \\k<name> back-references
* [a-z&&[^aeiou]] intersections and [a-d[m-p]] unions
* inline flags i d m s u x U

`simple` is True when the pattern only uses constructs that DuckDB's RE2 engine evaluates
identically, so the test can run inside the database instead of in Python.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass

import regex

from .errors import QueryError

_LINE_TERMINATORS = "\\n\\r\\x85\\u2028\\u2029"
_NOT_LT = f"[^{_LINE_TERMINATORS}]"
_W = "a-zA-Z0-9_"
_ASCII_CLASS = {
    "d": "[0-9]", "D": "[^0-9]", "w": f"[{_W}]", "W": f"[^{_W}]",
    "s": "[ \\t\\n\\x0b\\f\\r]", "S": "[^ \\t\\n\\x0b\\f\\r]",
    "h": "[ \\t\\xa0\\u1680\\u180e\\u2000-\\u200a\\u202f\\u205f\\u3000]",
    "H": "[^ \\t\\xa0\\u1680\\u180e\\u2000-\\u200a\\u202f\\u205f\\u3000]",
    "v": "[\\n\\x0b\\f\\r\\x85\\u2028\\u2029]", "V": "[^\\n\\x0b\\f\\r\\x85\\u2028\\u2029]",
}
_UNICODE_CLASS = {"d": "\\p{Nd}", "D": "\\P{Nd}", "w": "[\\p{Alphabetic}\\p{M}\\p{Nd}\\p{Pc}\\u200c\\u200d]",
                  "W": "[^\\p{Alphabetic}\\p{M}\\p{Nd}\\p{Pc}\\u200c\\u200d]",
                  "s": "\\p{White_Space}", "S": "\\P{White_Space}"}
_WORD_B = f"(?:(?<=[{_W}])(?![{_W}])|(?<![{_W}])(?=[{_W}]))"
_WORD_NB = f"(?:(?<=[{_W}])(?=[{_W}])|(?<![{_W}])(?![{_W}]))"
# Java's POSIX classes (US-ASCII only), as the inside of a character class
_POSIX = {
    "Lower": "a-z", "Upper": "A-Z", "ASCII": "\\x00-\\x7f", "Alpha": "a-zA-Z", "Digit": "0-9",
    "Alnum": "a-zA-Z0-9", "Punct": "!-/:-@\\[-`{-~", "Graph": "!-~", "Print": " -~",
    "Blank": " \\t", "Cntrl": "\\x00-\\x1f\\x7f", "XDigit": "0-9a-fA-F",
    "Space": " \\t\\n\\x0b\\f\\r",
}
_POSIX_UNICODE = {
    "Lower": "\\p{Lowercase}", "Upper": "\\p{Uppercase}", "Alpha": "\\p{Alphabetic}",
    "Digit": "\\p{Nd}", "Alnum": "[\\p{Alphabetic}\\p{Nd}]", "Punct": "\\p{P}",
    "Blank": "[\\p{Zs}\\t]", "Cntrl": "\\p{Cc}", "XDigit": "[\\p{Nd}\\p{Hex_Digit}]",
    "Space": "\\p{White_Space}",
}
_JAVA_METHODS = {
    "javaLowerCase": "\\p{Lowercase}", "javaUpperCase": "\\p{Uppercase}",
    "javaTitleCase": "\\p{Lt}", "javaAlphabetic": "\\p{Alphabetic}",
    "javaIdeographic": "\\p{Ideographic}", "javaLetter": "\\p{L}", "javaDigit": "\\p{Nd}",
    "javaLetterOrDigit": "[\\p{L}\\p{Nd}]", "javaDefined": "\\P{Cn}",
    "javaWhitespace": "[\\t-\\r\\x1c-\\x1f\\p{Zs}\\p{Zl}\\p{Zp}&&[^\\xa0\\u2007\\u202f]]",
    "javaSpaceChar": "\\p{Z}", "javaISOControl": "\\p{Cc}", "javaMirrored": "\\p{Bidi_Mirrored}",
}
_BINARY = {"alphabetic", "ideographic", "letter", "lowercase", "uppercase", "titlecase",
           "punctuation", "control", "white_space", "whitespace", "digit", "hex_digit",
           "hexdigit", "join_control", "joincontrol", "noncharacter_code_point",
           "noncharactercodepoint", "assigned", "emoji", "emoji_presentation", "emoji_modifier",
           "emoji_modifier_base", "emoji_component", "extended_pictographic"}
_BINARY_MAP = {"letter": "L", "titlecase": "Lt", "punctuation": "P", "control": "Cc",
               "digit": "Nd", "whitespace": "White_Space", "hexdigit": "Hex_Digit",
               "joincontrol": "Join_Control", "noncharactercodepoint": "Noncharacter_Code_Point"}
_META = set("\\^$.|?*+()[]{}")


@dataclass(frozen=True)
class JavaPattern:
    source: str  # the Java pattern
    python: str  # the equivalent pattern for the `regex` module
    simple: bool  # safe to evaluate with RE2 (DuckDB) with identical results
    compiled: object

    def matches(self, s: str) -> bool:
        """Java's String.matches / Matcher.matches: the whole string must match."""
        return self.compiled.fullmatch(s) is not None


class _Translator:
    def __init__(self, pattern: str):
        self.p = pattern
        self.i = 0
        self.out: list[str] = []
        self.simple = True
        self.unicode = "(?U" in pattern or _has_flag(pattern, "U")
        self.dotall_seen = _has_flag(pattern, "s")
        self.comments = _has_flag(pattern, "x")

    def err(self, msg: str, at: int | None = None) -> QueryError:
        where = self.i if at is None else at
        return QueryError(f'Invalid regular expression "{self.p}": {msg} near index {where}.')

    # ------------------------------------------------------------ escapes
    def _codepoint(self) -> str | None:
        """Escapes that denote a single character; returns it regex-escaped, or None."""
        p, i = self.p, self.i  # p[i] is the char after the backslash
        c = p[i]
        try:
            if c == "u":
                cp = int(p[i + 1:i + 5], 16)
                if len(p[i + 1:i + 5]) != 4:
                    raise ValueError
                self.i += 5
                # a surrogate pair written as 😀
                if 0xD800 <= cp < 0xDC00 and p[self.i:self.i + 2] == "\\u":
                    lo = int(p[self.i + 2:self.i + 6], 16)
                    if 0xDC00 <= lo < 0xE000:
                        cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00)
                        self.i += 6
                return _lit(chr(cp))
            if c == "x":
                if p[i + 1:i + 2] == "{":
                    end = p.index("}", i)
                    cp = int(p[i + 2:end], 16)
                    self.i = end + 1
                else:
                    cp = int(p[i + 1:i + 3], 16)
                    if len(p[i + 1:i + 3]) != 2:
                        raise ValueError
                    self.i += 3
                return _lit(chr(cp))
            if c == "0":
                j = i + 1
                digits = ""
                while j < len(p) and len(digits) < 3 and p[j] in "01234567":
                    if len(digits) == 2 and digits[0] > "3":
                        break
                    digits += p[j]
                    j += 1
                if not digits:
                    raise ValueError
                self.i = j
                return _lit(chr(int(digits, 8)))
            if c == "c":
                self.i += 2
                return _lit(chr(ord(p[i + 1]) ^ 64))
        except (ValueError, IndexError):
            raise self.err("Illegal hexadecimal, octal or control escape sequence") from None
        simple = {"t": "\t", "n": "\n", "r": "\r", "f": "\f", "a": "\x07", "e": "\x1b"}
        if c in simple:
            self.i += 1
            return _lit(simple[c])
        return None

    def _property(self, in_class: bool) -> str:
        p = self.p
        negate = p[self.i] == "P"
        self.i += 1
        if self.i >= len(p):
            raise self.err("Unknown character property name")
        if p[self.i] == "{":
            end = p.find("}", self.i)
            if end < 0:
                raise self.err("Unclosed character family")
            name = p[self.i + 1:end]
            self.i = end + 1
        else:
            name = p[self.i]
            self.i += 1
        if name.startswith("^"):  # not Java, but harmless
            negate, name = not negate, name[1:]
        self.simple = False
        body = self._property_body(name)
        if body.startswith("["):  # an explicit set
            inner = body[1:-1]
            return f"[^{inner}]" if negate else body
        if body.startswith("\\p{"):
            return ("\\P{" + body[3:]) if negate else body
        if body.startswith("\\P{"):
            return ("\\p{" + body[3:]) if negate else body
        return f"[^{body}]" if negate else f"[{body}]"

    def _property_body(self, name: str) -> str:
        if name in _POSIX:
            if self.unicode and name in _POSIX_UNICODE:
                return _POSIX_UNICODE[name]
            return f"[{_POSIX[name]}]"
        if name in _JAVA_METHODS:
            return _JAVA_METHODS[name]
        if name.startswith("java"):
            raise self.err(f"Unknown character property name {{{name}}}")
        key, eq, value = name.partition("=")
        if eq:
            k = key.lower()
            if k in ("sc", "script"):
                return f"\\p{{Script={value}}}"
            if k in ("blk", "block"):
                return f"\\p{{Block={value}}}"
            if k in ("gc", "general_category"):
                return f"\\p{{{value}}}"
            raise self.err(f"Unknown Unicode property {{name=<{key}>, value=<{value}>}}")
        if name.startswith("In") and len(name) > 2:
            return f"\\p{{Block={name[2:]}}}"
        if name.startswith("Is") and len(name) > 2:
            rest = name[2:]
            low = rest.lower()
            if low in _BINARY:
                return f"\\p{{{_BINARY_MAP.get(low, rest)}}}"
            if len(rest) <= 2:
                return f"\\p{{{rest}}}"
            return f"\\p{{Script={rest}}}"
        if name in ("L1",):
            return "[\\x00-\\xff]"
        if name == "LC":
            return "[\\p{Lu}\\p{Ll}\\p{Lt}]"
        return f"\\p{{{name}}}"  # a general category such as L, Lu, Sc

    def _escape(self, in_class: bool) -> str:
        """Translate the escape starting at self.i (which points at the backslash)."""
        p = self.p
        start = self.i
        self.i += 1
        if self.i >= len(p):
            raise self.err("Unexpected internal error", start)
        c = p[self.i]
        if c == "Q":
            end = p.find("\\E", self.i + 1)
            text = p[self.i + 1:] if end < 0 else p[self.i + 1:end]
            self.i = len(p) if end < 0 else end + 2
            return "".join(_lit(ch, in_class) for ch in text)
        if c == "E":
            self.i += 1
            return ""
        if c in "pP":
            return self._property(in_class)
        if c in _ASCII_CLASS:
            self.i += 1
            if c in "hHvV":
                self.simple = False
                return _ASCII_CLASS[c]
            if self.unicode:
                self.simple = False
                return _UNICODE_CLASS[c]
            return _ASCII_CLASS[c]
        if in_class and c == "b":
            raise self.err("Illegal/unsupported escape sequence")
        lit = self._codepoint()
        if lit is not None:
            if c in "ux0ce":
                self.simple = False
            return lit
        if not in_class:
            self.i += 1
            if c == "b":
                self.simple = False
                if p[self.i:self.i + 3] == "{g}":
                    self.i += 3
                    return "(?:\\b{g})" if False else "(?=\\X)"  # grapheme boundary (approximate)
                return "\\b" if self.unicode else _WORD_B
            if c == "B":
                self.simple = False
                return "\\B" if self.unicode else _WORD_NB
            if c == "A":
                return "\\A"
            if c == "z":
                self.simple = False
                return "\\Z"
            if c == "Z":
                self.simple = False
                return f"(?=(?:\\r\\n|[{_LINE_TERMINATORS}])?\\Z)"
            if c == "G":
                self.simple = False
                return "\\G"
            if c == "R":
                self.simple = False
                return "(?:\\r\\n|[\\n\\x0b\\f\\r\\x85\\u2028\\u2029])"
            if c == "X":
                self.simple = False
                return "\\X"
            if c == "N" and p[self.i:self.i + 1] == "{":
                end = p.find("}", self.i)
                if end < 0:
                    raise self.err("Unclosed \\N{...}")
                name = p[self.i + 1:end]
                self.i = end + 1
                self.simple = False
                return "\\N{" + name + "}"
            if c == "k":
                if p[self.i:self.i + 1] != "<" or ">" not in p[self.i:]:
                    raise self.err("\\k is not followed by '<' for named capturing group")
                end = p.index(">", self.i)
                name = p[self.i + 1:end]
                self.i = end + 1
                self.simple = False
                return f"(?P={name})"
            if c.isdigit():  # back-reference \1 .. \99
                j = self.i
                while j < len(p) and p[j].isdigit() and j - self.i < 1:
                    j += 1
                num = c + p[self.i:j]
                self.i = j
                self.simple = False
                return f"(?:\\{num})"
        else:
            self.i += 1
        if c.isalpha() or c.isdigit():
            raise self.err("Illegal/unsupported escape sequence", start + 1)
        return _lit(c, in_class)  # an escaped punctuation character stands for itself

    # ------------------------------------------------------------ classes
    def _char_class(self) -> str:
        """Translate a [...] class (self.i at the opening bracket), including nested ones."""
        p = self.p
        out = ["["]
        self.i += 1
        if self.i < len(p) and p[self.i] == "^":
            out.append("^")
            self.i += 1
        first = True
        while True:
            if self.i >= len(p):
                raise self.err("Unclosed character class", len(p) - 1)
            c = p[self.i]
            if c == "]" and not first:
                self.i += 1
                out.append("]")
                return "".join(out)
            first = False
            if c == "[":
                self.simple = False
                out.append(self._char_class())
            elif c == "\\":
                out.append(self._escape(True))
            elif c == "&" and p.startswith("&&", self.i):
                self.simple = False
                self.i += 2
                out.append("&&")
                if self.i < len(p) and p[self.i] not in "[]":
                    # Java: the rest of the class is the right-hand operand
                    out.append(self._implicit_operand())
            elif c in "-|~" and p[self.i + 1:self.i + 2] == c:
                # '--', '||' and '~~' are set operators in the regex module, not in Java
                out.append(c + "\\" + c)
                self.i += 2
                self.simple = False
            else:
                if c in " #" and self.comments:
                    self.simple = False
                    out.append("\\" + c)
                else:
                    out.append("\\]" if c == "]" else c)
                self.i += 1

    def _implicit_operand(self) -> str:
        """After &&, Java takes everything up to the closing bracket as one class."""
        out = ["["]
        p = self.p
        while self.i < len(p) and p[self.i] != "]":
            c = p[self.i]
            if c == "[":
                out.append(self._char_class())
            elif c == "\\":
                out.append(self._escape(True))
            elif c == "&" and p.startswith("&&", self.i):
                break
            else:
                out.append(c)
                self.i += 1
        out.append("]")
        return "".join(out)

    # ------------------------------------------------------------ groups
    def _group_open(self) -> str:
        p = self.p
        if not p.startswith("(?", self.i):
            self.i += 1
            return "("
        rest = p[self.i + 2:]
        if rest.startswith("<") and not rest.startswith(("<=", "<!")):
            end = rest.find(">")
            if end < 1:
                raise self.err("named capturing group is missing trailing '>'")
            name = rest[1:end]
            if not (name[0].isalpha() and name.isalnum() and name.isascii()):
                raise self.err("capturing group name does not start with a Latin letter"
                               if not name[0].isalpha() else
                               "named capturing group is missing trailing '>'")
            self.i += 2 + end + 1
            self.simple = False
            return f"(?P<{name}>"
        for token in ("(?:", "(?=", "(?!", "(?<=", "(?<!", "(?>"):
            if p.startswith(token, self.i):
                self.i += len(token)
                if token != "(?:":
                    self.simple = False
                return token
        # inline flags: (?idmsuxU-idmsuxU) or (?flags:...)
        j = self.i + 2
        while j < len(p) and (p[j].isalpha() or p[j] == "-"):
            j += 1
        if j >= len(p) or p[j] not in ":)":
            raise self.err("Unknown inline modifier", self.i + 2)
        flags = p[self.i + 2:j]
        on, _, off = flags.partition("-")
        for ch in on + off:
            if ch not in "idmsuxU":
                raise self.err("Unknown inline modifier", self.i + 2)
        self.simple = False
        keep = lambda s: "".join(ch for ch in s if ch in "imsx")  # noqa: E731
        on, off = keep(on), keep(off)
        self.i = j + 1
        closer = p[j]
        if not on and not off:
            return "(?:" if closer == ":" else ""
        return f"(?{on}{'-' + off if off else ''}{closer}"

    # ------------------------------------------------------------ main loop
    def run(self) -> str:
        p = self.p
        n = len(p)
        while self.i < n:
            c = p[self.i]
            if c == "\\":
                self.out.append(self._escape(False))
            elif c == "[":
                self.out.append(self._char_class())
            elif c == "(":
                self.out.append(self._group_open())
            elif c == ".":
                # Java's dot excludes every line terminator unless (?s) is on
                self.out.append("." if self.dotall_seen else _NOT_LT)
                self.i += 1
            elif c in "*+?}" and p[self.i + 1:self.i + 2] == "+":
                self.out.append(c + "+")  # possessive quantifier
                self.i += 2
                self.simple = False
            elif c in "*+?}" and p[self.i + 1:self.i + 2] == "?":
                self.out.append(c + "?")  # reluctant quantifier
                self.i += 2
            elif c in "^$":
                self.simple = False  # line-terminator rules differ between engines
                self.out.append(c if c == "^" else f"(?=(?:\\r\\n|[{_LINE_TERMINATORS}])?\\Z)"
                                if not _has_flag(p, "m") else c)
                self.i += 1
            elif c == "#" and self.comments:
                end = p.find("\n", self.i)
                self.i = n if end < 0 else end + 1
            else:
                if ord(c) > 127:
                    self.simple = False
                self.out.append(c)
                self.i += 1
        return "".join(self.out)


def _has_flag(pattern: str, flag: str) -> bool:
    i = 0
    while True:
        i = pattern.find("(?", i)
        if i < 0:
            return False
        j = i + 2
        while j < len(pattern) and (pattern[j].isalpha() or pattern[j] == "-"):
            j += 1
        if j < len(pattern) and pattern[j] in ":)" and flag in pattern[i + 2:j].split("-")[0]:
            return True
        i += 2


def _lit(ch: str, in_class: bool = False) -> str:
    """A single literal character, escaped for the regex module."""
    if ch in _META or ch in "-&|~#" or ch.isspace():
        return f"\\x{ord(ch):02x}" if ord(ch) < 256 and not ch.isprintable() or ch.isspace() \
            else "\\" + ch
    o = ord(ch)
    if o < 32 or o == 127:
        return f"\\x{o:02x}"
    return ch


@functools.lru_cache(maxsize=512)
def translate(pattern: str) -> JavaPattern:
    """Translate and compile a Java regular expression; raises QueryError if it's invalid."""
    t = _Translator(pattern)
    py = t.run()
    flags = regex.V1  # V1: nested sets, set operations, flags scoped like Java's
    try:
        compiled = regex.compile(py, flags)
    except regex.error as e:
        raise QueryError(f'Invalid regular expression "{pattern}": {e}.') from None
    simple = t.simple and "{," not in pattern
    return JavaPattern(pattern, py, simple, compiled)
