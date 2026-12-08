# The CPython stdlib test suite on OpenServer 5.0.7

What CPython's own `test` package reports for this build, and what each group
of failures is. The short version: 424 test modules run, 324 pass, and every
failure traced so far is a platform limit already documented in `README.md`
rather than a fault in the port.

This is the diagnostic record, not the acceptance test. For that, see the
four scripts `t-threads.py`, `t-ssl.py`, `t-310.py` and `t-modules.py`, which
all pass with no failures on the ESXi build server and on VM 101.

## How to run it

```sh
cd /u1/py310v
PYTHONUTF8=1 ./py_install/bin/python3 -m test -j1 --timeout=180 \
    < /dev/null > testsuite.log 2>&1
```

Three parts of that are not optional.

- **`-j1`.** Without any `-j`, regrtest runs every test in the one process
  and enforces `--timeout` with `faulthandler.dump_traceback_later`, which
  needs a watchdog thread. Under FSU pthreads a watchdog behind a test that
  is blocked in the kernel never gets scheduled, so the timeout does not
  fire and the whole run stops on the first test that hangs. With `-j1` the
  parent process enforces the timeout by killing the child, which works.
- **`< /dev/null`.** `test_builtin` tests `input()` and otherwise blocks on
  a terminal that nothing is going to type into.
- **`PYTHONUTF8=1`.** regrtest deliberately puts a non-ASCII character in
  the name of its temporary working directory, to exercise non-ASCII paths.
  The filesystem encoding here is utf-8 but `sys.argv` is decoded with the C
  locale, so that directory name does not survive being handed to a child
  interpreter. UTF-8 mode makes both sides agree, and clears eight tests.

A full run takes a little over an hour on the ESXi build server. Expect a
`FAILURE` verdict; the figures below are the reference, not a target.

## Results

| | shipped build | earlier build |
|---|---|---|
| tests OK | **324** | 315 |
| tests failed | **62** | 71 |
| tests skipped | 36 | 36 |
| ran no tests | 2 | 2 |
| duration | 1 h 04 | 1 h 07 |

The second column is the same source built before the `SIZE_MAX` correction
and run without `PYTHONUTF8=1`. Nine tests moved from failing to passing
between the two and nothing regressed: `test_pickle` on the `SIZE_MAX` fix,
and `test_codecs`, `test_distutils`, `test_fstring`, `test_pdb`,
`test_pydoc`, `test_sqlite`, `test_traceback` and `test_warnings` on UTF-8
mode.

## What the failures are

Where a test's log entry says only "multiple errors occurred; run in verbose
mode for details", the cause is recorded below as not diagnosed rather than
guessed at. That is 25 of the 62.

### Killed by the timeout, waiting on a thread: 17

These never reach an assertion. The traceback left behind sits in
`ssl.do_handshake`, `socket.accept`, `socket.readinto`,
`selectors.select`, `subprocess._communicate`, `os.waitpid` or
`random.getrandbits`, and the shape is always the same: the test starts a
server or helper thread, then blocks the main thread waiting on it.

```
test_builtin   test_httplib   test_imaplib   test_io
test_logging   test_nntplib   test_os        test_poplib
test_random    test_signal    test_socket    test_ssl
test_wsgiref   test_xmlrpc
```

plus `test_asyncio`, `test_syslog` and `test_wait3`, which are killed at the
4 min 30 s worker timeout rather than the 3 min one.

This is FSU pthreads' deferred I/O wakeup, documented in
`fsu-pthreads-probe/README.md`: a thread's I/O completion is noticed only
once the runnable threads stop, so two threads each waiting on the other
make no progress. It is the single largest cause here, it accounts for a
quarter of the failures, and it is a property of the threads library rather
than of this port. The same code works when the other side is a separate
process, which is why the `ssl` and `urllib` checks in `t-ssl.py` pass
against a real server on the internet, and why `pip` works.

### Facilities this platform has not got

| Tests | Cause |
|---|---|
| `test_asyncore`, `test_smtpd`, `test_smtplib` | `socket.AF_INET6`. OpenServer 5.0.7 has no IPv6, so the module is built without it and all three raise `AttributeError` at import. |
| `test_select` | `select.poll`, deliberately not built because SCO's `poll()` dirties `errno` on a plain timeout. See `README.md`. |
| `test_importlib` | its one failure is `test_multiprocessing_pool_circular_import`, and `multiprocessing.Pool` does not work here. See the multiprocessing table in `README.md`. |
| `test_uuid` | `uuid4()` returns 1 distinct value where the test wants 1000, because `os.urandom` falls back to time and pid on a box with no entropy device. Stated in `README.md`. |

### Non-ASCII paths, in the six places UTF-8 mode cannot reach: 6

`test_cmd_line`, `test_gc`, `test_import`, `test_shutil`, `test_trace` and
`test_zipfile` still fail on a path inside regrtest's non-ASCII temporary
directory. Each of them hands that path to a child interpreter, and
`test.support.script_helper` starts those children in **isolated mode**,
which ignores every `PYTHON*` variable, so `PYTHONUTF8` does not reach them.
Measured directly:

