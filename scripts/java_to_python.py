"""Translates two metadata-writer methods of ERDDAP's EDDTable.java into Python.

ERDDAP builds its FGDC and ISO 19115-2 documents with ~2,500 lines of string
concatenation (EDDTable.writeFGDC and EDDTable.writeISO19115).  Re-typing that by hand
would invite mistakes, so this script converts the Java statements one-for-one: every
string literal is carried over untouched and every condition keeps its structure.  The
output (src/tabledap_aws/writers/_erddap_metadata.py) runs against small stand-ins for the
ERDDAP classes it touches (see writers/metadata_xml.py).

    python scripts/java_to_python.py <erddap repo> src/tabledap_aws/writers/_erddap_metadata.py

Only the Java subset those two methods use is supported; anything else stops with an error.
"""
from __future__ import annotations

import re
import sys

_DIR = "WEB-INF/classes/gov/noaa/pfel/erddap/"
# (python name, source file, Java signature, parameter names)
METHODS = [
    ("writeFGDC", _DIR + "dataset/EDDTable.java",
     "protected void writeFGDC(int language, Writer writer)", ("language", "writer")),
    ("writeISO19115_2", _DIR + "dataset/EDDTable.java",
     "public void writeISO19115(int language, Writer writer, ISO_VERSION version)",
     ("language", "writer", "version")),
    ("getJsonldInfo", _DIR + "Erddap.java",
     "private static String getJsonldInfo(String tType, Attributes gatts)", ("tType", "gatts")),
    ("theSchemaDotOrgDatasetJson", _DIR + "Erddap.java",
     "public static void theSchemaDotOrgDatasetJson(",
     ("request", "loggedInAs", "language", "writer", "edd")),
]
# class names used statically; everything else unqualified belongs to the dataset (self)
STATICS = {"XML", "String2", "Calendar2", "Math2", "EDStatic", "Float", "Double", "StringArray",
           "EDD", "FileCategory", "Message", "Math", "Integer", "ISO_VERSION", "EDV", "File2",
           "PAType", "Units2", "MessageFormat", "SSR", "TranslateMessages", "EDDTable", "EDDGrid", "Arrays"}
TYPES = {"String", "int", "float", "double", "boolean", "long", "char", "final", "var"}
_ESC = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "'": "'", "b": "\b", "f": "\f",
        "s": " ", "0": "\0"}


# ------------------------------------------------------------------ tokens


def _unescape(s: str) -> str:
    out, i = [], 0
    while i < len(s):
        if s[i] == "\\":
            c = s[i + 1]
            if c == "u":
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
                continue
            out.append(_ESC[c])
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _text_block(raw: str) -> str:
    """Java text block rules: strip incidental indentation and trailing blanks."""
    assert raw.startswith("\n") or raw.lstrip(" \t").startswith("\n"), raw[:20]
    lines = raw[raw.index("\n") + 1:].split("\n")
    last_is_delimiter_line = lines[-1].strip() == ""
    significant = [ln for ln in lines[:-1] if ln.strip()] + [lines[-1]] if last_is_delimiter_line \
        else [ln for ln in lines if ln.strip()]
    indent = min((len(ln) - len(ln.lstrip(" \t")) for ln in significant), default=0)
    body = [ln[indent:].rstrip(" \t") if ln.strip() else "" for ln in lines]
    if last_is_delimiter_line:
        body[-1] = ""
    text = "\n".join(body)
    text = text.replace("\\\n", "")  # line continuation
    return _unescape(text)


def tokenize(src: str):
    toks, i, n = [], 0, len(src)
    ops = ["&&", "||", "==", "!=", "<=", ">=", "++", "--", "+=", "-=", "->"]
    while i < n:
        c = src[i]
        if c.isspace():
            i += 1
        elif src.startswith("//", i):
            i = src.find("\n", i)
            i = n if i < 0 else i
        elif src.startswith("/*", i):
            i = src.index("*/", i) + 2
        elif src.startswith('"""', i):
            j = src.index('"""', i + 3)
            while src[j - 1] == "\\":
                j = src.index('"""', j + 1)
            toks.append(("str", _text_block(src[i + 3:j])))
            i = j + 3
        elif c == '"':
            j = i + 1
            while src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            toks.append(("str", _unescape(src[i + 1:j])))
            i = j + 1
        elif c == "'":
            j = i + 1
            while src[j] != "'":
                j += 2 if src[j] == "\\" else 1
            toks.append(("chr", _unescape(src[i + 1:j])))
            i = j + 1
        elif c.isdigit():
            m = re.match(r"\d+(\.\d+)?([eE][-+]?\d+)?[fFdDlL]?", src[i:])
            toks.append(("num", m.group(0).rstrip("fFdDlL")))
            i += len(m.group(0))
        elif c.isalpha() or c == "_":
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", src[i:])
            toks.append(("id", m.group(0)))
            i += len(m.group(0))
        else:
            for op in ops:
                if src.startswith(op, i):
                    toks.append(("op", op))
                    i += len(op)
                    break
            else:
                toks.append(("op", c))
                i += 1
    return toks


