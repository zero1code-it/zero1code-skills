#!/usr/bin/env python3
"""Work on a workbook with Microsoft Excel (Windows): keeps what openpyxl would lose.

  python excel.py check FILE                        recalculate, list error cells and ####
  python excel.py pdf FILE OUT.pdf
  python excel.py recalc FILE --out NEW.xlsx        copy with the computed values saved in it
  python excel.py append-row FILE --sheet S --row LAST --values-file v.json --out NEW.xlsx
  python excel.py append-column FILE --sheet S --column LAST --values-file v.json --out NEW.xlsx

LAST is the last data row (column) of the block. --kind is required: continue (one more of the same series) or
separate (with --format "0.0%": a calculated or different line, no existing value may change). Nothing is guessed:
what reads the old last line and is not certain is listed, nothing is saved, and every ID needs --extend, --keep or
--set "ID=formula". Values: JSON {"A":"Gen","B":1200} (rows: column letters; columns: row numbers).

Excel only ever opens a temporary copy: outside links are cut, files with formulas that reach outside are refused,
macros are off. Nothing is overwritten. Exit code: 0 ok, 1 formula errors or lost data,
2 refused / could not run, 3 choices needed.
"""
import argparse
import ctypes
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from pkg import extras, has_threaded_comments, safe_copy, signed
from refs import Error, Refused, _value, compare, outside_call, plan

SCRIPT = Path(__file__).with_name("excel.ps1")
BOOKS = (".xlsx", ".xlsm", ".xls", ".xltx", ".xltm")
LIMIT, MOST = 75, 600  # default and highest --timeout, seconds
def powershell():
    """Windows PowerShell by full path: never looked up by name (the working folder could hold an impostor)."""
    if os.name != "nt":
        return None
    path = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return str(path) if path.is_file() else None


def low_integrity():
    """True inside a sandbox (integrity below medium): Excel started from there hangs."""
    if os.name != "nt":
        return False
    from ctypes import wintypes as w
    advapi, kernel = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = w.HANDLE
    advapi.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    advapi.GetTokenInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
    advapi.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
    advapi.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
    advapi.GetSidSubAuthority.argtypes = [ctypes.c_void_p, w.DWORD]
    advapi.GetSidSubAuthority.restype = ctypes.POINTER(w.DWORD)
    token, size = w.HANDLE(), w.DWORD()
    if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 0x0008, ctypes.byref(token)):
        return False
    buffer = ctypes.create_string_buffer(256)
    ok = advapi.GetTokenInformation(token, 25, buffer, len(buffer), ctypes.byref(size))  # TokenIntegrityLevel
    kernel.CloseHandle(token)
    if not ok:
        return False
    sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
    return advapi.GetSidSubAuthority(sid, advapi.GetSidSubAuthorityCount(sid)[0] - 1)[0] < 0x2000


def available():
    """True when Excel is registered on this Windows machine."""
    if os.name != "nt":
        return False
    import winreg
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Excel.Application\CLSID"))
    except OSError:
        return False
    return powershell() is not None


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def read_grid(path):
    """{sheet: {(row, column): (formula or None, value)}} as excel.ps1 writes it, one cell per line."""
    def plain(text):
        return re.sub(r"\\(.)", lambda m: {"t": "\t", "n": "\n", "r": "\r"}.get(m.group(1), m.group(1)), text)

    errors = {-2146826281: "#DIV/0!", -2146826246: "#N/A", -2146826259: "#NAME?", -2146826288: "#NULL!",
              -2146826252: "#NUM!", -2146826265: "#REF!", -2146826273: "#VALUE!", -2146826243: "#SPILL!"}
    out = {}
    for record in Path(path).read_text(encoding="utf-8-sig").split("\n"):
        if not record.strip():
            continue
        sheet, row, column, kind, value, formula = record.rstrip("\r").split("\t")
        sheet = plain(sheet)
        cells = out.setdefault(sheet, {})
        if kind == "-":  # a sheet with nothing on it
            continue
        value = float(value) if kind == "n" else value == "True" if kind == "b" \
            else Error(errors.get(int(value), "#ERROR")) if kind == "e" else plain(value)
        cells[int(row), int(column)] = (plain(formula) or None, value)
    return out


