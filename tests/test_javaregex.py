"""=~ constraints follow java.util.regex, as on other ERDDAP servers."""
import pytest

from tabledap_aws.engine import run_query
from tabledap_aws.errors import NoDataError, QueryError
from tabledap_aws.javaregex import translate
from tabledap_aws.query import parse_query
from urllib.parse import quote

# (java pattern, text, matches?, can run in RE2?)
CASES = [
    (r"(A1|C3)", "A1", True, True), (r"A", "A1", False, True), (r"[A-C]\d", "B2", True, True),
    (r"\d+", "١٢", False, True),  # Java's \d is ASCII-only
    (r"\w+", "é", False, True),
    (r".*", "a\rb", False, True),  # Java's dot stops at any line terminator
    (r"(?s).*", "a\rb", True, False), (r"a.c", "a\nc", False, True),
    (r"[a-z&&[^aeiou]]+", "bcd", True, False), (r"[a-z&&[^aeiou]]+", "bad", False, False),
    (r"[a-z&&def]+", "fed", True, False), (r"[a-d[m-p]]+", "amp", True, False),
    (r"\p{Lower}+", "abc", True, False), (r"\p{Lower}+", "é", False, False),
    (r"\p{L}+", "é", True, False), (r"\pL+", "é", True, False),
    (r"\P{Alpha}", "1", True, False), (r"\p{IsLatin}+", "abc", True, False),
    (r"\p{IsAlphabetic}+", "é", True, False), (r"\p{InGreek}+", "αβ", True, False),
    (r"\p{javaLowerCase}+", "é", True, False), (r"[\p{Punct}&&[^-]]", "!", True, False),
    (r"(?<y>\d{4})-\k<y>", "2024-2024", True, False), (r"(\w)\1", "aa", True, False),
    (r"a*+a", "aaa", False, False), (r"(?>a+)ab", "aaab", False, False),
    (r"\Qa.b*\E+", "a.b**", True, True), (r"\Qa.b\E", "axb", False, True),
    (r"(?i)abc", "ABC", True, False), (r"a(?i)b", "aB", True, False),
    (r"a(?i)b", "AB", False, False), (r"(?i:a)b", "Ab", True, False),
    (r"foo(?=bar).*", "foobar", True, False), (r".*(?<!foo)bar", "xbar", True, False),
    (r".*(?<=a|bc)d", "bcd", True, False),
    (r"€\x41\x{1F600}\t\e\cA\0101", "€A\U0001F600\t\x1b\x01A", True, False),
    (r"a\hb", "a\tb", True, False), (r"\R", "\r\n", True, False), (r"a\z", "a", True, False),
    (r"a\Z", "a\n", False, False), (r"\bfoo\b", "foo", True, False),
    (r"^abc$", "abc", True, False), (r"x{2,3}", "xxx", True, True),
    (r"x{2,3}?y", "xxy", True, True), (r"a\.b\-c", "a.b-c", True, True),
    (r"[\d.]+", "1.5", True, True), (r"[^\s,]+", "a b", False, True),
    (r"[a\-z]", "-", True, True), (r"[]a]", "]", True, True),
    (r"(?x) a b # c", "ab", True, False),
]


@pytest.mark.parametrize("pattern,text,expected,simple", CASES)
def test_java_semantics(pattern, text, expected, simple):
    jp = translate(pattern)
    assert jp.matches(text) is expected
    assert jp.simple is simple


@pytest.mark.parametrize("pattern", [r"(", r"[a", r"\y", r"(?<1a>x)", r"a**", r"\p{javaFoo}",
                                     r"(?z)a", r"\k<nope>x", r"[z-a]"])
def test_invalid_patterns_are_query_errors(pattern):
    with pytest.raises(QueryError, match="Invalid regular expression"):
        translate(pattern)


def stations(catalog, *constraints, var="station"):
    ds = catalog.get("buoys")
    # as a client would send it: each constraint percent-encoded, joined by literal &
    q = parse_query(ds, "&".join([var, *(quote(c, safe="=~") for c in constraints), "distinct()"]))
    return run_query(ds, q).columns[0].values.tolist()


def test_regex_constraints_end_to_end(catalog):
    assert stations(catalog, 'station=~"(A1|C3)"') == ["A1", "C3"]  # runs in DuckDB
    # these are rejected by RE2 and run in Python, after the other constraints
    assert stations(catalog, 'station=~"(?!B).*"') == ["A1", "C3"]
    assert stations(catalog, 'station=~"[A-Z&&[^B]]\\\\d"') == ["A1", "C3"]
    assert stations(catalog, 'station=~"(?i)a1|c\\\\p{Digit}"') == ["A1", "C3"]
    assert stations(catalog, 'station=~"(?!B).*"', "wtmp>16.4") == ["C3"]
    # the regex variable needn't be in the results; two regexes combine
    assert stations(catalog, 'note=~"(?=.*storm)(?=.*gusty).*"', 'station=~"(\\\\w)\\\\d"', "wtmp<13") == ["A1"]
    # numeric variables are matched against the number as Java prints it; missing is ""
    assert stations(catalog, 'latitude=~"3[67]\\\\.\\\\d+"', var="latitude") == [36.5, 37.25]
    assert stations(catalog, 'qc=~"[12]"', var="qc") == [1, 2]
    assert stations(catalog, 'wspd=~""', 'station=~"B.*"') == ["B2"]
    # as in ERDDAP, the regex backslash may be written once or doubled
    assert stations(catalog, 'station=~"[AC]\\d"') == stations(catalog, 'station=~"[AC]\\\\d"') == ["A1", "C3"]
    with pytest.raises(QueryError, match="instead of '~='"):
        stations(catalog, 'station~="A1"')
    with pytest.raises(NoDataError):
        stations(catalog, 'station=~"(?<=X)A1"')
    with pytest.raises(QueryError, match="Invalid regular expression"):
        stations(catalog, 'station=~"(A1"')


def test_from_json_string_follows_erddap():
    from tabledap_aws.javafmt import from_json_string as f

    assert f(r'"a\tb\"c\\d\u20ac\x41\101\/"') == 'a\tb"c\\d\u20acAA/'
    assert f(r'"\d+\.\w"') == r"\d+\.\w"  # unknown escapes keep their backslash
    assert f(r'"x\by\a"') == "xy" and f('"end\\') == '"end\\'
    assert f("plain") == "plain"
