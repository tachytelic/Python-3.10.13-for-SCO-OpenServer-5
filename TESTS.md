# CPython 3.10.13 stdlib test suite on OpenServer 5.0.7

**This run is still in progress.** The table below will be filled in when it
finishes. 8 Dec 2026.

## How it is run

On the ESXi build server, from the tree the shipped `build.sh` produced:

```bash
cd /u1/py310v
./py_install/bin/python3 -m test -j1 --timeout=180 < /dev/null
```

Two of those arguments matter on this platform.

- **`-j1`.** In its default single-process mode, regrtest enforces
  `--timeout` with `faulthandler.dump_traceback_later`, which needs a
  watchdog thread to be scheduled. Under FSU pthreads, I/O wakeups are
  deferred until the runnable threads stop, so a test that wedges in the
  main thread never lets the watchdog fire and the run stops dead.
  `-j1` puts each test in its own child process and has the parent enforce
  the timeout by killing it, which works.
- **`< /dev/null`.** `test_builtin` blocks on standard input otherwise.

Running it any other way is the first thing to check if a run appears to
stall at `test_builtin`.