# ------------------------------------------------------------------ parser -> python text


class Translator:
    def __init__(self, toks, params):
        self.t = toks
        self.i = 0
        self.locals = set(params)
        self.lines: list[str] = []

    # -- token helpers
    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ("eof", "")

    def at(self, val, k=0):
        tok = self.peek(k)
        return tok[0] in ("op", "id") and tok[1] == val

    def eat(self, val=None):
        tok = self.peek()
        if val is not None and not (tok[0] in ("op", "id") and tok[1] == val):
            ctx = " ".join(str(x[1])[:20] for x in self.t[max(0, self.i - 8):self.i + 4])
            raise SyntaxError(f"expected {val!r}, got {tok!r} near: {ctx}")
        self.i += 1
        return tok

    def emit(self, depth, text):
        self.lines.append("    " * depth + text)

    # -- statements
    def block(self, depth):
        self.eat("{")
        before = len(self.lines)
        while not self.at("}"):
            self.statement(depth)
        self.eat("}")
        if len(self.lines) == before:
            self.emit(depth, "pass")

    def body(self, depth):
        if self.at("{"):
            self.block(depth)
        else:
            self.statement(depth)

    def _is_decl(self):
        """Type name [= ...]  |  Type<...> name  |  Type[] name  |  Type name[]"""
        if self.peek()[0] != "id":
            return False
        k = 0
        if self.at("final"):
            k = 1
        if self.peek(k)[0] != "id":
            return False
        k += 1
        if self.at("<", k):
            depth = 0
            while True:
                if self.at("<", k):
                    depth += 1
                elif self.at(">", k):
                    depth -= 1
                    if depth == 0:
                        k += 1
                        break
                k += 1
        while self.at("[", k) and self.at("]", k + 1):
            k += 2
        if self.peek(k)[0] != "id":
            return False
        nxt = self.peek(k + 1)
        return nxt == ("op", "=") or nxt == ("op", ";") or nxt == ("op", ",") or nxt == ("op", "[") \
            or nxt == ("op", ":")

    def _skip_type(self):
        if self.at("final"):
            self.eat()
        self.eat()
        if self.at("<"):
            depth = 0
            while True:
                if self.at("<"):
                    depth += 1
                elif self.at(">"):
                    depth -= 1
                    if depth == 0:
                        self.eat()
                        break
                self.eat()
        while self.at("["):
            self.eat("[")
            self.eat("]")

    def statement(self, depth):
        if self.at("{"):
            self.block(depth)
            return
        if self.at("if"):
            self.eat()
            self.eat("(")
            cond = self.expr()
            self.eat(")")
            self.emit(depth, f"if {cond}:")
            self.body(depth + 1)
            while self.at("else"):
                self.eat()
                if self.at("if"):
                    self.eat()
                    self.eat("(")
                    cond = self.expr()
                    self.eat(")")
                    self.emit(depth, f"elif {cond}:")
                    self.body(depth + 1)
                else:
                    self.emit(depth, "else:")
                    self.body(depth + 1)
                    break
            return
        if self.at("for"):
            self.eat()
            self.eat("(")
            if self._is_decl() and self._foreach():
                self._skip_type()
                name = self.eat()[1]
                self.locals.add(name)
                self.eat(":")
                it = self.expr()
                self.eat(")")
                self.emit(depth, f"for {name} in {it}:")
                self.body(depth + 1)
                return
            # for (int i = a; cond; i++ / i--)
            self._skip_type()
            name = self.eat()[1]
            self.locals.add(name)
            self.eat("=")
            start = self.expr()
            self.eat(";")
            cond = self.expr()
            self.eat(";")
            self.eat(name)
            step = self.eat()[1]
            self.eat(")")
            self.emit(depth, f"{name} = {start}")
            self.emit(depth, f"while {cond}:")
            # body, then the step; `continue` must still run the step, so wrap in try/finally
            self.emit(depth + 1, "try:")
            self.body(depth + 2)
            self.emit(depth + 1, "finally:")
            self.emit(depth + 2, f"{name} {'+' if step == '++' else '-'}= 1")
            return
        if self.at("try"):
            self.eat()
            self.emit(depth, "try:")
            self.block(depth + 1)
            while self.at("catch"):
                self.eat()
                self.eat("(")
                while not self.at(")", 1):
                    self.eat()  # exception type(s)
                name = self.eat()[1]
                self.locals.add(name)
                self.eat(")")
                self.emit(depth, f"except Exception as {name}:")
                self.block(depth + 1)
            if self.at("finally"):
                self.eat()
                self.emit(depth, "finally:")
                self.block(depth + 1)
            return
        if self.at("continue") or self.at("break"):
            word = self.eat()[1]
            self.eat(";")
            self.emit(depth, word)
            return
        if self.at("return"):
            self.eat()
            if self.at(";"):
                self.eat()
                self.emit(depth, "return")
            else:
                e = self.expr()
                self.eat(";")
                self.emit(depth, f"return {e}")
            return
        if self.at("throw"):
            self.eat()
            e = self.expr()
            self.eat(";")
            self.emit(depth, f"raise J.error({e})")
            return
        if self._is_decl():
            self._skip_type()
            while True:
                name = self.eat()[1]
                self.locals.add(name)
                while self.at("["):
                    self.eat("[")
                    self.eat("]")
                if self.at("="):
                    self.eat()
                    self.emit(depth, f"{name} = {self.expr()}")
                else:
                    self.emit(depth, f"{name} = None")
                if self.at(","):
                    self.eat()
                    continue
                break
            self.eat(";")
            return
        # assignment / expression statement
        if self.peek()[0] == "id" and self.peek(1) in (("op", "="), ("op", "+="), ("op", "-=")):
            name = self.eat()[1]
            op = self.eat()[1]
            e = self.expr()
            self.eat(";")
            target = name if name in self.locals else f"self.{name}"
            if op == "=":
                self.emit(depth, f"{target} = {e}")
            elif op == "+=":
                self.emit(depth, f"{target} = J.add({target}, {e})")
            else:
                self.emit(depth, f"{target} -= {e}")
            return
        if self.peek()[0] == "id" and self.peek(1)[1] in ("++", "--"):
            name = self.eat()[1]
            op = self.eat()[1]
            self.eat(";")
            self.emit(depth, f"{name} {'+' if op == '++' else '-'}= 1")
            return
        e = self.expr()
        self.eat(";")
        self.emit(depth, e)

    def _foreach(self):
        k = self.i
        depth = 0
        while k < len(self.t):
            tok = self.t[k]
            if tok == ("op", "("):
                depth += 1
            elif tok == ("op", ")"):
                if depth == 0:
                    return False
                depth -= 1
            elif tok == ("op", ";"):
                return False
            elif tok == ("op", ":") and depth == 0:
                return True
            elif tok == ("op", "?"):
                return False
            k += 1
        return False

    # -- expressions (precedence climbing)
    def expr(self):
        cond = self.or_()
        if self.at("?"):
            self.eat()
            a = self.expr()
            self.eat(":")
            b = self.expr()
            return f"({a} if {cond} else {b})"
        return cond

    def or_(self):
        left = self.and_()
        while self.at("||"):
            self.eat()
            left = f"({left} or {self.and_()})"
        return left

    def and_(self):
        left = self.eq()
        while self.at("&&"):
            self.eat()
            left = f"({left} and {self.eq()})"
        return left

    def eq(self):
        left = self.rel()
        while self.at("==") or self.at("!="):
            op = self.eat()[1]
            right = self.rel()
            if right == "None" or left == "None":
                left = f"({left} {'is' if op == '==' else 'is not'} {right})"
            else:
                left = f"({left} {op} {right})"
        return left

    def rel(self):
        left = self.addsub()
        if self.at("instanceof"):
            self.eat()
            cls = self.eat()[1]
            if self.peek()[0] == "id" and self.peek()[1] not in ("instanceof",) \
                    and not self.at("?") and self.peek(1)[1] in (")", "&&", "||"):
                name = self.eat()[1]  # pattern variable:  x instanceof T name
                self.locals.add(name)
                return f"J.instanceof({name} := {left}, {cls!r})"
            return f"J.instanceof({left}, {cls!r})"
        while self.peek()[0] == "op" and self.peek()[1] in ("<", ">", "<=", ">="):
            op = self.eat()[1]
            left = f"({left} {op} {self.addsub()})"
        return left

    def addsub(self):
        left = self.mul()
        while self.at("+") or self.at("-"):
            op = self.eat()[1]
            right = self.mul()
            left = f"J.add({left}, {right})" if op == "+" else f"({left} - {right})"
        return left

    def mul(self):
        left = self.unary()
        while self.at("*") or self.at("/") or self.at("%"):
            op = self.eat()[1]
            right = self.unary()
            left = f"J.div({left}, {right})" if op == "/" else f"({left} {op} {right})"
        return left

    def _is_cast(self):
        # ( Type ) operand
        if not self.at("("):
            return False
        t1, t2 = self.peek(1), self.peek(2)
        if t1[0] != "id" or t2 != ("op", ")"):
            return False
        nxt = self.peek(3)
        if t1[1] in ("float", "double", "int", "long", "String", "char"):
            return True
        return t1[1][0].isupper() and t1[1] not in self.locals and (
            nxt[0] in ("id", "str", "num") or nxt == ("op", "("))

    def unary(self):
        if self.at("!"):
            self.eat()
            return f"(not {self.unary()})"
        if self.at("-"):
            self.eat()
            return f"(-{self.unary()})"
        if self._is_cast():
            self.eat("(")
            typ = self.eat()[1]
            self.eat(")")
            inner = self.unary()
            if typ in ("float", "int", "long", "double"):
                return f"J.cast_{typ}({inner})"
            return inner
        return self.postfix()

    def args(self):
        self.eat("(")
        out = []
        while not self.at(")"):
            out.append(self.expr())
            if self.at(","):
                self.eat()
        self.eat(")")
        return out

    def postfix(self):
        tok = self.eat()
        kind, val = tok
        static = False
        if kind == "str":
            e = repr(val)
        elif kind == "chr":
            e = repr(val)
        elif kind == "num":
            e = val
        elif tok == ("op", "("):
            e = self.expr()
            self.eat(")")
            e = f"({e})"
        elif kind == "id":
            if val == "null":
                e = "None"
            elif val in ("true", "false"):
                e = val.capitalize()
            elif val == "new":
                cls = self.eat()[1]
                if self.at("<"):
                    self.eat("<")
                    while not self.at(">"):
                        self.eat()
                    self.eat(">")
                e = f"J.new_{cls}({', '.join(self.args())})"
            elif val in STATICS:
                e, static = val, True
            elif val in self.locals:
                e = val
                if self.at("("):
                    raise SyntaxError(f"call of local {val}")
            elif self.at("("):
                e = f"self.{val}({', '.join(self.args())})"
            else:
                e = f"self.{val}"
        else:
            raise SyntaxError(f"unexpected token {tok!r}")
        while True:
            if self.at("."):
                self.eat()
                name = self.eat()[1]
                if self.at("("):
                    a = self.args()
                    if static:
                        e = f"{e}.{name}({', '.join(a)})"
                        static = False
                    else:
                        e = f"J.call({e}, {name!r}{''.join(', ' + x for x in a)})"
                else:
                    if static:
                        e = f"{e}.{name}"
                        # EDStatic.config.x / EDStatic.messages stay plain attribute chains
                        static = name in ("config", "messages")
                    else:
                        e = f"J.field({e}, {name!r})"
            elif self.at("["):
                self.eat()
                idx = self.expr()
                self.eat("]")
                e = f"{e}[{idx}]"
            else:
                return e


