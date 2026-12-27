"""Reference arithmetic for excel.py: what a formula reaches outside, and how references must read after a line is
added. Pure functions (no Excel)."""
import datetime
import re

from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils import column_index_from_string, get_column_letter


class Refused(Exception):
    """A file or request we will not run; the message says why."""


# Excel only opens files whose functions are all in this list: anything unknown (a new online function, an add-in,
# a macro function) is refused by name. Left out on purpose because they reach outside: WEBSERVICE IMAGE IMPORTCSV
# IMPORTTEXT RTD CALL REGISTER PY STOCKHISTORY TRANSLATE DETECTLANGUAGE COPILOT FIELDVALUE CUBE*.
LOCAL = frozenset("""
ABS ACCRINT ACCRINTM ACOS ACOSH ACOT ACOTH AGGREGATE ADDRESS AMORDEGRC AMORLINC AND ARABIC AREAS ARRAYTOTEXT ASC ASIN
ASINH ATAN ATAN2 ATANH AVEDEV AVERAGE AVERAGEA AVERAGEIF AVERAGEIFS BAHTTEXT BASE BESSELI BESSELJ BESSELK BESSELY
BETADIST BETA.DIST BETAINV BETA.INV BIN2DEC BIN2HEX BIN2OCT BINOMDIST BINOM.DIST BINOM.DIST.RANGE BINOM.INV BITAND
BITLSHIFT BITOR BITRSHIFT BITXOR BYCOL BYROW CEILING CEILING.MATH CEILING.PRECISE CELL CHAR CHIDIST CHIINV CHITEST
CHISQ.DIST CHISQ.DIST.RT CHISQ.INV CHISQ.INV.RT CHISQ.TEST CHOOSE CHOOSECOLS CHOOSEROWS CLEAN CODE COLUMN COLUMNS
COMBIN COMBINA COMPLEX CONCAT CONCATENATE CONFIDENCE CONFIDENCE.NORM CONFIDENCE.T CONVERT CORREL COS COSH COT COTH
COUNT COUNTA COUNTBLANK COUNTIF COUNTIFS COUPDAYBS COUPDAYS COUPDAYSNC COUPNCD COUPNUM COUPPCD COVAR COVARIANCE.P
COVARIANCE.S CRITBINOM CSC CSCH CUMIPMT CUMPRINC DATE DATEDIF DATEVALUE DAVERAGE DAY DAYS DAYS360 DB DBCS DCOUNT
DCOUNTA DDB DEC2BIN DEC2HEX DEC2OCT DECIMAL DEGREES DELTA DEVSQ DGET DISC DMAX DMIN DOLLAR DOLLARDE DOLLARFR DPRODUCT
DROP DSTDEV DSTDEVP DSUM DURATION DVAR DVARP EDATE EFFECT ENCODEURL EOMONTH ERF ERF.PRECISE ERFC ERFC.PRECISE
ERROR.TYPE EUROCONVERT EVEN EXACT EXP EXPAND EXPONDIST EXPON.DIST FACT FACTDOUBLE FALSE FDIST F.DIST F.DIST.RT FILTER
FILTERXML FIND FINDB FINV F.INV F.INV.RT FISHER FISHERINV FIXED FLOOR FLOOR.MATH FLOOR.PRECISE FORECAST FORECAST.ETS
FORECAST.ETS.CONFINT FORECAST.ETS.SEASONALITY FORECAST.ETS.STAT FORECAST.LINEAR FORMULATEXT FREQUENCY FTEST F.TEST FV
FVSCHEDULE GAMMA GAMMADIST GAMMA.DIST GAMMAINV GAMMA.INV GAMMALN GAMMALN.PRECISE GAUSS GCD GEOMEAN GESTEP
GETPIVOTDATA GROUPBY GROWTH HARMEAN HEX2BIN HEX2DEC HEX2OCT HLOOKUP HOUR HSTACK HYPERLINK HYPGEOMDIST HYPGEOM.DIST IF
IFERROR IFNA IFS IMABS IMAGINARY IMARGUMENT IMCONJUGATE IMCOS IMCOSH IMCOT IMCSC IMCSCH IMDIV IMEXP IMLN IMLOG10
IMLOG2 IMPOWER IMPRODUCT IMREAL IMSEC IMSECH IMSIN IMSINH IMSQRT IMSUB IMSUM IMTAN INDEX INDIRECT INFO INT INTERCEPT
INTRATE IPMT IRR ISBLANK ISERR ISERROR ISEVEN ISFORMULA ISLOGICAL ISNA ISNONTEXT ISNUMBER ISO.CEILING ISODD ISOMITTED
ISOWEEKNUM ISPMT ISREF ISTEXT JIS KURT LAMBDA LARGE LCM LEFT LEFTB LEN LENB LET LINEST LN LOG LOG10 LOGEST LOGINV
LOGNORM.DIST LOGNORM.INV LOGNORMDIST LOOKUP LOWER MAKEARRAY MAP MATCH MAX MAXA MAXIFS MDETERM MDURATION MEDIAN MID
MIDB MIN MINA MINIFS MINUTE MINVERSE MIRR MMULT MOD MODE MODE.MULT MODE.SNGL MONTH MROUND MULTINOMIAL MUNIT N NA
NEGBINOMDIST NEGBINOM.DIST NETWORKDAYS NETWORKDAYS.INTL NOMINAL NORMDIST NORM.DIST NORMINV NORM.INV NORMSDIST
NORM.S.DIST NORMSINV NORM.S.INV NOT NOW NPER NPV NUMBERVALUE OCT2BIN OCT2DEC OCT2HEX ODD ODDFPRICE ODDFYIELD
ODDLPRICE ODDLYIELD OFFSET OR PDURATION PEARSON PERCENTILE PERCENTILE.EXC PERCENTILE.INC PERCENTOF PERCENTRANK
PERCENTRANK.EXC PERCENTRANK.INC PERMUT PERMUTATIONA PHI PHONETIC PI PIVOTBY PMT POISSON POISSON.DIST POWER PPMT PRICE
PRICEDISC PRICEMAT PROB PRODUCT PROPER PV QUARTILE QUARTILE.EXC QUARTILE.INC QUOTIENT RADIANS RAND RANDARRAY
RANDBETWEEN RANK RANK.AVG RANK.EQ RATE RECEIVED REDUCE REGEXEXTRACT REGEXREPLACE REGEXTEST REPLACE REPLACEB REPT
RIGHT RIGHTB ROMAN ROUND ROUNDDOWN ROUNDUP ROW ROWS RRI RSQ SCAN SEARCH SEARCHB SEC SECH SECOND SEQUENCE SERIESSUM
SHEET SHEETS SIGN SIN SINH SKEW SKEW.P SLN SLOPE SMALL SORT SORTBY SQRT SQRTPI STANDARDIZE STDEV STDEV.P STDEV.S
STDEVA STDEVP STDEVPA STEYX SUBSTITUTE SUBTOTAL SUM SUMIF SUMIFS SUMPRODUCT SUMSQ SUMX2MY2 SUMX2PY2 SUMXMY2 SWITCH
SYD T TAKE TAN TANH TBILLEQ TBILLPRICE TBILLYIELD TDIST T.DIST T.DIST.2T T.DIST.RT TEXT TEXTAFTER TEXTBEFORE TEXTJOIN
TEXTSPLIT TIME TIMEVALUE TINV T.INV T.INV.2T TOCOL TODAY TOROW TRANSPOSE TREND TRIM TRIMMEAN TRIMRANGE TRUE TRUNC
TTEST T.TEST _TRO_ALL _TRO_LEADING _TRO_TRAILING TYPE UNICHAR UNICODE UNIQUE UPPER VALUE VALUETOTEXT VAR VAR.P VAR.S VARA VARP VARPA VDB VLOOKUP VSTACK
WEEKDAY WEEKNUM WEIBULL WEIBULL.DIST WORKDAY WORKDAY.INTL WRAPCOLS WRAPROWS XIRR XLOOKUP XMATCH XNPV XOR YEAR
YEARFRAC YIELD YIELDDISC YIELDMAT Z.TEST ZTEST ANCHORARRAY SINGLE
""".split())
ONLINE = frozenset("WEBSERVICE IMAGE IMPORTCSV IMPORTTEXT RTD DDE DDEAUTO CALL REGISTER REGISTER.ID PY STOCKHISTORY "
                   "TRANSLATE DETECTLANGUAGE COPILOT FIELDVALUE".split())
