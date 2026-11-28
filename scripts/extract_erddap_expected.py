"""Extracts expected outputs from ERDDAP's own JUnit tests.

ERDDAP's tests hold the exact text ERDDAP produces for a small dataset in most output
formats.  This pulls those Java string literals out so our tests can compare against them.

    python scripts/extract_erddap_expected.py <erddap repo> tests/expected

Source: src/test/java/gov/noaa/pfel/erddap/dataset/EDDTableFromNccsvFilesTests.java
(ERDDAP is Apache-2.0 licensed; the extracted files are test data derived from it.)
"""
from __future__ import annotations

import json
import os
import re
import sys

TEST = "src/test/java/gov/noaa/pfel/erddap/dataset/EDDTableFromNccsvFilesTests.java"
_ESC = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "'": "'", "b": "\b", "f": "\f"}


def java_tokens(src: str):
    """Yield ('str', value) / ('code', text) tokens, skipping comments."""
    i, n = 0, len(src)
    while i < n:
        if src.startswith("//", i):
            i = src.find("\n", i)
            i = n if i < 0 else i
        elif src.startswith("/*", i):
            i = src.find("*/", i) + 2
        elif src[i] == '"':
            i += 1
            out = []
            while src[i] != '"':
                if src[i] == "\\":
                    c = src[i + 1]
                    if c == "u":
                        out.append(chr(int(src[i + 2 : i + 6], 16)))
                        i += 6
                    else:
                        out.append(_ESC[c])
                        i += 2
                else:
                    out.append(src[i])
                    i += 1
            i += 1
            yield "str", "".join(out)
        else:
            j = i
            while j < n and src[j] != '"' and not src.startswith("//", j) and not src.startswith("/*", j):
                j += 1
            yield "code", src[i:j]
            i = j


def extract(src: str) -> list[dict]:
    """-> [{'method', 'query', 'ext', 'segments': [str...]}] in file order."""
    cases = []
    method = ""
    for m in re.finditer(r"void (test\w+)\(|makeNewFileForDapQuery\(", src):
        if m.group(1):
            method = m.group(1)
            continue
        end = src.index(");", m.end())
        call = src[m.end():end]
        strs = [v for k, v in java_tokens(call) if k == "str"]
        ext = strs[-1]
        has_var = "userDapQuery" in call
        query = None
        if has_var:
            q = list(re.finditer(r"userDapQuery\s*=", src[: m.start()]))[-1]
            qs = [v for k, v in java_tokens(src[q.end(): src.index(";", q.end())]) if k == "str"]
            query = "".join(qs)
        else:
            query = strs[0] if len(strs) >= 2 and not strs[0].startswith("_") else ""
        # expected segments until the next makeNewFileForDapQuery
        nxt = src.find("makeNewFileForDapQuery(", end)
        block = src[end: nxt if nxt > 0 else len(src)]
        segments = []
        for em in re.finditer(r"expected\s*=", block):
            # A Java expression such as  "text" + today + "more text";  becomes one segment per
            # run of string literals (the variable parts can't be compared).
            seg: list[str] = []
            for kind, val in java_tokens(block[em.end():]):
                if kind == "str":
                    seg.append(val)
                    continue
                code, done = val, False
                if ";" in code:
                    code, done = code.split(";")[0], True
                if code.replace("+", "").strip():  # a variable or method call
                    if seg:
                        segments.append({"text": "".join(seg), "complete": False})
                    seg = []
                if done:
                    break
            if seg:
                segments.append({"text": "".join(seg), "complete": True})
        cases.append({"method": method, "query": query, "ext": ext, "segments": segments})
    return cases


if __name__ == "__main__":
    repo, out = sys.argv[1], sys.argv[2]
    with open(os.path.join(repo, TEST), encoding="utf-8") as f:
        cases = extract(f.read())
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "nccsv_scalar.json"), "w", encoding="utf-8") as f:
        json.dump(cases, f, indent=1, ensure_ascii=True)
    print(f"{len(cases)} cases:", ", ".join(f"{c['method']}{c['ext']}" for c in cases))