def method_body(src: str, signature: str) -> str:
    start = src.index(signature)
    i = src.index("{", start)
    depth, j, n = 0, i, len(src)
    while j < n:  # brace matching that skips strings and comments
        if src.startswith('"""', j):
            j = src.index('"""', j + 3) + 3
            continue
        c = src[j]
        if c == '"':
            j += 1
            while src[j] != '"':
                j += 2 if src[j] == "\\" else 1
        elif c == "'":
            j += 1
            while src[j] != "'":
                j += 2 if src[j] == "\\" else 1
        elif src.startswith("//", j):
            j = src.find("\n", j)
            continue
        elif src.startswith("/*", j):
            j = src.index("*/", j) + 2
            continue
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
        j += 1
    raise ValueError("unbalanced braces")


def main(repo: str, out: str) -> None:
    parts = [
        '"""GENERATED FILE - do not edit.  Made by scripts/java_to_python.py.',
        "",
        "A statement-for-statement Python translation of three methods of ERDDAP:",
        "EDDTable.writeFGDC, the ISO 19115-2 branch of EDDTable.writeISO19115, and",
        "Erddap.theSchemaDotOrgDatasetJson (the .croissant response).",
        "ERDDAP is Copyright NOAA and its contributors, licensed under the Apache License 2.0.",
        '"""',
        "# ruff: noqa",
        "# fmt: off",
        "from .metadata_shims import *",
        "",
    ]
    for name, path, sig, params in METHODS:
        with open(f"{repo}/{path}", encoding="utf-8") as f:
            src = f.read()
        tr = Translator(tokenize(method_body(src, sig)), set(params))
        tr.block(1)
        parts.append("")
        parts.append(f"def {name}(self, {', '.join(params)}):")
        parts.extend(tr.lines)
        parts.append("")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    print(f"wrote {out}: {sum(len(p) for p in parts)} chars")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