PREFIX = re.compile(r"(?:_xlfn\.|_xlws\.|_xludf\.)+", re.I)
CALLED = re.compile(r"(_xleta\.)?([^\W\d][\w.]*)\s*(\()?", re.I)
REMOTE = re.compile(r"\s*(?:[a-z][a-z0-9+.-]+:|[\\/]{2})", re.I)
CELL = re.compile(r"(\$?)([A-Za-z]{1,3})?(\$?)(\d+)?$")


def scan(formula):
    """(code, quoted names): the formula with strings, quoted sheet names and structured [..] references blanked, and
    the texts that were between single quotes. code is None when quotes or brackets do not close."""
    out, quoted, i, depth, n = [], [], 0, 0, len(formula)
    while i < n:
        c = formula[i]
        if depth:
            if c == "'":  # escape inside a structured reference: T[a'#b]
                i += 2
                continue
            depth += (c == "[") - (c == "]")
        elif c == "[":
            depth = 1
        elif c in "\"'":
            j = i + 1
            while j < n and not (formula[j] == c and formula[j + 1:j + 2] != c):
                j += 2 if formula[j] == c else 1
            if j >= n:
                return None, quoted
            if c == "'":
                quoted.append(formula[i + 1:j])
            out.append(c + c)
            i = j + 1
            continue
        else:
            out.append(c)
        i += 1
    return (None if depth else "".join(out)), quoted


def code_of(formula):
    return scan(formula)[0]


def outside_call(formula, names=()):
    """Why this formula is not safe to open (a function outside the local list, a remote file, a DDE link) or None.
    `names` = the LAMBDA names of the file (their formulas are checked too, so calling one is fine)."""
    code, quoted = scan(formula)
    # a file written as a web or network address: '\\server\[a.xlsx]S'!A1
    # (a sheet name cannot hold : / or \, so these are never a sheet)
    bare = re.sub(r'"[^"]*"', '""', formula)
    if any(REMOTE.match(q) for q in quoted) or re.search(r"\[\s*(?:[a-z][a-z0-9+.-]+:[/\\]|[\\/]{2})", bare, re.I):
        return "remote file reference"
    if code is None:
        return "quotes or brackets that do not close"
    if "|" in code:
        return "DDE"
    known = {n.lower() for n in names}
    for eta, name, called in CALLED.findall(PREFIX.sub("", code)):
        upper = name.upper()
        if upper.startswith("_XLPM."):  # a LAMBDA / LET parameter: what it holds is checked where it is bound
            continue
        if eta or upper in ONLINE:
            if upper not in LOCAL:
                return upper
        elif called and upper not in LOCAL and name.lower() not in known:
            return upper
    return None


def _part(text):
    """(dollar_col, column number or None, dollar_row, row or None) of "B$4", "C" or "7"; None for a name."""
    m = CELL.match(text)
    if not m or not (m.group(2) or m.group(4)):
        return None
    d1, col, d2, row = m.groups()
    if col is None:
        d1, d2 = "", d1 or d2
    number = column_index_from_string(col.upper()) if col else None
    if number and number > 16384:  # past XFD: a name such as YTD2026
        return None
    return d1, number, d2, int(row) if row else None


def _text(part):
    d1, col, d2, row = part
    return (d1 + get_column_letter(col) if col else "") + (f"{d2}{row}" if row else "")


def split_reference(ref, home):
    """(sheet prefix as written, sheet name, [parts]) or None for names, structured and external references."""
    prefix, bang, cells = ref.rpartition("!")
    if "[" in ref or "]" in ref:
        return None
    sheet = home
    if bang:
        sheet = prefix[1:-1].replace("''", "'") if prefix.startswith("'") else prefix
        if "!" in prefix:
            raise Refused(f"reference written as {ref}: not handled")
    parts = [_part(p) for p in cells.split(":")]
    if len(parts) > 2 or any(p is None for p in parts) or (len(parts) == 1 and not (parts[0][1] and parts[0][3])):
        return None
    return prefix + bang, sheet, parts