```
$ PYTHONUTF8=1 python3    -c 'import sys; print(sys.flags.utf8_mode)'   ->  1
$ PYTHONUTF8=1 python3 -I -c 'import sys; print(sys.flags.utf8_mode)'   ->  0
$ PYTHONUTF8=1 python3 -E -c 'import sys; print(sys.flags.utf8_mode)'   ->  0
```

Nothing is wrong with the interpreter in these six. The underlying platform
fact is the one in `README.md` under "Text encoding", and the practical rule
there is the same: pass `PYTHONUTF8=1`, and do not expect it to survive `-I`
or `-E`.

### Single assertions with a libc cause, each read individually

| Test | What |
|---|---|
| `test_strftime` | `time.strftime("%y", t)` for a year before 1900 gives `-01` where C requires `99`. One assertion; every other format in that test passes. This is libc's `strftime`, which `build.sh` deliberately selects over the broken `wcsftime`. |
| `test_struct` | `struct.pack(">f", 1e300)` does not raise `OverflowError`. The conversion saturates to infinity in libc instead of reporting a range error. |
| `test_mmap` | `mmap.mmap(fd, size, prot=...)` on a file the test has just written fails with `Errno 26`, text file busy. |
| `test_fcntl` | a `lockf` that should block reports `EACCES` (`Errno 13`), which POSIX permits for `F_SETLK` as an alternative to `EAGAIN`, but CPython's test catches only `BlockingIOError`. Of a piece with `EWOULDBLOCK` not being `EAGAIN` here. |
| `test_resource` | killed by `SIGXFSZ` (signal 31) where it expects to catch exceeding the file size limit as an error. |
| `test_readline` | a non-ASCII line does not come back from the readline buffer as written. |
| `test_source_encoding` | the `Non-UTF-8 code starting with ...` diagnostic does not appear in a child's stderr. |

### Not diagnosed

Worth knowing about, and not chased:

- **`test_email` takes `SIGSEGV`** in `test_long_lines`, inside
  `unittest/util.py` while building the failure message for an assertion
  that has already failed. The assertion itself is about header line
  folding. This is the one failure in the suite that looks as though it
  could be a real interpreter fault rather than a platform limit, and it has
  not been reduced to a test case.
- **`test_threading` leaves a `core` file behind**, so one of the
  subprocesses it starts dumps core. Its own two failures report no detail.
- **`test__xxsubinterpreters`** fails on `int('%Ld')`, a C format string
  reaching Python as text. `_xxsubinterpreters` is a private 3.10 module
  with no public API.
- The following report only "multiple errors occurred; run in verbose mode
  for details", between one and sixteen assertions each. Anyone who needs
  one of them should run it on its own with `-v`.

```
test_base64     test_cmd_line_script   test_concurrent_futures  test_datetime
test_faulthandler  test_fork1          test_ftplib              test_gzip
test_httpservers   test_interpreters   test_json                test_locale
test_math          test_pathlib        test_posix               test_regrtest
test_selectors     test_stat           test_statistics          test_tarfile
test_threading     test_time           test_trace               test_urllib2_localnet
```

`test_concurrent_futures` and `test_fork1` both also warn about dangling
threads at cleanup, which points back at the first section, and the network
ones are very likely more of the same.

## Skipped, and why that is right

36 modules skip, which is the expected number on this platform rather than a
gap. `test_ctypes`, `test_curses`, `test_tcl`, `test_tix`, `test_tk`, the
`test_ttk` pair, `test_idle`, `test_turtle`, `test_ossaudiodev` and
`test_msilib` need extension modules that are not built. `test_devpoll`,
`test_epoll`, `test_kqueue` and `test_poll` need pollers this kernel has not
got. The four `test_multiprocessing_*` modules skip with CPython's own
message, "This platform lacks a functioning sem_open implementation". Five
are Windows only (`test_msilib`, `test_startfile`, `test_winconsoleio`,
`test_winreg`, `test_winsound`) and four are CPython's own build tooling
(`test_asdl_parser`, `test_check_c_globals`, `test_clinic`, `test_gdb`). The
network ones (`test_urllibnet`, `test_urllib2net`, `test_smtpnet`,
`test_xmlrpc_net`, `test_socketserver`) and `test_zipfile64` need resources
that are off by default on any platform. That leaves three that are specific
to this box: `test_ioctl` cannot open `/dev/tty` over ssh, `test_spwd` needs
the `spwd` module, which does not build because SCO's `struct spwd` has none
of `sp_warn`, `sp_inact`, `sp_expire` or `sp_flag`, and `test_wait4` needs
`os.wait4`, which configure does not find in this libc although `wait3` is
there.

`test_largefile` and `test_subprocess` report "ran no tests", meaning every
case inside them skipped individually rather than the module being skipped
as a whole. For `test_largefile` that is the `largefile` resource, which is
off by default everywhere. Why `test_subprocess` empties itself here has not
been chased; `subprocess` itself works, and both `t-310.py` and the `pip`
runs use it.

## Where the logs are

| | |
|---|---|
| shipped build | `sco:/u1/py310v/testsuite2.log` |
| earlier build, no UTF-8 mode | `sco:/u1/py310v/testsuite.log` |

8 Dec 2026.