def _job(handle):
    """Put a process in a job that dies with us; returns a function that lets it live."""
    from ctypes import wintypes as w

    class Basic(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", w.DWORD), ("c", ctypes.c_size_t),
                    ("d", ctypes.c_size_t), ("e", w.DWORD), ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("i", ctypes.c_size_t * 4)]

    kernel = ctypes.WinDLL("kernel32")
    kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    job = kernel.CreateJobObjectW(None, None)

    def limit(flags):
        info = Extended()
        info.basic.flags = flags
        kernel.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))

    limit(0x2000)  # KILL_ON_JOB_CLOSE
    kernel.AssignProcessToJobObject(job, handle)
    return lambda: limit(0)


def _visible(pid):
    """True when that Excel shows a window: somebody is using it (we start it hidden)."""
    from ctypes import wintypes as w
    user = ctypes.WinDLL("user32")
    seen = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(window, _):
        owner, name = w.DWORD(), ctypes.create_unicode_buffer(32)
        user.GetWindowThreadProcessId(w.HWND(window), ctypes.byref(owner))
        user.GetClassNameW(w.HWND(window), name, 32)
        if owner.value == pid and name.value == "XLMAIN" and user.IsWindowVisible(w.HWND(window)):
            seen.append(True)
        return True

    user.EnumWindows(each, 0)
    return bool(seen)