def move_address(address, by_row, last, inserted):
    """Cell address on the changed sheet after the insertion."""
    part = list(_part(address))
    axis = 3 if by_row else 1
    if inserted and part[axis] > last:
        part[axis] += 1
    return _text(tuple(part))


LOOKUPS = {"VLOOKUP", "HLOOKUP", "XLOOKUP", "INDEX", "MATCH"}
# the closed list: over a range of the whole block these mean the same with one more line
SAFE = {"SUM", "AVERAGE", "MIN", "MAX", "COUNT", "COUNTA", "SUBTOTAL", "SUMIF", "SUMIFS", "COUNTIF", "COUNTIFS",
        "AVERAGEIF", "AVERAGEIFS", "MINIFS", "MAXIFS", "SUMPRODUCT", "RANK", "RANK.EQ", "RANK.AVG", "SERIES"}
# functions whose argument can be a range: one cell of the last line is widened there, elsewhere it moves
RANGED = SAFE | LOOKUPS | {"MEDIAN", "PRODUCT", "STDEV", "LARGE", "SMALL", "AND", "OR", "NPV", "IRR", "CONCAT"}
THIS_ROW = re.compile(r"^[^\[\]!]*\[(?:@|\[#This Row\])", re.I)
VOLATILE = re.compile(r"(?<![\w.])(?:_xlfn\.)?(NOW|TODAY|RAND|RANDBETWEEN|RANDARRAY|CELL|INFO)\s*\(", re.I)
RUNTIME = re.compile(r"(?<![\w.])(INDIRECT|OFFSET)\s*\(", re.I)


class Error(str):
    """An error value of a cell ("#N/A"), to tell it apart from a text that looks like one."""


def _tokens(formula):
    try:
        return Tokenizer(formula).items
    except Exception:
        raise Refused(f"cannot read the formula {formula[:80]}")


def _operands(formula):
    """[(token, innermost function or "")] for every reference or name of the formula."""
    stack, out = [], []
    for token in _tokens(formula):
        if token.type == "FUNC":
            if token.subtype == "OPEN":
                stack.append(PREFIX.sub("", token.value[:-1]).upper())
            else:
                stack.pop()
        elif token.type == "OPERAND" and token.subtype == "RANGE":
            out.append((token.value, stack[-1] if stack else ""))
    return out


def _name_target(ref, home, names):
    """The formula of a defined name (sheet-local first), or None."""
    lower = {k.lower(): v for k, v in names.items()}
    plain = ref.rpartition("!")[2].lower()
    return lower.get(f"{home.lower()}!{plain}") or lower.get(f"'{home.lower()}'!{plain}") or lower.get(ref.lower()) \
        or lower.get(plain)


def _resolve(ref, home, names, seen=()):
    """[(prefix, sheet, parts) or None] behind a reference, following names that point to names; [] for a constant."""
    found = split_reference(ref, home)
    if found:
        return [found]
    target = _name_target(ref, home, names)
    if target is None or ref.lower() in seen:
        return [None]
    out = []
    for inner, _ in _operands(target):
        out += _resolve(inner, home, names, seen + (ref.lower(),))
    return out


def _filled(cell):
    return cell is not None and (cell[0] is not None or cell[1] != "")


def block_of(cells, by_row, last, given, sheet="", tables=()):
    """(first, last) column (row) of the block the new line belongs to. A column separates two blocks only if it is
    empty from the header to the last line; an Excel table is taken whole, and so is what lies past a gap but reads
    the same line."""
    at = (lambda line, i: (line, i)) if by_row else (lambda line, i: (i, line))
    filled = lambda line, i: _filled(cells.get(at(line, i)))
    occupied = sorted(i for i in {k[1 if by_row else 0] for k in cells} if filled(last, i) or filled(last - 1, i))
    low = min(given) if given else (occupied[0] if occupied else 1)
    high = max(given) if given else low
    axis = 3 if by_row else 1
    while True:
        was = low, high
        top = last
        while top > 1 and any(filled(n, i) for n in (top - 1, top - 2) if n for i in range(low, high + 1)):
            top -= 1  # one empty line inside the block does not hide its header
        used = lambda i: any(filled(n, i) for n in range(top, last + 1))
        while low > 1 and used(low - 1):
            low -= 1
        while used(high + 1):
            high += 1
        for key, address in dict(tables).items():
            c1, r1, c2, r2 = _cells(address)
            lines, across = ((r1, r2), (c1, c2)) if by_row else ((c1, c2), (r1, r2))
            if key.split("|")[0] == sheet and lines[0] <= last <= lines[1] and across[0] <= high and across[1] >= low:
                low, high = min(low, across[0]), max(high, across[1])
        for key, (formula, _) in cells.items():
            line, i = key if by_row else key[::-1]
            if line != last or not formula or low <= i <= high:
                continue
            for ref, _ in _operands(formula):
                found = None if "[" in ref else split_reference(ref, sheet)
                if found and found[1].lower() == sheet.lower() and all(
                        p[axis] == last and p[axis - 1] != "$" and p[4 - axis] is not None
                        and low <= p[4 - axis] <= high for p in found[2]):
                    low, high = min(low, i), max(high, i)
        if (low, high) == was:
            return low, high


def _address(key):
    return f"{get_column_letter(key[1])}{key[0]}"


def _boxes(formula, home, names, tables):
    """[(sheet lower, row1, col1, row2, col2)] the formula reads."""
    out = []
    for ref, _ in _operands(formula):
        if "[" in ref:
            table = ref.split("[", 1)[0].lower()
            for key, address in tables.items():
                if key.split("|")[1].lower() == table or (not table and key.split("|")[0] == home):
                    c1, r1, c2, r2 = _cells(address)
                    out.append((key.split("|")[0].lower(), r1, c1, r2, c2))
            continue
        for found in _resolve(ref, home, names):
            if found:
                c1, r1, c2, r2 = _cells(":".join(_text(p) for p in found[2]))
                out.append((found[1].lower(), r1, c1, r2, c2))
    return out


