"""Do the language features added between 3.7 and 3.10 work on OpenServer?

Run it with the interpreter under test:
    py_install/bin/python3 -u t-310.py
"""
import sys
import time
import datetime
import sqlite3
import lzma
import decimal
import zoneinfo
import dataclasses
import asyncio
import concurrent.futures
import pickle
import functools
import graphlib
import importlib.metadata

print(sys.version.replace("\n", " "))
fails = []


def check(what, ok):
    print("  %-46s %s" % (what, "ok" if ok else "FAIL"))
    if not ok:
        fails.append(what)


# --- 3.8 ---------------------------------------------------------------
n = [1, 2, 3, 4, 5]
check("3.8 walrus operator", (total := sum(n)) == 15 and total == 15)


def posonly(a, b, /, c):
    return a + b + c


check("3.8 positional-only parameters", posonly(1, 2, c=3) == 6)
check("3.8 f-string = specifier", f"{total=}" == "total=15")
check("3.8 pickle protocol 5", pickle.loads(pickle.dumps(n, protocol=5)) == n)
check("3.8 functools.cached_property", hasattr(functools, "cached_property"))
check("3.8 importlib.metadata", importlib.metadata.version("pip") != "")

# --- 3.9 ---------------------------------------------------------------
check("3.9 dict union operator", ({"a": 1} | {"b": 2}) == {"a": 1, "b": 2})
check("3.9 str.removeprefix", "scoexpert".removeprefix("sco") == "expert")
check("3.9 builtin generics in annotations",
      eval("list[int]") is not None)
check("3.9 graphlib.TopologicalSorter",
      list(graphlib.TopologicalSorter({"b": {"a"}}).static_order()) ==
      ["a", "b"])
# OpenServer ships no IANA time zone database, so zoneinfo has nothing to
# read until "pip install tzdata" supplies one.  The module itself is fine.
zones = zoneinfo.available_timezones()
if not zones:
    print("  %-46s %s" % ("3.9 zoneinfo has a tz database", "none present"))
    print("    install one with: pip install tzdata")
else:
    tz = zoneinfo.ZoneInfo("Europe/London")
    summer = datetime.datetime(2026, 7, 1, 12, tzinfo=tz)
    winter = datetime.datetime(2026, 12, 1, 12, tzinfo=tz)
    check("3.9 zoneinfo knows %d zones" % len(zones), True)
    check("3.9 zoneinfo applies summer time",
          summer.tzname() == "BST" and
          summer.utcoffset() == datetime.timedelta(hours=1))
    check("3.9 zoneinfo applies winter time",
          winter.tzname() == "GMT" and
          winter.utcoffset() == datetime.timedelta(0))

# --- 3.10 --------------------------------------------------------------
def classify(value):
    match value:
        case 0:
            return "zero"
        case [x, y]:
            return "pair %d %d" % (x, y)
        case {"kind": k}:
            return "mapping " + k
        case str() as s if s.startswith("sco"):
            return "sco string"
        case _:
            return "other"


check("3.10 match on a literal", classify(0) == "zero")
check("3.10 match on a sequence pattern", classify([4, 7]) == "pair 4 7")
check("3.10 match on a mapping pattern",
      classify({"kind": "disk"}) == "mapping disk")
check("3.10 match with a class pattern and guard",
      classify("scosysv") == "sco string")
check("3.10 match fallthrough", classify(3.5) == "other")

check("3.10 X | Y union type", eval("int | None") is not None)


@dataclasses.dataclass(slots=True)
class Host:
    name: str
    cpus: int = 1


h = Host("scosysv", 2)
check("3.10 dataclass slots=True", h.name == "scosysv" and h.cpus == 2)
try:
    list(zip([1, 2], [1], strict=True))
    check("3.10 zip(strict=True) rejects ragged input", False)
except ValueError:
    check("3.10 zip(strict=True) rejects ragged input", True)

with (open("/etc/hosts") as f1, open("/etc/hosts") as f2):
    check("3.10 parenthesized context managers",
          f1.read(1) == f2.read(1))

# --- extension modules that are easy to get wrong ----------------------
db = sqlite3.connect(":memory:")
db.execute("create table t(a int, b text)")
db.execute("insert into t values (1, 'one')")
check("sqlite3 round trips a row",
      db.execute("select b from t where a=1").fetchone() == ("one",))
print("    sqlite3 library version: %s" % sqlite3.sqlite_version)
check("lzma round trips", lzma.decompress(lzma.compress(b"x" * 500)) ==
      b"x" * 500)
check("decimal is the C _decimal",
      decimal.__name__ == "decimal" and
      hasattr(decimal, "HAVE_THREADS"))
check("decimal arithmetic is exact",
      str(decimal.Decimal("0.1") + decimal.Decimal("0.2")) == "0.3")

# --- strftime, which configure gets wrong on this platform -------------
# OpenServer has wcsftime(), so configure defines HAVE_WCSFTIME and
# time_strftime() uses it.  SCO's wcsftime returns 0 for almost every real
# format, and CPython turns that into an empty string with no error.
# build.sh undefines HAVE_WCSFTIME; these checks fail if it did not.
tm = time.struct_time((2026, 7, 1, 12, 30, 45, 2, 182, 0))
check("time.strftime('%Y')", time.strftime("%Y", tm) == "2026")
check("time.strftime('%Y-%m-%d')",
      time.strftime("%Y-%m-%d", tm) == "2026-07-01")
check("time.strftime('%H:%M:%S')",
      time.strftime("%H:%M:%S", tm) == "12:30:45")
check("time.strftime('%%')", time.strftime("%%", tm) == "%")
check("datetime.strftime with several directives",
      datetime.datetime(2026, 7, 1, 12, 30).strftime("%d/%m/%Y %H:%M") ==
      "01/07/2026 12:30")
check("date.strftime", datetime.date(2026, 12, 8).strftime("%Y-%m-%d") ==
      "2026-12-08")
check("strptime round trips through strftime",
      datetime.datetime.strptime("2026-07-01 12:30",
                                 "%Y-%m-%d %H:%M").strftime("%Y-%m-%d %H:%M")
      == "2026-07-01 12:30")

# --- asyncio, which needs the selector to work -------------------------
async def amain():
    await asyncio.sleep(0.05)
    return "awake"


try:
    check("asyncio.run returns", asyncio.run(amain()) == "awake")
except Exception as exc:
    check("asyncio.run returns", False)
    print("    %s: %s" % (type(exc).__name__, exc))

try:
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        got = sorted(ex.map(lambda i: i * i, range(6)))
    check("ThreadPoolExecutor maps over a range",
          got == [0, 1, 4, 9, 16, 25])
except Exception as exc:
    check("ThreadPoolExecutor maps over a range", False)
    print("    %s: %s" % (type(exc).__name__, exc))

print("FAILURES: %d" % len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
