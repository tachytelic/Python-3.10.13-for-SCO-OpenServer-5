"""Which standard library modules import on this build?

Walks sys.stdlib_module_names.  Private names are skipped except for the
extension modules worth naming, since those are the ones a port either has
or has not got.  Six noisy or GUI-only names are skipped outright.

Run it with the interpreter under test:
    py_install/bin/python3 t-modules.py
"""
import sys
import warnings

warnings.simplefilter("ignore")

KEEP_PRIVATE = (
    "_thread", "_socket", "_ssl", "_hashlib", "_decimal", "_lzma",
    "_sqlite3", "_ctypes", "_curses", "_multiprocessing", "_posixshmem",
    "_tkinter", "_bz2", "_zoneinfo", "_uuid", "_crypt", "_dbm", "_gdbm",
    "_queue",
)
SKIP = ("antigravity", "this", "idlelib", "turtledemo", "tkinter", "lib2to3")

ok, bad = [], []
for name in sorted(sys.stdlib_module_names):
    if name.startswith("_") and name not in KEEP_PRIVATE:
        continue
    if name in SKIP:
        continue
    try:
        __import__(name)
        ok.append(name)
    except BaseException as exc:
        bad.append((name, type(exc).__name__, str(exc)[:60]))

print("tried:       %d" % (len(ok) + len(bad)))
print("imported OK: %d" % len(ok))
print("failed:      %d" % len(bad))
for name, kind, msg in bad:
    print("  %-18s %-20s %s" % (name, kind, msg))
sys.exit(0)