def volatile_cells(state):
    """{(sheet, row, column)} whose value changes by itself (NOW, RAND...) or reads one that does."""
    formulas = {(home, key): f for home, cells in state["cells"].items() for key, (f, _) in cells.items() if f}
    out = {k for k, f in formulas.items() if VOLATILE.search(code_of(f) or f)}
    if not out:
        return out
    boxes = {k: _boxes(f, k[0], state["names"], state["tables"]) for k, f in formulas.items() if k not in out}
    fresh = set(out)
    while fresh:
        fresh = {k for k, b in boxes.items() if k not in out and any(
            s == sheet.lower() and r1 <= r <= r2 and c1 <= c <= c2
            for sheet, (r, c) in fresh for s, r1, c1, r2, c2 in b)}
        out |= fresh
    return out


def first_data_line(cells, by_row, last, span):
    """The first line of figures under the header, or None when where the block begins is not certain: no header, a
    partial one (empty corner), numbers in it, text among the figures, or nothing but text."""
    at = (lambda line, i: (line, i)) if by_row else (lambda line, i: (i, line))
    filled = lambda line, i: _filled(cells.get(at(line, i)))
    across = range(span[0], span[1] + 1)
    top = last
    while top > 1 and any(filled(top - 1, i) for i in across):
        top -= 1
    used = [i for i in across if any(filled(n, i) for n in range(top, last + 1))]
    while top < last and len(used) > 1 and sum(filled(top, i) for i in used) == 1:
        top += 1  # a title above the header
    header = [cells.get(at(top, i)) for i in used]
    if top >= last or not all(c and c[0] is None and isinstance(c[1], str) and c[1] for c in header):
        return None
    figures = False
    for i in used:
        kinds = {c[0] is None and isinstance(c[1], str) for n in range(top + 1, last + 1)
                 if _filled(c := cells.get(at(n, i)))}
        if len(kinds) > 1:
            return None
        figures = figures or kinds == {False}
    return top + 1 if figures else None


def _retoken(formula, change):
    """The formula with every reference replaced by what change(token text, function around it) returns."""
    if not formula or not formula.startswith("="):
        return formula
    items, stack = _tokens(formula), []
    for token in items:
        if token.type == "FUNC":
            if token.subtype == "OPEN":
                stack.append(PREFIX.sub("", token.value[:-1]).upper())
            else:
                stack.pop()
        elif token.type == "OPERAND" and token.subtype == "RANGE":
            head = token.value.rpartition("!")[0].strip("'")
            if ":" in head and "[" not in head:
                raise Refused(f"3D reference {token.value}: not handled")
            token.value = change(token.value, stack[-1] if stack else "")
    return "=" + "".join(t.value for t in items)


class Block:
    """The block the new line belongs to, and how a reference stands to its old last line."""

    def __init__(self, sheet, by_row, last, inserted, first, across):
        self.sheet, self.by_row, self.last, self.inserted = sheet, by_row, last, inserted
        self.first, self.across = first, across
        self.axis = 3 if by_row else 1  # index of the line in the (dollar, column, dollar, row) of a reference end

    def look(self, ref, home):
        """(prefix, parts, first line, last line) of a reference to the block's sheet, or None."""
        found = split_reference(ref, home)
        if not found or found[1].lower() != self.sheet.lower():
            return None
        prefix, _, parts = found
        lines = [p[self.axis] for p in parts]
        low, high = (1, 10 ** 7) if lines[0] is None else (min(lines), max(lines))
        return prefix, parts, low, high

    def reads(self, ref, home):
        """True when the reference takes in a cell of the old last line of the block."""
        found = self.look(ref, home)
        if not found or not found[2] <= self.last <= found[3]:
            return False
        others = [p[4 - self.axis] for p in found[1]]
        return others[0] is None or any(min(others) <= i <= max(others) for i in self.across)

    def own_line(self, ref, home):
        """A relative reference to the line itself: =B5*C5 written on line 5."""
        found = self.look(ref, home)
        return bool(found) and found[2] == found[3] == self.last \
            and all(p[self.axis - 1] != "$" for p in found[1])

    def safe(self, ref, home, function):
        """The whole block inside a function of the closed list: it takes the new line without doubt."""
        found = self.look(ref, home)
        if not found or self.first is None or function not in SAFE:
            return False
        _, parts, low, high = found
        if parts[0][self.axis] is None:
            return True
        return (len(parts) == 2 and low <= self.first and high >= self.last
                and parts[0][self.axis - 1] == parts[1][self.axis - 1])

    def one_of_many(self, reader):
        """=B2+B3+B4: a single cell of the last line next to single cells of earlier lines cannot be widened."""
        single, other = False, False
        for ref, function in _references(reader["formula"]):
            found = None if "[" in ref else self.look(ref, reader["home"])
            if found and found[2] == found[3] and function not in RANGED:
                single = single or found[2] == self.last
                other = other or found[2] < self.last
        return single and other

    def write(self, ref, home, function, grow):
        """The reference as it reads after the new line: moved, and widened or moved along when `grow`."""
        found = split_reference(ref, home)
        if not found or found[1].lower() != self.sheet.lower():
            return ref
        prefix, _, parts = found
        axis, last = self.axis, self.last
        new = [p if p[axis] is None or not (self.inserted and p[axis] > last)
               else p[:axis] + (p[axis] + 1,) + p[axis + 1:] for p in parts]
        if grow and self.reads(ref, home):
            lines = [p[axis] for p in parts]
            after = lambda p: p[:axis] + (last + 1,) + p[axis + 1:]
            if None not in lines and max(lines) == last:
                if len(parts) == 2 and min(lines) < last:
                    new = [new[0], after(parts[1])] if lines[1] == last else [after(parts[0]), new[1]]
                elif function in RANGED:  # one cell (or one line): it becomes two
                    new = [new[0], after(parts[-1])]
                else:
                    new = [after(p) for p in parts]
        return ref if new == parts else prefix + ":".join(_text(p) for p in new)


def _references(formula):
    return [(r, f) for r, f in _operands(formula)] if formula and formula.startswith("=") else []


def _structured(ref, home, tables):
    """The "sheet|table" a structured reference to a whole column reads, or None."""
    if "[" not in ref or THIS_ROW.match(ref):
        return None
    name = ref.split("[", 1)[0].lower()
    return next((k for k in tables if k.split("|")[1].lower() == name), None)