def run(action, source, out=None, sheet="", index="", values="", timeout=LIMIT, kind="", number_format="",
        planner=None):
    """Run excel.ps1 on a safe copy of `source`; returns (exit code, output). For append, `planner(before)` is called
    with the state of the workbook and returns what Excel must change; `planner.after` receives the final state."""
    if low_integrity():
        return 2, ("running inside the sandbox, where Excel hangs: not started. Use the app's rendering/recalculation "
                   "tool, or run again with the user's permission")
    seconds = max(1, min(timeout, MOST))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        try:
            copy = safe_copy(source, tmp, editing=action.startswith("append") or action == "recalc")
        except Refused as reason:
            return 2, str(reason)
        pidfile, snap, answer = (Path(tmp) / n for n in ("pid", "snap", "plan.json"))
        env = dict(os.environ, XL_ACTION=action, XL_IN=str(copy.resolve()), XL_SHEET=sheet, XL_INDEX=str(index),
                   XL_VALUES=values, XL_KIND=kind, XL_FORMAT=number_format, XL_PIDFILE=str(pidfile),
                   XL_SNAP=str(snap), XL_PLAN=str(answer), XL_WAIT=str(seconds),
                   XL_OUT=str(Path(out).resolve()) if out else "")
        cmd = [powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT)]
        log = Path(tmp) / "log"
        refused = ""
        with open(log, "wb") as sink:
            proc = subprocess.Popen(cmd, env=env, stdout=sink, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            release, deadline = None, time.monotonic() + seconds
            while proc.poll() is None and time.monotonic() < deadline:
                # tie PowerShell to us only once it has tied Excel to itself (it then writes the pid): killed
                # earlier, it would leave Excel behind; left alone, it finishes and quits it
                if release is None and pidfile.exists():
                    release = _job(int(proc._handle))
                before = snap.with_suffix(".before")
                if planner and before.exists() and not answer.exists():
                    try:
                        state = json.loads(before.read_text(encoding="utf-8-sig"))
                        state["cells"] = read_grid(snap.with_suffix(".before-cells"))
                        state.update(extras(copy))
                        reply = planner(state)
                        reply = {k: reply[k] for k in ("insert", "low", "high", "formulas", "names", "series",
                                                       "print", "tables", "probes")}
                        reply["save"] = not reply["probes"]
                    except Refused as reason:
                        refused = str(reason)
                        reply = {"refuse": refused}
                    part = answer.with_suffix(".tmp")
                    part.write_text(json.dumps(reply), encoding="ascii")
                    part.replace(answer)
                time.sleep(0.1)
            if proc.poll() is None:
                # Excel may still be starting: killed before it is tied to PowerShell it would stay behind
                grace = time.monotonic() + 60
                while proc.poll() is None and not pidfile.exists() and time.monotonic() < grace:
                    time.sleep(0.1)
                pid = pidfile.read_text().strip() if pidfile.exists() else ""
                if pid.isdigit() and _visible(int(pid)):
                    if release:
                        release()  # someone's documents are in there: leave everything running
                    return 2, "Excel did not finish in time and now shows a window: left open for the user"
                proc.kill()  # its job takes the hidden Excel with it
                proc.wait()
                time.sleep(1)
                return 2, (f"Excel did not finish within {seconds} seconds (a large file or a dialog). Nothing was "
                           f"saved; for a large file pass --timeout (up to {MOST})")
        if refused:
            return 2, "refused: " + refused
        final = snap.with_suffix(".after")
        if planner and final.exists():
            planner.after = json.loads(final.read_text(encoding="utf-8-sig"))
            if snap.with_suffix(".after-cells").exists():
                planner.after["cells"] = read_grid(snap.with_suffix(".after-cells"))
        return proc.returncode, log.read_bytes().decode("utf-8", "replace").strip()


def read_values(text, path, by_row):
    if path:
        try:
            raw = Path(path).read_bytes()
        except OSError as error:
            fail(f"cannot read --values-file: {error}")
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    if not text:
        return {}
    try:
        data = json.loads(text)
    except ValueError as error:
        fail(f"--values is not valid JSON ({error}). In PowerShell write it to a file and pass --values-file")
    key = re.compile(r"[A-Z]{1,3}" if by_row else r"[1-9]\d{0,6}")
    if not isinstance(data, dict) or not all(key.fullmatch(k) for k in data) \
            or not all(v is None or isinstance(v, (str, int, float)) for v in data.values()):
        fail("--values must be a JSON object: " + ('{"A": "Gen", "B": 12}' if by_row else '{"3": "Gen", "4": 12}'))
    for k, v in data.items():
        if isinstance(v, str) and v.startswith("="):
            check_formula(f"--values {k}", v)
    return data


def read_choices(args):
    """--extend / --keep / --set as plan() takes them."""
    out = {how: [x.strip() for part in getattr(args, how) for x in part.split(",") if x.strip()]
           for how in ("extend", "keep")}
    out["set"] = {}
    for item in args.set:
        ident, sep, formula = item.partition("=")
        ident, formula = ident.strip(), "=" + formula.strip().lstrip("=")
        if not sep or not ident or len(formula) < 2:
            fail('--set takes "ID=formula", e.g. --set "Dati!B9==SUM(B2:B6)"')
        if ident.lower() in (i.lower() for i in out["set"]):
            fail(f"two choices for {ident}")
        check_formula("--set " + ident, formula)
        out["set"][ident] = formula
    return out


def check_formula(where, formula):
    if call := outside_call(formula):
        fail(f"{where}: {call} reaches outside the workbook, refused")
    if "[" in re.sub(r'"[^"]*"', "", formula) and re.search(r"\[[^\]]*\][^!\[\]]*'?!", formula):
        fail(f"{where}: a reference to another file, refused")


def show_pending(pending, probes):
    """The readers of the old last line nobody can decide from here, with what each choice would give."""
    values = {p["id"]: p for p in probes}
    print(f"== {len(pending)} choices needed, nothing was saved. These read the old last line:")
    for item in pending:
        probe = values.get(item["id"], {})
        now = probe.get("now") if item["kind"] in ("name", "series") else item["value"]
        print(f"ID: {item['id']}")
        print(f"  formula: {item['formula']}" + (f"   value now: {_value(now)}" if now not in (None, "") else ""))
        for how in ("extend", "keep"):
            if item[how] is None:
                print(f"  --{how}: not possible")
            else:
                got = probe.get(how + "_value")
                print(f"  --{how}: {item[how] or '(left empty)'}" + (f"   -> {got}" if got not in (None, "") else ""))
    print('== add for EVERY ID one of: --extend ID | --keep ID | --set "ID=formula". Choose by what the sheet means; '
          "ask the user when it is not clear. Never choose just to make the command pass.")


def column_number(text):
    if not re.fullmatch(r"[A-Za-z]{1,3}", text):
        fail("--column must be a column letter, e.g. M")
    number = 0
    for letter in text.upper():
        number = number * 26 + ord(letter) - 64
    return number


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["check", "pdf", "recalc", "append-row", "append-column"])
    ap.add_argument("file", type=Path)
    ap.add_argument("pdf", nargs="?", type=Path, help="output PDF (action pdf)")
    ap.add_argument("--sheet")
    ap.add_argument("--row", type=int, help="last data row of the block")
    ap.add_argument("--column", help="last data column of the block (letter)")
    ap.add_argument("--values", default="")
    ap.add_argument("--values-file")
    ap.add_argument("--kind", choices=["continue", "separate"], help="required to append")
    for how, what in (("extend", "take the new line in"), ("keep", "leave as it is")):
        ap.add_argument("--" + how, action="append", default=[], metavar="ID[,ID]", help=f"listed readers to {what}")
    ap.add_argument("--set", action="append", default=[], metavar="ID=FORMULA", help="formula for a listed reader")
    ap.add_argument("--format", default="", help="number format of a separate line, e.g. 0.0%% or #,##0")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--allow-signed", action="store_true", help="write a copy of a signed file (signature is lost)")
    ap.add_argument("--timeout", type=int, default=LIMIT, help=f"seconds, default {LIMIT}, up to {MOST}")
    args = ap.parse_args()
    if not args.file.is_file() or args.file.suffix.lower() not in BOOKS:
        fail(f"not an Excel workbook: {args.file}")
    out, sheet, index, values, kind = None, "", "", {}, ""
    macros = args.file.suffix.lower() in (".xlsm", ".xltm")
    if args.action != "check":
        out = (args.pdf or args.out) if args.action == "pdf" else args.out
        if not out:
            fail("give the output path (--out, or the .pdf for pdf)")
        wanted = ".pdf" if args.action == "pdf" else ".xlsm" if macros else ".xlsx"
        if out.suffix.lower() != wanted:
            fail(f"the output must end in {wanted}" + (" (the source can contain macros)" if wanted == ".xlsm" else ""))
        if out.exists():
            fail(f"{out} already exists: choose a new name (nothing is overwritten)")
    if args.action == "recalc" or args.action.startswith("append"):
        if signed(args.file) and not args.allow_signed:
            fail("the file is digitally signed: a changed copy loses the signature (--allow-signed to do it anyway)")
    if args.action.startswith("append"):
        if has_threaded_comments(args.file):
            fail("the file has threaded comments: they cannot be guaranteed to stay on their line, so nothing is "
                 "appended (add the line in Excel by hand)")
        by_row = args.action == "append-row"
        sheet = args.sheet
        if not sheet or (args.row if by_row else args.column) is None:
            fail(f"{args.action} needs --sheet and --{'row' if by_row else 'column'}")
        index = args.row if by_row else column_number(args.column)
        if index < 2:
            fail("the block needs a line before the last one (a header or earlier data)")
        values = read_values(args.values, args.values_file, by_row)
        kind = args.kind
        if not kind:
            fail("say --kind continue (one more item of the same series) or --kind separate --format \"0.0%\" (a "
                 "calculated or different line, nothing existing changes)")
        if kind == "separate" and not args.format:
            fail('--kind separate needs --format, the number format of the new line (e.g. "0.0%" or "#,##0")')
        choices = read_choices(args)
        if kind == "separate" and any(choices.values()):
            fail("--extend, --keep and --set belong to --kind continue")
    if not available():
        fail("Microsoft Excel is not available here: use recalc.py / render.py (LibreOffice) or openpyxl")
    planner, target = None, out
    if args.action.startswith("append"):
        by_row, given = args.action == "append-row", set()
        for key in values:
            given.add(column_number(key) if by_row else int(key))

        asked = {(column_number(k) if by_row else int(k)): v for k, v in values.items()}

        def planner(before):
            planner.before, planner.plan = before, plan(before, by_row, index, kind, given, choices)
            return planner.plan

        planner.after = None
        # Excel saves beside the output; it gets its name only when everything checks out
        target = out.with_name(f"{out.stem}.zero1-{os.getpid()}{out.suffix}")
    code, output = run(args.action, args.file, target, sheet, index, json.dumps(values) if values else "",
                       args.timeout, kind, args.format, planner)
    print(output)
    if planner:
        try:
            if code < 2 and planner.after and planner.plan["pending"]:
                show_pending(planner.plan["pending"], planner.after.get("probes", []))
                code = 3
            elif code < 2 and planner.after and target.exists():
                lines, problems = compare(planner.before, planner.after, planner.plan, by_row, index, kind, asked)
                if planner.after.get("unchecked"):
                    problems.append("part of the sheet could not be checked for ####")
                for name in planner.after.get("unread", []):
                    lines.insert(0, f"chart {name} is of a newer type and was NOT checked nor extended: see its data "
                                    "range in Excel")
                print(f"== changes ({kind})")
                for line in lines:
                    print("  ", line)
                if problems:
                    print("== NOT SAVED, something would not be as before:")
                    for line in problems[:20]:
                        print("  -", line)
                    code = 1
                else:
                    os.rename(target, out)  # fails rather than replace a file that appeared meanwhile
                    print(f"saved: {out.resolve()}")
                    old = [f"{sheet}: {v}" for sheet, cells in planner.after["cells"].items()
                           for _, v in cells.values() if isinstance(v, Error)]
                    if old:
                        print(f"note: {len(old)} cells show errors that were already there before this change")
                    code = 0
            elif code not in (2, 3):
                print("== NOT SAVED: the result could not be verified")
                code = 2
        finally:
            target.unlink(missing_ok=True)
    sys.exit(code)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
