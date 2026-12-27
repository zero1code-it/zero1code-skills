#!/usr/bin/env python3
"""Create and check agent skills for zero1code (and any tool that reads ~/.agents/skills).

  python skill_tool.py new NAME --description "When to use it" [--scope global|local] [--license MIT] [--body-file FILE]
                        [--summary "One line for the user"] [--author NAME] [--groups "SAP" "SAP · ABAP"] [--version 1.0.0]
  python skill_tool.py check NAME_OR_PATH

`new` writes <folder>/SKILL.md (body from --body-file or stdin) and never overwrites an existing skill:
  --scope local   (default) only zero1code:   $DSH_HOME/skills/NAME   (DSH_HOME defaults to ~/.dsh)
  --scope global  shared library:             ~/.agents/skills/NAME, plus a link in $DSH_HOME/skills so zero1code uses it
summary/author/groups/version go under `metadata:`, where the zero1code app reads them (summary <= 200 characters,
author <= 80, at most 5 groups of <= 60 characters, version = semver).
`check` reports as errors what the zero1code engine or app would refuse (YAML it does not know, such as anchors and tags,
counts as an error) and prints advice; exit code 1 on errors.
Standard library only.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\Z")  # agentskills.io, and the only names the zero1code engine loads
WINDOWS_DEVICE = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)\Z")
NAME_RULE = "name: lowercase letters, digits and single hyphens (not first or last), at most 64 characters"
MAX_NAME, MAX_DESCRIPTION, MAX_TEXT = 64, 1024, 200_000
MAX_SUMMARY, MAX_AUTHOR, MAX_GROUPS, MAX_GROUP = 200, 80, 5, 60
LONG_DESCRIPTION = 500  # every active skill sends its description with every request
SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")


def home() -> Path:
    return Path(os.environ.get("USERPROFILE") or os.environ.get("HOME") or Path.home())


def active_root() -> Path:
    return Path(os.environ.get("DSH_HOME") or home() / ".dsh") / "skills"


def library_root() -> Path:
    return home() / ".agents" / "skills"


def yaml_string(text: str) -> str:
    """One-line YAML scalar; JSON strings are valid YAML, so quotes and colons are safe."""
    return json.dumps(" ".join(text.split()), ensure_ascii=False)


def js_len(text: str) -> int:
    """Length as the app counts it (JavaScript UTF-16 units), so the limits match on emoji too."""
    return len(text.encode("utf-16-le")) // 2


def meta_problems(summary="", author="", groups=(), version="") -> list:
    errors = []
    if js_len(summary) > MAX_SUMMARY:
        errors.append(f"summary is longer than {MAX_SUMMARY} characters: one short line for the user")
    if js_len(author) > MAX_AUTHOR:
        errors.append(f"author is longer than {MAX_AUTHOR} characters")
    if len(groups) > MAX_GROUPS:
        errors.append(f"at most {MAX_GROUPS} groups")
    if any(not g.strip() or "\n" in g or js_len(g.strip()) > MAX_GROUP for g in groups):
        errors.append(f"each group must be one non-empty line of at most {MAX_GROUP} characters")
    if len({g.strip() for g in groups}) != len(groups):
        errors.append("groups must not repeat")
    if version and not SEMVER.match(version):
        errors.append("version must be semver, e.g. 1.0.0")
    return errors


def plain_value(text: str):
    """What YAML (1.2 core schema, as the engine's library) makes of an unquoted scalar."""
    if text in ("", "~", "null", "Null", "NULL"):
        return None
    if text in ("true", "True", "TRUE", "false", "False", "FALSE"):
        return text[0] in "tT"
    if re.fullmatch(r"0o[0-7]+|0x[0-9a-fA-F]+", text):
        return int(text, 0)
    if re.fullmatch(r"[-+]?(\.\d+|\d+(\.\d*)?)([eE][-+]?\d+)?", text):
        return float(text) if re.search(r"[.eE]", text) else int(text)
    if re.fullmatch(r"[-+]?\.(inf|Inf|INF)|\.(nan|NaN|NAN)", text):
        return float(text.replace(".", ""))
    return text


KEY = re.compile(r"""("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|(?:[^\s:#&*!|>'"%@`\[\]{},?-]|-(?=[^\s:]))[^:#]*?)[ \t]*:(?:[ \t]+(.*))?$""")
QUOTED = re.compile(r""""(?:[^"\\]|\\.)*"|'(?:[^']|'')*'""", re.S)
ESCAPE = re.compile(r"\\(x[0-9A-Fa-f]{2}|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|.|\n)", re.S)
ESCAPES = {"0": "\0", "a": "\a", "b": "\b", "t": "\t", "\t": "\t", "n": "\n", "v": "\v", "f": "\f", "r": "\r",
           "e": "\x1b", " ": " ", '"': '"', "/": "/", "\\": "\\", "N": "\x85", "_": "\xa0", "L": "\u2028", "P": "\u2029"}
FLOW_TOKEN = re.compile(r"""(\s+|(?<!\S)\#[^\n]*)|("(?:[^"\\]|\\.)*"|'(?:[^']|'')*')|([\[\]{},]|:(?![^\s\[\]{},])|(?<=["']):)"""
                        r"""|((?:[^\s\[\]{},:\#"'&*!|>%@`?-]|[?:-](?=[^\s\[\]{},]))(?:[^\[\]{},:\#\n]|(?<=\S)\#|:(?=[^\s\[\]{},]))*)""")


def unquote_yaml(token: str) -> str:
    text = token[1:-1]
    if token[0] == '"':
        text = re.sub(r"(?<!\\)((?:\\\\)*)\\\n[ \t]*", r"\1", text)  # a backslash at the end of a line joins it
    text = re.sub(r"[ \t]*\n[ \t]*(\n?)", lambda m: m.group(1) or " ", text)
    if token[0] == "'":
        return text.replace("''", "'")

    def escape(m):
        code = m.group(1)
        if len(code) > 1:
            return chr(int(code[1:], 16))
        if code not in ESCAPES:
            raise ValueError(f"unknown escape \\{code} in a double-quoted text (write \\\\ for a backslash)")
        return ESCAPES[code]

    return ESCAPE.sub(escape, text)


def parse_yaml(source: str):
    """The YAML used in skill headers. Stricter than a full parser on purpose: what it does not know is an error,
    so `check` never accepts a header the engine would drop."""
    lines = source.split("\n")
    lines = [l[:-1] if l.endswith("\r") else l for l in lines]
    for n, line in enumerate(lines, 2):
        if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", line) or re.match(r"(---|\.\.\.)(\s|$)", line):
            raise ValueError(f"line {n}: control character or document marker")
        if line.lstrip(" ").startswith("\t"):
            raise ValueError(f"line {n}: indent with spaces, not tabs")

    def fail(i, why):
        raise ValueError(f"line {i + 2}: {why}")

    def indent(i):
        return len(lines[i]) - len(lines[i].lstrip(" "))

    def skip(i):
        while i < len(lines) and (not lines[i].strip() or lines[i].lstrip().startswith("#")):
            i += 1
        return i

    def is_item(i):
        return re.match(r" *-( |\t|$)", lines[i])

    def block(i, least):
        i = skip(i)
        if i == len(lines) or indent(i) < least:
            return None, i
        if is_item(i):
            return sequence(i, indent(i))
        if KEY.match(lines[i].lstrip(" ")):
            return mapping(i, indent(i))
        return value(lines[i].strip(), i, least - 1)

    def sequence(i, at):
        out = []
        while i < len(lines) and indent(i) == at and is_item(i):
            lines[i] = " " * (at + 1) + lines[i][at + 1:]
            item, i = block(i, at + 1)
            out.append(item)
            i = skip(i)
        return out, i

    def mapping(i, at):
        out = {}
        while i < len(lines) and indent(i) >= at:
            if indent(i) > at:
                fail(i, "unexpected indentation")
            found = KEY.match(lines[i][at:])
            if not found:
                if is_item(i):
                    break
                fail(i, "expected 'key: value' (a text on more lines needs > or quotes)")
            key, rest = found.group(1), (found.group(2) or "").strip()
            if key[0] in "\"'":
                key = unquote_yaml(key)
            if key in out:
                fail(i, f"'{key}' is repeated")
            if rest and not rest.startswith("#"):
                out[key], i = value(rest, i, at)
            else:
                j = skip(i + 1)
                if j < len(lines) and indent(j) == at and is_item(j):
                    out[key], i = sequence(j, at)
                else:
                    out[key], i = block(i + 1, at + 1)
            i = skip(i)
        return out, i

    def value(rest, i, parent):
        if rest[0] in "|>":
            return block_scalar(rest, i, parent)
        if rest[0] in "\"'[{":
            return enclosed(rest, i, parent)
        if rest[0] in "]},#&*!%@`" or re.match(r"[?:-](\s|$)", rest):
            fail(i, f"a text cannot start with '{rest[0]}': put it in double quotes")
        parts, gap = [], ""
        while True:
            cut = re.split(r"[ \t]#", rest)[0].rstrip()
            if re.search(r":(\s|$)", cut):
                fail(i, "an unquoted text cannot contain ': ', put the whole text in double quotes")
            parts.append(gap + cut)
            j, gap = i + 1, " "
            while j < len(lines) and not lines[j].strip():
                j, gap = j + 1, "\n"
            i += 1
            if cut != rest.rstrip() or j == len(lines) or indent(j) <= parent or lines[j].lstrip().startswith("#"):
                return plain_value("".join(parts)), i
            rest, i = lines[j].strip(), j

    def block_scalar(rest, i, parent):
        head = re.fullmatch(r"([|>])(?:([1-9])?([+-])?|([+-])([1-9]))(?:[ \t]+#.*)?", rest)
        if not head:
            fail(i, "after | or > the text starts on the next line")
        width = head.group(2) or head.group(5)
        width = max(parent, 0) + int(width) if width else None
        body, blank, i = [], 0, i + 1
        while i < len(lines):
            if lines[i].strip():
                if width is None and indent(i) > parent:
                    width = indent(i)
                    if blank > width:
                        fail(i, "the empty lines before a block cannot be indented more than its text")
                if width is None or indent(i) < width:
                    if indent(i) > parent and not lines[i].lstrip().startswith("#"):
                        fail(i, "the lines of a block must keep the same indentation")
                    break
            else:
                blank = max(blank, indent(i))
            body.append(lines[i][width or 0:])
            i += 1
        text = "\n".join(body).rstrip("\n") if any(l.strip() for l in body) else ""
        if head.group(1) == ">":
            text = re.sub(r"(?<=[^\n])\n(?=[^\n \t])", " ", text)
        if text and "-" not in (head.group(3), head.group(4)):
            text += "\n"
        return text, i

    def enclosed(rest, i, parent):
        """A quoted text or a [list] / {map}, possibly on more lines; only a comment may follow it."""
        text, start = rest, i
        while True:
            if rest[0] in "\"'":
                found = QUOTED.match(text)
                if found:
                    result, end = unquote_yaml(found.group()), found.end()
                    break
            else:
                found = flow(text)
                if found:
                    result, end = found
                    break
            i += 1
            # as the engine: a less indented line may only be the bracket that closes the whole list, at its key's column
            closing = (i < len(lines) and rest[0] in "[{" and indent(i) == parent and lines[i].lstrip()[:1] in ("]", "}")
                       and (flow(text + "\n" + lines[i].strip()) or (None, 0))[1] == len(text) + 2)
            if i == len(lines) or (lines[i].strip() and indent(i) <= parent and not closing):
                fail(start, "quotes or brackets are not closed (indent the lines that continue)")
            text += "\n" + lines[i].strip()
        tail = text[end:]
        if tail.strip() and not re.match(r"[ \t]+#[^\n]*$", tail):
            hint = " (double every apostrophe inside '...')" if rest[0] == "'" else ""
            fail(start, "text after the closing quote or bracket" + hint)
        return result, i + 1

    def flow(text):
        """(value, end) for the [..] or {..} at the start of text, None while it is still open."""
        tokens, pos = [], 0
        while pos < len(text):
            found = FLOW_TOKEN.match(text, pos)
            if not found:
                if text[pos] in "\"'":
                    return None
                raise ValueError(f"cannot read {text[pos:pos + 20]!r} in a list: put each item in double quotes")
            pos = found.end()
            if found.group(1):
                continue
            tokens.append((found.lastindex, found.group().rstrip(), pos))
            depth = sum((t in ("[", "{")) - (t in ("]", "}")) for _, t, _ in tokens)
            if depth == 0:
                break
        else:
            return None

        def node(k):
            kind, token, _ = tokens[k]
            if kind == 2:
                return unquote_yaml(token), k + 1
            if kind == 4:
                return plain_value(token), k + 1
            if token not in ("[", "{"):
                raise ValueError("a list has an empty item or a misplaced ':'")
            close, out = ("]", []) if token == "[" else ("}", {})
            k += 1
            while tokens[k][1] != close:
                item, k = node(k)
                if close == "]":
                    out.append(item)
                else:
                    if tokens[k][1] != ":" or not isinstance(item, str) or item in out:
                        raise ValueError("write maps as {key: value}, one key each")
                    out[item], k = node(k + 1)
                if tokens[k][1] == ",":
                    k += 1
                elif tokens[k][1] != close:
                    raise ValueError("separate list items with ','")
            return out, k + 1

        return node(0)[0], tokens[-1][2]

    result, end = block(0, 0)
    if skip(end) != len(lines):
        fail(skip(end), "unexpected text")
    return result


def split_header(text: str):
    """(header, body) as the engine splits them: a first line `---` and a later line `---`; None without them."""
    found = re.match(r"---\r?\n(.*?)^---\r?$\n?(.*)", text, re.S | re.M)
    return found.groups() if found else None


def header(text: str):
    """The header as YAML reads it, {} when it is not a valid map."""
    parts = split_header(text)
    try:
        data = parse_yaml(parts[0]) if parts else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def compose(name: str, description: str, body: str, license_: str = "", summary: str = "", author: str = "",
            groups=(), version: str = "") -> str:
    shown = name if isinstance(plain_value(name), str) else json.dumps(name)  # 2024, true, null are not texts
    head = ["---", f"name: {shown}", f"description: {yaml_string(description)}"]
    if license_.strip():
        head.append(f"license: {yaml_string(license_)}")
    meta = [(k, yaml_string(v)) for k, v in (("summary", summary), ("author", author), ("version", version)) if v.strip()]
    if groups:
        meta.append(("groups", json.dumps([" ".join(g.split()) for g in groups], ensure_ascii=False)))
    if meta:  # the app reads these lines one by one: one key per line, JSON scalars and a JSON flow list
        head += ["metadata:", *(f"  {k}: {v}" for k, v in meta)]
    return "\n".join([*head, "---", "", body.strip(), ""])


def frontmatter(text: str) -> dict:
    """name / description / license exactly as the app reads them, line by line (zero1-skills.ts)."""
    match = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    out = {}
    if not match:
        return out
    lines = re.split(r"\r?\n", match.group(1))
    i = 0
    while i < len(lines):
        m = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", lines[i], re.A)
        i += 1
        if not m:
            continue
        key, raw = m.groups()
        children = []
        while i < len(lines) and re.match(r"^\s+\S", lines[i]):
            children.append(lines[i].strip())
            i += 1
        if re.fullmatch(r"[>|][+-]?", raw):
            out[key] = (" " if raw[0] == ">" else "\n").join(children)
            continue
        raw = raw.strip()
        if raw.startswith('"'):
            try:
                decoded = json.loads(raw)
                if isinstance(decoded, str):
                    out[key] = decoded
                    continue
            except json.JSONDecodeError:
                pass
        out[key] = re.sub(r"""^(['"])(.*)\1$""", r"\2", raw).strip()
    return out


def problems(name: str, text: str) -> list:
    """Why the engine or the app would refuse this SKILL.md."""
    errors = []
    if not NAME.match(name) or len(name) > MAX_NAME:
        errors.append(NAME_RULE + ": zero1code ignores the others")
    if name == "computer-use":
        errors.append("'computer-use' is reserved by zero1code: it ignores the skill, choose another name")
    if js_len(text) > MAX_TEXT:
        errors.append("SKILL.md is larger than 200 KB")
    if "\0" in text:
        errors.append("SKILL.md contains NUL characters: save it as UTF-8 text")
    if text.startswith("\ufeff"):
        errors.append("SKILL.md starts with a BOM, which the app refuses: save it as UTF-8 without BOM")
        text = text[1:]
    parts = split_header(text)
    if not parts:
        return errors + ["SKILL.md must start with a --- frontmatter block containing name and description"]
    try:
        data = parse_yaml(parts[0])
    except (ValueError, IndexError, RecursionError, OverflowError) as error:
        return errors + [f"the header is not valid YAML, {error}"]
    if not isinstance(data, dict):
        return errors + ["the header must be a list of 'key: value' lines"]
    meta = frontmatter(text)
    if data.get("name") != name or meta.get("name") != name:
        errors.append(f"frontmatter name {meta.get('name')!r} must equal the folder name {name!r}, as a text on its own line without comments")
    description, shown = data.get("description"), meta.get("description", "")
    if not isinstance(description, str) or not description.strip() or not shown.strip():
        errors.append("description is required: it tells the agent when to load the skill (start it on the `description:` line, or use >)")
    elif max(js_len(description.strip()), js_len(shown)) > MAX_DESCRIPTION:
        errors.append("description is longer than 1024 characters")
    for old, new in (("disableModelInvocation", "disable-model-invocation"), ("modelInvocable", "disable-model-invocation"),
                     ("userInvocable", "user-invocable")):
        if old in data:
            errors.append(f"'{old}' is not supported: use '{new}'")
    for key in ("disable-model-invocation", "user-invocable"):
        if key in data and str(data[key]).lower() not in ("true", "false", "yes", "no", "on", "off", "1", "0", "1.0", "0.0"):
            errors.append(f"'{key}' must be true or false")
    m = metadata(data)
    errors += meta_problems(m["summary"], m["author"], m["groups"])  # a version that is not semver still loads: advice only
    return errors


def metadata(data: dict) -> dict:
    """summary / author / version / groups under `metadata:`."""
    meta = data.get("metadata")
    meta = meta if isinstance(meta, dict) else {}
    out = {k: "" if meta.get(k) is None else str(meta[k]).strip() for k in ("summary", "author", "version")}
    groups = meta.get("groups")
    out["groups"] = [str(g) for g in groups] if isinstance(groups, list) else []
    return out


def advice(name: str, text: str) -> list:
    notes = []
    text = text.lstrip("\ufeff")
    data = header(text)
    description = data.get("description")
    description = description.strip() if isinstance(description, str) else ""
    parts = split_header(text)
    head, body = parts if parts else ("", text)
    if re.search(r"^metadata:[ \t]*[^\s#]|^[ \t]+(summary|author|version):[ \t]*([>|#]|\r?$)|^[ \t]+(summary|author|version|groups):.*\s#", head, re.M):
        notes.append("under metadata the app reads one line per key: write each value on its key's line, without comments")
    if description and not re.search(r"\b(quando|use when|when the user|usa questa|usare quando|if the user)\b", description, re.I):
        notes.append("the description should say WHEN to use the skill (a request, a file type, a situation), not only what it is")
    if len(description) < 60 and description:
        notes.append("the description is very short: add the situations or phrases that should trigger it")
    if len(description) > LONG_DESCRIPTION:
        notes.append("the description is long: every active skill sends it with every request, keep only what decides WHEN to use it")
    m = metadata(data)
    if not m.get("summary"):
        notes.append("add metadata.summary: one line that tells the person what the skill does (the description is for the agent)")
    if m["version"] and not SEMVER.match(m["version"]):
        notes.append("metadata.version should be semver (x.y.z), e.g. 1.0.0")
    if not m.get("groups"):
        notes.append("add metadata.groups so the skill is listed under a group in the Skill panel")
    if body.count("\n") > 500:
        notes.append("the body is over 500 lines: move long reference material to files next to SKILL.md and link them")
    if len(re.findall(r"\b(?:MUST|ALWAYS|NEVER)\b", body)) >= 3:
        notes.append("many MUST/ALWAYS/NEVER in capitals: explain the reason behind each rule instead, the agent follows reasons better than shouting")
    if not re.search(r"^#{1,3} ", body, re.M):
        notes.append("add headings so the steps are easy to find")
    if re.search(r"(api[_-]?key|password|secret|token)\s*[:=]\s*\S{8,}", body, re.I):
        notes.append("the text looks like it contains a credential: remove it; skills are plain files that may be shared")
    return notes


def link_dir(link: Path, target: Path) -> None:
    """Directory link without admin rights and without running programs: a junction on Windows, a symlink elsewhere."""
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def utf8(data: bytes, what: str) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise SystemExit(f"{what} is not UTF-8 text: save it as UTF-8 (PowerShell: Set-Content -Encoding utf8)")


def cmd_new(args) -> int:
    body = (utf8(Path(args.body_file).read_bytes(), args.body_file) if args.body_file
            else utf8(sys.stdin.buffer.read(), "stdin")).replace("\r\n", "\n")
    if not body.strip():
        raise SystemExit("the instructions are empty: pass --body-file or pipe them on stdin")
    groups = args.groups or []
    errors = meta_problems(args.summary or "", args.author or "", groups, args.version or "")
    if not NAME.match(args.name) or len(args.name) > MAX_NAME:
        errors.insert(0, NAME_RULE)
    elif WINDOWS_DEVICE.match(args.name):
        errors.insert(0, f"{args.name!r} is a reserved Windows name: choose another one")
    if errors:  # before composing: a long summary would otherwise be cut silently by the app
        print("not created:", *errors, sep="\n  - ")
        return 1
    text = compose(args.name, args.description, body, args.license or "", args.summary or "", args.author or "", groups, args.version or "")
    errors = problems(args.name, text)
    if errors:
        print("not created:", *errors, sep="\n  - ")
        return 1
    folders = [library_root() / args.name, active_root() / args.name, active_root() / ".disabled" / args.name]
    if any(p.exists() or p.is_symlink() for p in folders):
        raise SystemExit(f"a skill named {args.name!r} already exists: edit its SKILL.md instead")
    dest = (library_root() if args.scope == "global" else active_root()) / args.name
    dest.mkdir(parents=True)
    try:
        (dest / "SKILL.md").write_text(text, encoding="utf-8", newline="\n")  # LF on Windows too
        if args.scope == "global":
            link_dir(active_root() / args.name, dest)
    except OSError as error:  # no half skill: remove only what this run has just created
        link = active_root() / args.name
        try:
            if args.scope == "global" and not isinstance(error, FileExistsError) and link.is_dir():
                link.rmdir()  # did not exist before this run; rmdir never removes a folder with content
            (dest / "SKILL.md").unlink(missing_ok=True)
            dest.rmdir()
        except OSError as left:
            raise SystemExit(f"not created: {error}\nCould not clean up ({left}): check {dest} and delete it by hand before retrying")
        raise SystemExit(f"not created: {error}")
    print(f"created {dest / 'SKILL.md'}")
    if args.scope == "global":
        print(f"linked into {active_root() / args.name} so zero1code uses it; other tools read {library_root()}")
    for note in advice(args.name, text):
        print("advice:", note)
    return 0


def cmd_check(args) -> int:
    target = Path(args.target)
    if not re.search(r"[/\\]", args.target) and re.match(r"[a-z0-9][a-z0-9._-]*\Z", args.target):  # a skill name, not a path
        for root in (active_root(), active_root() / ".disabled", library_root()):
            if (root / args.target).exists():
                target = root / args.target
                break
    folder = target.parent if target.is_file() else target
    skill = folder / "SKILL.md"
    if not skill.exists():
        raise SystemExit(f"no SKILL.md in {folder}")
    name = Path(os.path.abspath(folder)).name  # the folder's own name, also when it is a link into the library
    try:
        text = skill.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        print("error: SKILL.md is not UTF-8 text: zero1code ignores it, save it as UTF-8")
        return 1
    errors = problems(name, text)
    for error in errors:
        print("error:", error)
    for note in advice(name, text):
        print("advice:", note)
    print("ok" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new")
    new.add_argument("name")
    new.add_argument("--description", required=True)
    new.add_argument("--scope", choices=["local", "global"], default="local")
    new.add_argument("--license")
    new.add_argument("--body-file")
    new.add_argument("--summary", help="one line for the user, at most 200 characters")
    new.add_argument("--author", help="at most 80 characters")
    new.add_argument("--groups", nargs="+", metavar="GROUP", help='at most 5, e.g. "SAP" "SAP · ABAP"')
    new.add_argument("--version", help="semver, e.g. 1.0.0")
    new.set_defaults(run=cmd_new)
    check = sub.add_parser("check")
    check.add_argument("target")
    check.set_defaults(run=cmd_check)
    args = ap.parse_args()
    return args.run(args)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    sys.exit(main())