def readers(before, block, span):
    """[reader] = everything that reads the old last line: {id, kind, formula, safe, auto, runtime, ...}.
    `safe`: it takes the new line by itself. `auto`: Excel widens it when inserting (it cannot be left as it was)."""
    sheet, out = block.sheet, []
    axis_line = 0 if block.by_row else 1
    remote = re.compile(r"""INDIRECT\(\s*"'?(?!%s'?!)[^"'!]+'?![^"]*"\s*\)""" % re.escape(sheet), re.I)

    def judge(formula, home, on_line):
        """None when it does not read the line, else (safe, auto, runtime)."""
        if RUNTIME.search(code_of(formula) or "") and not (remote.search(formula) and "OFFSET" not in formula.upper()):
            return False, False, True
        hits = [(r, f) for r, f in _references(formula) if "[" not in r and block.reads(r, home)
                and not (on_line and block.own_line(r, home))]
        if not hits:
            return None
        auto = any(block.look(r, home)[3] > block.last for r, _ in hits)
        return all(block.safe(r, home, f) for r, f in hits), auto, False

    def add(ident, kind, formula, home, on_line=False, **more):
        verdict = judge(formula, home, on_line)
        if verdict:
            out.append(dict(more, id=ident, kind=kind, formula=formula, home=home, on_line=on_line,
                            # a list, format or print area that goes on past the line takes the new one by itself
                            safe=verdict[0] or (verdict[1] and kind in ("print", "fixed")),
                            auto=verdict[1], runtime=verdict[2]))

    for home, cells in before["cells"].items():
        for key, (formula, value) in cells.items():
            if formula:
                on_line = home == sheet and key[axis_line] == block.last and key[1 - axis_line] in block.across
                add(f"{home}!{_address(key)}", "cell", formula, home, on_line, key=key, value=value)
    for name, formula in before["names"].items():
        add(f"nome:{name}", "name", formula, "", name=name)
    charts = sorted({k.rpartition("|")[0] for k in before["series"]})
    for key, formula in before["series"].items():
        chart, _, number = key.rpartition("|")
        add(f"grafico:{charts.index(chart) + 1}/serie:{number}", "series", formula, "", key=key)
    for home, address in before["print"].items():
        for piece in address.split(","):
            add(f"stampa:{home}", "print", "=" + piece, home)
    fixed = []  # what cannot be rewritten from here: it can only stay as it is
    for home, applies, formula in before["cf"]:
        fixed.append((f"cf:{home}!{applies.split(',')[0]}", formula, home))
    for home, formulas in before["validations"].items():
        fixed += [(f"dv:{home}#{n}", f, home) for n, f in enumerate(formulas, 1)]
    for home, formulas in before["sparklines"].items():
        fixed += [(f"sparkline:{home}#{n}", f, home) for n, f in enumerate(formulas, 1)]
    for name, where, ref in before["pivots"]:
        if ref and where:
            fixed.append((f"pivot:{name}", "=" + ref, where))
    for ident, formula, home in fixed:
        if formula.startswith("=") and ident not in {r["id"] for r in out}:
            add(ident, "fixed", formula, home)
    seen = set()
    return [r for r in out if not (r["id"] in seen or seen.add(r["id"]))]


def _line_copy(formula, block, names, tables):
    """(formula of the new line from a last-line formula, certain?). Certain: only cells of the same line, fixed cells
    elsewhere, structured columns and whole-block ranges."""
    sheet, sure = block.sheet, True
    for ref, function in _references(formula):
        if "[" in ref:
            sure = sure and bool(THIS_ROW.match(ref) or _structured(ref, sheet, tables)
                                 or (ref.startswith("[") and any(k.split("|")[0] == sheet for k in tables)))
            continue
        if block.own_line(ref, sheet) or block.safe(ref, sheet, function):
            continue
        direct = split_reference(ref, sheet)
        for found in _resolve(ref, sheet, names):
            if not found:
                sure = sure and _name_target(ref, sheet, names) is not None
                continue
            _, where, parts = found
            fixed = all((p[1] is None or p[0] == "$") and (p[3] is None or p[2] == "$") for p in parts)
            if where.lower() != sheet.lower():
                sure = sure and fixed
            else:
                line = parts[0][block.axis]
                sure = sure and fixed and len(parts) == 1 and line is not None \
                    and not (block.first or 1) <= line <= block.last
            if not direct and not sure:
                break

    def move(ref, function):
        found = None if "[" in ref else split_reference(ref, sheet)
        if not found:
            return ref
        prefix, where, parts = found
        same, axis, last = where.lower() == sheet.lower(), block.axis, block.last
        new = []
        for part in parts:
            line = part[axis]
            if line is not None:  # as Excel copies it: what is not $ follows, and lines pushed down move
                line += (part[axis - 1] != "$") + (same and block.inserted and line > last)
                part = part[:axis] + (line,) + part[axis + 1:]
            new.append(part)
        return ref if new == parts else prefix + ":".join(_text(p) for p in new)

    grown = _retoken(formula, lambda r, f: block.write(r, sheet, f, True) if block.safe(r, sheet, f) else r) \
        if any(block.safe(r, sheet, f) for r, f in _references(formula) if "[" not in r) else formula
    if grown != formula:  # already widened and moved: only the own-line cells still have to follow
        return _retoken(grown, lambda r, f: move(r, f) if block.own_line(r, sheet) else r), sure
    return _retoken(formula, move), sure


def _evaluate(reader, formula):
    """What Excel can add up to show what a name, a series or a print area takes in."""
    if reader["kind"] == "series":
        refs = [r for r, _ in _references(formula)]
        return refs[-1] if refs else ""
    return formula[1:]


def plan(before, by_row, last, kind, given, choices=None):
    """What Excel has to change, what the workbook must then look like, and what only the caller can decide.
    `choices` = {"extend": [id], "keep": [id], "set": {id: formula}}."""
    choices = choices or {}
    sheet = before["sheet"]
    axis_line = 0 if by_row else 1
    mine = before["cells"][sheet]
    span = block_of(mine, by_row, last, given, sheet, before["tables"])
    at = (lambda line, i: (line, i)) if by_row else (lambda line, i: (i, line))
    across = set(range(span[0], span[1] + 1)) | set(given)
    word = "row" if by_row else "column"
    if not any(_filled(mine.get(at(last, i))) for i in across):
        raise Refused(f"{word} {last} of the block is empty: give the last {word} that holds data")
    extend = kind == "continue"
    target = {k[1 - axis_line] for k, c in mine.items() if k[axis_line] == last + 1 and _filled(c)}
    taken = bool(target & across)
    beside = bool(target - across)
    inserted = taken or (extend and not beside)
    warnings = []
    if inserted and beside:
        warnings.append(f"the {word} inserted also splits what stands beside the block: check it")
    for name, address in before["tables"].items():
        rows = [_part(p)[3] for p in address.split(":")]
        if not extend and inserted and by_row and name.split("|")[0] == sheet and rows[0] <= last < rows[-1]:
            raise Refused("the line under the block belongs to the same Excel table (totals row?): use --kind "
                          "continue, or write below the table with openpyxl")
    first = first_data_line(mine, by_row, last, span) if extend else None
    block = Block(sheet, by_row, last, inserted, first, across)
    found = readers(before, block, span) if extend else []
    listed = {r["id"].lower(): r for r in found if not r["safe"]}

    # ---- the new line
    line = {}
    if extend:
        for i in range(span[0], span[1] + 1):
            cell = mine.get(at(last, i))
            if i in given or not cell:
                continue
            if cell[0] is None:
                warnings.append(f"no value given for {word == 'row' and 'column' or 'row'} "
                                f"{get_column_letter(i) if by_row else i}: left empty")
                continue
            formula, sure = _line_copy(cell[0], block, before["names"], before["tables"])
            spot = _address(at(last + 1, i))
            line[i] = {"id": f"nuova:{sheet}!{spot}", "address": spot, "formula": formula, "source": cell[0],
                       "safe": sure}
            if not sure:
                listed[line[i]["id"].lower()] = dict(line[i], kind="new", home=sheet, auto=False, runtime=False)

    # ---- the choices
    chosen = {}
    for how in ("extend", "keep", "set"):
        for given_id in choices.get(how, ()):
            key = given_id.strip().lower()
            if key not in listed:
                raise Refused(f"--{how} {given_id}: not one of the listed readers"
                              + (f" ({', '.join(r['id'] for r in listed.values())})" if listed else ""))
            if key in chosen:
                raise Refused(f"two choices for {given_id}")
            reader = listed[key]
            if how == "keep" and reader["auto"]:
                raise Refused(f"--keep {given_id}: the new {word} falls inside its range, Excel takes it in: use "
                              "--extend or --set")
            if how != "keep" and (reader["kind"] == "fixed" or (reader["kind"] == "print" and how == "set")):
                raise Refused(f"--{how} {given_id}: this can only be kept here (--keep), then change it in Excel")
            if how == "extend" and reader["runtime"]:
                raise Refused(f"--extend {given_id}: it builds its reference at run time: use --keep or --set")
            formula = choices[how][given_id] if how == "set" else None
            if how == "extend" and reader["kind"] != "new" and block.one_of_many(reader):
                raise Refused(f"--extend {given_id}: it adds up single cells of several lines, moving one would drop "
                              "a line: write the formula with --set")
            chosen[key] = (how, formula)

    # on the last line itself, the references to the line stay where they are: =B5/SUM(B$2:B$5) keeps B5
    move = lambda formula, home, grow, on_line=False: _retoken(formula, lambda r, f: r if "[" in r else block.write(
        r, home or sheet, f, grow and not (on_line and block.own_line(r, home or sheet))))

    def area(address, home, grow):
        return ",".join(move("=" + a, home, grow)[1:] for a in address.split(","))

    out = {"insert": inserted, "low": span[0], "high": span[1], "formulas": [], "names": {}, "series": {},
           "print": {}, "tables": {}, "probes": [], "warnings": warnings, "volatile": volatile_cells(before),
           "pending": [], "done": [], "grown": set(), "changed_names": set(), "resized": set(),
           "expected": {"formulas": {}, "names": {}, "series": {}, "print": {}, "tables": {}, "line": {}}}
    expected = out["expected"]
    by_id = {r["id"]: r for r in found}

    def verdict(reader_id):
        """(how, formula to write) of one reader, or of anything that does not read the line."""
        reader = by_id.get(reader_id)
        if not reader:
            return None, None
        if reader["safe"]:
            return "safe", None
        return chosen.get(reader_id.lower(), (None, None))

    def settle(reader_id, formula, home, on_line=False):
        """The formula the result must hold."""
        how, written = verdict(reader_id)
        if how == "set":
            return written
        return move(formula, home, how in ("safe", "extend"), on_line)

    for home, cells in before["cells"].items():
        for key, (formula, _) in cells.items():
            if not formula:
                continue
            ident = f"{home}!{_address(key)}"
            spot = move_address(_address(key), by_row, last, inserted) if home == sheet else _address(key)
            new = settle(ident, formula, home, home == sheet and key[axis_line] == last and key[1 - axis_line] in across)
            expected["formulas"][f"{home}!{spot}"] = new
            if new != move(formula, home, False):
                out["formulas"].append({"sheet": home, "address": spot, "formula": new})
    for kind_of, prefix in (("names", "nome:"), ("series", None)):
        charts = sorted({k.rpartition("|")[0] for k in before["series"]})
        for key, formula in before[kind_of].items():
            ident = prefix + key if prefix else \
                f"grafico:{charts.index(key.rpartition('|')[0]) + 1}/serie:{key.rpartition('|')[2]}"
            new = settle(ident, formula, "")
            expected[kind_of][key] = new
            if new != move(formula, "", False):
                out[kind_of][key] = new
                if kind_of == "names":
                    out["changed_names"].add(key.rpartition("!")[2].lower())
    for home, address in before["print"].items():
        how = verdict(f"stampa:{home}")[0]
        expected["print"][home] = out["print"][home] = area(address, home, how in ("safe", "extend"))
    for key, address in before["tables"].items():
        home = key.split("|")[0]
        rows = address
        if home == sheet and extend:
            c1, r1, c2, r2 = _cells(address)
            ends, sides = ((r1, r2), (c1, c2)) if by_row else ((c1, c2), (r1, r2))
            if ends[1] == last and sides[0] <= span[1] and sides[1] >= span[0]:
                end = address.split(":")[1]
                part = _part(end)
                part = part[:block.axis] + (last + 1,) + part[block.axis + 1:]
                rows = address.split(":")[0] + ":" + _text(part)
                out["resized"].add(key)
            elif ends[0] <= last < ends[1] and inserted:
                rows = area(address, home, False)
                out["resized"].add(key)
            else:
                rows = area(address, home, False)
        else:
            rows = area(address, home, False)
        expected["tables"][key] = out["tables"][key] = rows

    for i, item in line.items():
        how, written = ("safe", None) if item["safe"] else chosen.get(item["id"].lower(), (None, None))
        formula = written if how == "set" else "" if how == "keep" else item["formula"]
        out["formulas"].append({"sheet": sheet, "address": item["address"], "formula": formula})
        if how is not None:
            expected["line"][i] = formula
        if how in ("extend", "keep", "set"):
            out["done"].append((item["id"], how, item["source"], formula or "(empty)", None))

    # ---- what was decided, and what still has to be
    for reader in found:
        how, written = verdict(reader["id"])
        if how:
            if how != "keep":
                out["grown"].add(reader["id"])
            elif reader["runtime"]:
                out["grown"].add(reader["id"])
            new = written if how == "set" else move(reader["formula"], reader["home"], how in ("safe", "extend"),
                                                    reader["on_line"])
            out["done"].append((reader["id"], how, reader["formula"], new, reader.get("value")))
    for reader in listed.values():
        if reader["id"].lower() in chosen:
            continue
        probe = {"id": reader["id"], "kind": reader["kind"], "sheet": reader["home"] or sheet, "address": "",
                 "extend": None, "keep": None}
        if reader["kind"] == "new":
            probe.update(address=reader["address"], extend=reader["formula"], keep="")
        else:
            formula, home = reader["formula"], reader["home"]
            grown = None if reader["runtime"] or reader["kind"] == "fixed" or block.one_of_many(reader) \
                else move(formula, home, True, reader["on_line"])
            kept = None if reader["auto"] else move(formula, home, False)
            if reader["kind"] == "cell":
                probe["address"] = move_address(_address(reader["key"]), by_row, last, inserted) \
                    if home == sheet else _address(reader["key"])
                probe.update(extend=grown, keep=kept, now=reader["value"])
            elif reader["kind"] in ("name", "series"):
                probe.update(extend=grown and _evaluate(reader, grown), keep=kept and _evaluate(reader, kept),
                             now=_evaluate(reader, formula))
        probe["grown"] = None if reader["kind"] == "new" else grown
        out["probes"].append(probe)
        new = reader["kind"] == "new"
        out["pending"].append({
            "id": reader["id"], "kind": reader["kind"], "value": reader.get("value"),
            "formula": reader["source"] if new else reader["formula"],
            "extend": reader["formula"] if new else probe["grown"],
            "keep": None if reader["auto"] else "" if new else move(reader["formula"], reader["home"], False)})
    return out


def _same(a, b):
    return re.sub(r"\s", "", str(a)).upper() == re.sub(r"\s", "", str(b)).upper()


def _equal(a, b):
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= 1e-9 * max(1, abs(a))
    return type(a) is type(b) and a == b


def check_new_line(written, planned, values, date1904=False, tables=()):
    """Problems of the new line: `written` = {column or row number: (formula or None, value)} read back from Excel,
    `values` = {number: what was asked}."""
    problems = []
    epoch = datetime.date(1904, 1, 1) if date1904 else datetime.date(1899, 12, 30)
    for number in set(written) | set(values) | set(planned["expected"]["line"]):
        formula, value = written.get(number, (None, ""))
        if number in values:
            asked = values[number]
            if isinstance(asked, str) and asked.startswith("="):
                # inside its own table Excel drops the table name
                short = lambda f: re.sub("|".join(rf"(?<![\w.]){re.escape(t)}(?=\[)" for t in tables) or "$^", "", f)
                good = formula is not None and _same(short(formula), short(asked))
            elif isinstance(asked, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", asked):
                good = value == (datetime.date.fromisoformat(asked) - epoch).days
            elif isinstance(asked, str):
                good = value == asked
            elif asked is None:
                good = value == ""
            else:
                good = not isinstance(value, str) and abs(value - asked) <= 1e-9 * max(1, abs(asked))
        elif number in planned["expected"]["line"]:
            asked = planned["expected"]["line"][number]
            good = formula is not None and _same(formula, asked) if asked else formula is None and value == ""
            asked = asked or "empty"
        else:
            asked, good = "empty", value == "" and formula is None
        if not good:
            problems.append(f"new line, position {number}: expected {asked}, found {formula or value!r}")
    return problems


def _cells(address):
    """(first column, first row, last column, last row) of "$A$1:$C$4"; whole rows or columns reach far."""
    a, _, b = address.replace("$", "").partition(":")
    a, b = _part(a), _part(b or a)
    return a[1] or 1, a[3] or 1, b[1] or 16384, b[3] or 1048576


def _covers(areas, address):
    c1, r1, c2, r2 = _cells(address)
    boxes = [_cells(x) for x in areas]
    corners = [(c1, r1), (c2, r2), (c1, r2), (c2, r1)]
    return all(any(x1 <= c <= x2 and y1 <= r <= y2 for x1, y1, x2, y2 in boxes) for c, r in corners)


def _value(v):
    if isinstance(v, float):
        return f"{v:.10g}"
    return "empty" if v in (None, "") else str(v)


def explained(after, planned, sheet):
    """Cells of the result whose value may differ from before: those that take the new line, and what reads them."""
    cells = {(h, k): c[0] for h, grid in after["cells"].items() for k, c in grid.items() if c[0]}
    grown = {i.lower() for i in planned["grown"]}
    out = set()
    for (home, key), formula in cells.items():
        refs = [r for r, _ in _operands(formula)]
        wanted = planned["expected"]["formulas"].get(f"{home}!{_address(key)}")
        refs += [r for r, _ in _references(wanted)]
        if f"{home}!{_address(key)}".lower() in planned["moved_ids"] \
                or any(r.rpartition("!")[2].lower() in planned["changed_names"] for r in refs) \
                or any(_structured(r, home, planned["resized"]) for r in refs) \
                or (any(r.startswith("[") and not THIS_ROW.match(r) for r in refs)  # [Col] inside its own table
                    and any(k.split("|")[0] == home for k in planned["resized"])):
            out.add((home, key))
    boxes = {k: _boxes(f, k[0], after["names"], after["tables"]) for k, f in cells.items() if k not in out}
    fresh = set(out)
    while fresh:
        fresh = {k for k, b in boxes.items() if k not in out and any(
            h.lower() == s and r1 <= r <= r2 and c1 <= c <= c2
            for h, (r, c) in fresh for s, r1, c1, r2, c2 in b)}
        out |= fresh
    return out


def compare(before, after, planned, by_row, last, kind, values=None):
    """(lines to print, problems). Every formula, name, series and table must be as planned; a cell that was there may
    change value only if it takes the new line or reads one that does (separate: none may); the new line must hold
    what was asked; no new error."""
    sheet, inserted = before["sheet"], planned["insert"]
    expected, lines, problems = planned["expected"], [], []
    values = values or {}
    line = 0 if by_row else 1
    block = set(range(planned["low"], planned["high"] + 1)) | set(values)

    def moved(key):
        if inserted and key[line] > last:
            key = (key[0] + by_row, key[1] + (not by_row))
        return key

    def on_new_line(home, key):
        return home == sheet and key[line] == last + 1 and key[1 - line] in block

    def now_at(ident):
        home, _, address = ident.rpartition("!")
        return f"{home}!{move_address(address, by_row, last, inserted)}" if home == sheet else ident

    planned["moved_ids"] = {now_at(i).lower() for i in planned["grown"] if "!" in i and ":" not in i.split("!")[0]}
    actual = {f"{home}!{_address(k)}": c for home, cells in after["cells"].items() for k, c in cells.items() if c[0]}
    for key, formula in expected["formulas"].items():
        if key not in actual:
            problems.append(f"formula {key} {formula} is gone")
        elif not _same(actual[key][0], formula):
            problems.append(f"{key} should read {formula} but reads {actual[key][0]}")
    for home, cells in after["cells"].items():
        for key, (formula, _) in cells.items():
            if formula and f"{home}!{_address(key)}" not in expected["formulas"]:
                if on_new_line(home, key):
                    lines.append(f"new line: {_address(key)} {formula}")
                else:
                    problems.append(f"unexpected formula {home}!{_address(key)} {formula}")

    written = {k[1 - line]: c for k, c in after["cells"].get(sheet, {}).items() if on_new_line(sheet, k)}
    problems += check_new_line(written, planned, values, before.get("date1904", False),
                               [k.split("|")[1] for k in before["tables"] if k.split("|")[0] == sheet])

    may = explained(after, planned, sheet) if kind == "continue" else set()
    changed, skipped = [], 0
    for home, cells in before["cells"].items():
        then = after["cells"].get(home, {})
        same = set()
        for key, (formula, value) in cells.items():
            spot = moved(key) if home == sheet else key
            same.add(spot)
            if (home, key) in planned["volatile"]:
                skipped += 1
                continue
            now = then.get(spot, (None, ""))[1]
            if not _equal(value, now) and (home, spot) not in may:
                changed.append(f"{home}!{_address(spot)}: {_value(value)} -> {_value(now)}")
        for key, (_, value) in then.items():
            if key not in same and value != "" and not on_new_line(home, key) and (home, key) not in may:
                changed.append(f"{home}!{_address(key)}: empty -> {_value(value)}")
    if changed:
        problems.append("cells that were there would change" + ("" if kind == "separate" else
                        " without reading anything that takes the new line") + ": " + "; ".join(changed[:8])
                        + (f" (and {len(changed) - 8} more)" if len(changed) > 8 else ""))

    def errors(cells):
        return {(home, k): v for home, grid in cells.items() for k, (_, v) in grid.items() if isinstance(v, Error)}

    old = {(h, moved(k) if h == sheet else k) for h, k in errors(before["cells"])}
    problems += [f"error that was not there before: {h}!{_address(k)} = {v}"
                 for (h, k), v in errors(after["cells"]).items() if (h, k) not in old]

    def shown(text):
        found = re.match(r"(.+)!([A-Z]+\d+)( = .*)$", text)
        if not found or found.group(1) != sheet:
            return text
        return f"{sheet}!{move_address(found.group(2), by_row, last, inserted)}{found.group(3)}"

    was = {shown(e) for e in before.get("shown", [])}
    problems += [f"not there before: {e}" for e in after.get("shown", []) if e not in was]

    for what in ("names", "series", "tables"):
        for key, value in expected[what].items():
            if not _same(after[what].get(key, "gone"), value):
                problems.append(f"{what[:-1] if what != 'series' else what} {key} should be {value}, is "
                                f"{after[what].get(key, 'gone')}")
    for home, area in expected["print"].items():
        got = after["print"].get(home, "")
        if not got or not all(_covers(got.split(","), a) for a in area.split(",")):
            problems.append(f"print area of {home} should cover {area}, is {got or 'gone'}")

    then = {f"{h}!{_address(k)}": v for h, grid in after["cells"].items() for k, (_, v) in grid.items()}
    for ident, how, formula, new, value in planned["done"]:
        label = {"safe": "extended", "extend": "extended (chosen)", "keep": "kept (chosen)", "set": "set (chosen)"}[how]
        result = ""
        if value is not None and "!" in ident:
            result = f": {_value(value)} -> {_value(then.get(now_at(ident), ''))}"
        lines.append(f"{label} {ident} {formula}" + (f" => {new}" if new != formula else "") + result)
    for key, value in planned["tables"].items():
        if value != before["tables"][key]:
            lines.append(f"tables {key}: {before['tables'][key]} -> {value}")
    warning = list(planned["warnings"])
    if skipped:
        warning.append(f"{skipped} cells change by themselves (NOW, TODAY, RAND) and their values were not compared")
    lines.append(f"checked: values of {sum(len(c) for c in before['cells'].values()) - skipped} cells, "
                 f"{len(expected['formulas'])} formulas")
    if len(lines) > 30:
        lines = lines[:28] + [f"... {len(lines) - 29} more changes not listed", lines[-1]]
    return warning + lines, problems
