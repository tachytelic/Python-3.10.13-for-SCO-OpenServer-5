# Python 3.10.13 for SCO OpenServer 5

Python 3.10.13, built natively for OpenServer 5.0.7, with working threads
and TLS 1.3.

```
$ /usr/local/python-3.10.13/bin/python3
Python 3.10.13 (main, Dec  7 2026, 20:37:28) [GCC 3.4.6] on sco_sv3
Type "help", "copyright", "credits" or "license" for more information.
>>> import ssl, threading
>>> ssl.OPENSSL_VERSION
'OpenSSL 3.5.0 8 Apr 2025'
>>> match divmod(7, 2):
...     case (q, 1):
...         print("odd, quotient", q)
...
odd, quotient 3
```

The operating system is from 2005 and is SVR3 derived. It has no
`/dev/urandom`, no POSIX threads in libc, no `setenv`, no IANA time zone
database, and its newest usable compiler is GCC 3.4.6. What it now has is a
2023 Python with `match`, `asyncio`, real preemptive threads, and a TLS 1.3
stack that verifies certificates.

## Why 3.10 is the last one

**CPython 3.11 puts `-std=c11` into `CFLAGS_NODIST` unconditionally for
GCC**, at `configure.ac:2206`. GCC 3.4.6 predates C11 by seven years and has
no such option, and GCC 4.2.4 is the newest GCC that supports this target at
all, so 3.11 and later have no native route onto this platform. 3.8, 3.9 and
3.10 are all still C99. Checked against the real `configure.ac` of 3.8.18,
3.9.18, 3.10.13, 3.11.8 and 3.12.2.

So this is the ceiling until someone cross-compiles CPython, which is a
different and much larger problem.

## What works

- **Threads.** `threading`, `queue`, `concurrent.futures`, and a running
  `asyncio` event loop, against [FSU pthreads
  3.14](https://github.com/tachytelic/FSU-Pthreads-3.14-for-SCO-OpenServer-5)
  linked statically. A CPU-bound thread is preempted; a thread blocked on a
  socket does not stop the others. One rule applies to threaded socket code
  and is set out below.
- **TLS 1.3, with certificate verification.** Against OpenSSL 3.5.0 built
  with threads. A handshake with `www.python.org` negotiates TLS 1.3 and
  `TLS_AES_128_GCM_SHA256`, 145 CA certificates load from the compiled-in
  bundle, and a deliberately mismatched hostname is refused.
- **pip, over HTTPS, from PyPI.** `pip 23.0.1` is bundled and installs
  packages from the real index. Measured on a clean guest: 20 of 20
  `pip --version` runs and 5 of 5 install-import-uninstall cycles.
- **217 of 230 standard library modules import.** Of the 13 that do not,
  five are Windows only. `t-modules.py` in this repository is what counts
  them, from `sys.stdlib_module_names`.
- **The 3.8, 3.9 and 3.10 language.** The `match` statement with literal,
  sequence, mapping and class patterns and guards; the walrus operator;
  positional-only parameters; `X | Y` union types; `dict` union; parenthesized
  context managers; `zip(strict=True)`; `dataclass(slots=True)`.
- **`sqlite3`** against SQLite 3.39.4, **`_decimal`**, **`_lzma`**,
  **`zoneinfo`** (see below), **`hashlib`** with SHA-3.

## What is not included

| Module | Why |
|---|---|
| `_ctypes`, `ctypes` | No libffi for this platform. Porting libffi means writing its i386 SysV closure assembly against SCO's assembler. |
| `_posixshmem` | No `shm_open`, so no `multiprocessing.shared_memory`. |
| `_uuid` | No libuuid. `uuid` itself imports and works. |
| `spwd` | SCO's `struct spwd` has none of `sp_warn`, `sp_inact`, `sp_expire`, `sp_flag`. |
| `_tkinter`, `turtle` | No Tk. |
| `ossaudiodev` | No OSS audio device. |
| `msilib`, `msvcrt`, `nt`, `winreg`, `winsound` | Windows only. |

### multiprocessing, in detail

`multiprocessing` is partly usable, which is better than it was in 3.7.

| | |
|---|---|
| `Process` | **works.** A child forks, runs and exits 0. |
| `Pipe` | **works**, including sending objects to a `Process`. |
| `Queue`, `SimpleQueue`, `Pool`, `Lock`, `Event` | `ImportError: This platform lacks a functioning sem_open implementation`. CPython's own check; there is no `sem_open` here. |
| `Value`, `Array` | need `_ctypes`, which is not built. |
| `Manager` | fails. Its server calls `setsockopt(SOL_SOCKET, SO_REUSEADDR)` on an `AF_UNIX` socket, and OpenServer answers `EOPNOTSUPP`, errno 99. |
| `cpu_count()` | `NotImplementedError`, and `os.cpu_count()` is `None`. OpenServer has neither `_SC_NPROCESSORS_ONLN` nor `_SC_NPROCESSORS_CONF`, even on an SMP kernel where `uname -X` reports `NumCPU = 2`. |

So `Process` plus `Pipe` is a working pattern. Anything that needs a shared
semaphore is not. For most work `threading` and
`concurrent.futures.ThreadPoolExecutor` are the better answer here anyway,
and both work.

## Install

The tarball is relocatable and needs nothing else installed. FSU pthreads is
linked statically, and so is OpenSSL.

```bash
cd /usr/local
/usr/local/bin/curl -LO https://github.com/tachytelic/Python-3.10.13-for-SCO-OpenServer-5/releases/download/v1.0.0/python-3.10.13-sco.tar.gz
gtar xzf python-3.10.13-sco.tar.gz
mv py_install python-3.10.13
/usr/local/python-3.10.13/bin/python3 -V
```

Spell out `/usr/local/bin/curl`. A bare `curl` on a stock box is
OpenServer's own 7.15.x against OpenSSL 0.9.7g, which cannot verify a
current GitHub certificate and exits 60.

While this repository is private that release URL does not resolve for an
anonymous client. Build from source with `build.sh`, or copy the tarball
across by hand, until it is published.

Nothing is placed on the default `PATH`, and no stock tool is displaced. Add
it yourself if you want it:

```bash
PATH=/usr/local/python-3.10.13/bin:$PATH
export PATH
```

### HTTPS needs a CA bundle

OpenSSL's compiled-in default CA file here is `/usr/local/ssl/cert.pem`, and
that is where `ssl.create_default_context()` looks. If
[curl-sco](https://github.com/tachytelic/curl-7.88.1-for-SCO-OpenServer-5)
is installed, Mozilla's bundle is already at `/usr/local/etc/ssl/cert.pem`,
so link it:

```bash
mkdir -p /usr/local/ssl/certs
ln -s /usr/local/etc/ssl/cert.pem /usr/local/ssl/cert.pem
```

Without it, verification fails and `ssl` reports
`unable to get local issuer certificate`. `SSL_CERT_FILE` overrides it per
invocation.

### Time zones need tzdata

OpenServer ships no IANA time zone database, so `zoneinfo.available_timezones()`
is empty on a stock box and `ZoneInfo("Europe/London")` raises
`ZoneInfoNotFoundError`. The module itself is fine. One pip install fixes it:

```bash
/usr/local/python-3.10.13/bin/python3 -m pip install tzdata
```

After that 598 zones resolve, and summer and winter offsets are applied
correctly. `time.localtime` and `datetime.now()` use the system `TZ` and
have never needed this.

### Text encoding

The box has no UTF-8 locale, and SCO's locale data carries no `CODESET` at
all, so `locale.nl_langinfo(locale.CODESET)` would return an empty string.
The patch makes it return `ascii` instead, which is what the platform
actually is.

The interpreter itself is unaffected: 3.10 falls back to UTF-8 when it
cannot read a locale encoding, so `sys.stdout.encoding`,
`sys.stdin.encoding` and `sys.getfilesystemencoding()` are all `utf-8` and
printing non-ASCII works. Whether it looks right depends on the terminal,
not on Python.

## The one rule for threaded code

**A socket used from a thread needs a timeout set.**

```python
# Right
s = socket.create_connection((host, port), timeout=30)
# or
s = socket.socket(); s.settimeout(30); s.connect((host, port))

# Wrong: this stops every thread in the process until it returns
s = socket.socket(); s.connect((host, port))
```

FSU pthreads wraps `read`, `write` and `select` so that those block only the
calling thread. It does not wrap `connect`, so a blocking `connect` takes
the whole process into the kernel and no thread runs until the kernel comes
back. With a timeout set, CPython reaches the same connect through
`select`, which is wrapped.

Two further limits of the threads library, neither of which CPython trips
over but both worth knowing:

- `pthread_rwlock_*` and `pthread_mutexattr_settype` do not exist.
- I/O wakeups are deferred until the runnable threads stop, so a CPU-bound
  thread delays its siblings' I/O.

See the [FSU pthreads
repository](https://github.com/tachytelic/FSU-Pthreads-3.14-for-SCO-OpenServer-5)
for the full set.

## Quick test

Three scripts in this repository check the three things most likely to be
wrong. Each prints a line per check and exits non-zero on any failure.

```bash
P=/usr/local/python-3.10.13/bin/python3
$P -u t-threads.py     # threads, locks, queues, blocking I/O
$P -u t-ssl.py          # hashlib, a real handshake, certificate checking
$P -u t-310.py          # 3.8 to 3.10 language features, sqlite3, strftime
$P t-modules.py         # which stdlib modules import
```

`t-ssl.py` needs the box to be able to reach `www.python.org` over HTTPS.

Expected: `FAILURES: 0` from all three, with `t-310.py` reporting
`3.9 zoneinfo has a tz database  none present` until `tzdata` is installed.

## Building from source

### Requirements

| What | Where | Why |
|---|---|---|
| **GCC 3.4.6** | `/usr/local/bin/gcc-3.4.6` | The stock 2.95.3 is C89 only. `build.sh` refuses it. |
| **FSU pthreads 3.14** | `/usr/local/fsu-pthreads-3.14` | A hard prerequisite, not an option. Python 3.7 removed `--without-threads` and OpenServer's libc exports no `pthread_*`. |
| **OpenSSL 3.x with threads** | `/usr/local/openssl-3.5.0-threads` | For `ssl` and `_hashlib`. See below. |
| Perl 5.10+ | `/usr/local/perl-5.38.2` | Only to configure OpenSSL. |
| XZ Utils | `/usr/local/xz-5.8.3` | For `lzma`. |
| SQLite | `/usr/local/{include,lib}` | For `sqlite3`. |
| bash | any | `configure` under SCO's Bourne shell works but is about twenty times slower. |

Only the first two are mandatory. Each of the rest adds a module, and
`build.sh` says which it is skipping and why.

### Building OpenSSL with threads

Python 3.10 requires OpenSSL 1.1.1 or later, so the 1.0.2q that the Python
3.7 port uses is too old.
[openssl-sco](https://github.com/tachytelic/OpenSSL-3.5.0-for-SCO-OpenServer-5)
installs 3.5.0 at `/usr/local/openssl-3.5.0`, but configures it `no-threads`,
and `_ssl.c` refuses to compile unless `OPENSSL_THREADS` is defined. So a
second copy is needed, in its own prefix:

```bash
cd /u1
mkdir ssl-threads && cd ssl-threads
# copy openssl-threads/ from this repository here, then
/bin/sh ./build.sh
```

It installs to `/usr/local/openssl-3.5.0-threads` and touches nothing that
is already there.

Three things about that build are worth knowing.

- **OpenSSL 3.x genuinely uses the threads library.** 1.0.2 asks the
  application to supply locking callbacks, so `threads` costs it nothing.
  3.x calls `pthread_*` itself.
- **It does not need `pthread_rwlock_*`,** which FSU has not got. OpenSSL
  guards its rwlock path with
  `#if defined(PTHREAD_RWLOCK_INITIALIZER) && !defined(_KLT_MODEL_)`, and
  FSU's `<pthread.h>` defines no `PTHREAD_RWLOCK_INITIALIZER`, so the mutex
  path is taken.
- **`--openssldir=/usr/local/ssl` must not change.** It is what makes the
  compiled-in default CA file `/usr/local/ssl/cert.pem`, which is where
  Python looks. Only `install_sw` is run, so nothing under
  `/usr/local/ssl` is written.

The `sco5-gcc` target leaves `thread_cflag` as `(unknown)`, and Configure
then refuses `threads` until a compiler option is supplied by hand. That is
what `-D_REENTRANT` is doing on its command line.

### Build

```bash
cd /u1
mkdir py310 && cd py310
# copy build.sh and patches/ here, then
/bin/sh ./build.sh
```

Build on `/u1`, not `/`. The result is `./py_install/`, which is what the
release tarball contains.

```bash
gtar czf python-3.10.13-sco.tar.gz py_install
```

### What the patch does

`patches/python-3.10.13-sco.patch`, six files. Five hunks are carried over
from the 3.7 port and two are new to 3.8 and later.

Carried over:

- `Include/longobject.h`: `pid_t` is a `short` here, so the `PyLong_FromPid`
  macro needs the narrower conversion.
- `Modules/_localemodule.c`: `nl_langinfo(CODESET)` returns an empty string,
  which CPython treats as a failure. Fall back to `ascii`.
- `Modules/socketmodule.c`: `INET_ADDRSTRLEN` is not defined.
- `Python/bootstrap_hash.c`, two sites: there is no `/dev/urandom` and no
  `getrandom`, so `pyurandom` falls back to time and pid. This is a weak
  seed and is fine for hash randomization, which is all it is used for
  here. Do not use `os.urandom` for keys on this platform; use the `ssl`
  module's OpenSSL, which is seeded from PRNGD.
- `Modules/_decimal/libmpdec/mpdecimal.h`: OpenServer's `<stdint.h>`
  defines `SIZE_MAX` as `INT32_MAX`, half its real value, which makes
  libmpdec reject the platform as having an impossible word size. This
  hunk is now redundant, because `build.sh` corrects `SIZE_MAX` for the
  whole build, and it is kept only so the patch still applies on its own.

New in this port, both in `Modules/posixmodule.c`:

- **`os.ttyname`.** CPython 3.8 moved it to `sysconf(_SC_TTY_NAME_MAX)`
  plus `ttyname_r`. OpenServer has no `_SC_TTY_NAME_MAX`, and simply
  defining it would have produced a function that compiles and is wrong:
  **SCO's `ttyname_r` is declared to return `char *`**, not the `int` POSIX
  specifies, so CPython's `if (ret != 0)` would read a pointer as a status
  and treat every success as a failure. The patch uses plain `ttyname()`,
  which is what CPython itself did through 3.7.
- **`setenv` and `unsetenv`.** OpenServer has `putenv` and neither of
  these, and CPython 3.9 and later call both unconditionally from
  `os.putenv` and `os.unsetenv`, with no configure test to switch off. The
  patch supplies both, `unsetenv` by compacting `environ` so the entry
  really goes away. Note that `putenv` here keeps the pointer it is given
  rather than copying, so each distinct assignment leaks a few bytes for the
  life of the process.

### What the build script does after configure

Six edits to `pyconfig.h` and the `Makefile`. None can be expressed as a
configure argument.

1. **Undefine `HAVE_KQUEUE`.** Something on the box provides a
   `<sys/event.h>`, but the kqueue API behind it is incomplete, and
   `selectmodule.c` will not compile with it defined.
2. **Undefine `HAVE_POLL`.** `poll()` cannot wait once FSU pthreads is
   initialised. CPython reaches for it in `socketmodule.c`'s
   `internal_select`, so every socket timeout, and in `selectors.py`, so
   asyncio, subprocess and socketserver. `select()` is correct and is what
   CPython falls back to.
3. **Undefine `HAVE_WCSFTIME`.** See below.
4. **Replace `-std=c99` with `-std=gnu99`.** Strict C99 hides POSIX
   declarations such as `struct sigaction` in SCO's headers.
5. **Correct `SIZE_MAX`.** SCO's `<stdint.h>` defines it as `INT32_MAX`,
   half the real maximum of a 32-bit `size_t`. Most of CPython's uses are
   overflow guards, where too small a value is only conservative, but
   `Modules/_pickle.c` uses `SIZE_MAX` as the wraparound sentinel of a
   `size_t` loop counter, so the loop never terminates at 0 and runs off the
   end of an array: `Unpickler(...).memo = {-1: None}` segfaults instead of
   raising `ValueError`. Corrected once in `pyconfig.h` rather than per
   module, with `UINT32_MAX` rather than `(size_t)-1` because several
   headers test `SIZE_MAX` inside `#if`, where a cast is not valid and would
   silently evaluate to -1.
6. **Declare the POSIX clocks, and set `THREAD_STACK_SIZE` to 1 MiB.** FSU
   supplies `clock_gettime` and `clock_getres`, but declares them in headers
   the interpreter's timing code does not include. FSU's default thread
   stack is 12,288 bytes, about twenty five frames of the evaluation loop:
   enough to start a thread and nothing like enough to run Python in one.
   Overrunning it corrupts the thread below rather than faulting, so the
   crash appears somewhere unrelated. `threading.stack_size()` is accepted
   and reads back on this platform but has no effect, so this has to be done
   at compile time.

And one environment variable, `unistd_defines_pthreads=no`. CPython's
configure has a latent bug here: when pthreads link with no special option
it takes the `ac_cv_pthread_is_default` branch, which sets
`posix_threads=yes` but never runs the test for `_POSIX_THREADS` in
`<unistd.h>`. The later `if test "$unistd_defines_pthreads" = "no"` then
compares an empty string, `_POSIX_THREADS` is never defined, and
`Include/pythread.h` stops the build with `#error "Require native threads"`.
OpenServer's `<unistd.h>` certainly does not define it, so the answer is
supplied to the question configure forgot to ask.

### The strftime trap

`configure` finds `wcsftime()` in OpenServer's libc and defines
`HAVE_WCSFTIME`, and `time_strftime()` then uses `wcsftime` in place of
`strftime`. **SCO's `wcsftime` returns 0 for almost every real format
string**, and CPython turns a 0 return into an empty string with no error.
The result is that `time.strftime` and `datetime.strftime` silently produce
nothing:

```
>>> time.strftime("%Y")             # fine
'2026'
>>> time.strftime("%Y-%m-%d")       # with HAVE_WCSFTIME
''
>>> time.strftime("%%")             # with HAVE_WCSFTIME
''
```

The same formats against the same `struct tm` are correct through libc's
`strftime`, measured in C over 22 formats and four `tm` variants, so this is
`wcsftime` alone and not the locale, the compiler or the time value.
CPython already undefines `HAVE_WCSFTIME` for Windows in
`Modules/timemodule.c` over a narrower `wcsftime` fault; this port does the
same for OpenServer, in `pyconfig.h`.

It is worth knowing about beyond this port. Any program that reaches for
`wcsftime` on OpenServer gets an empty string rather than an error, and
anything that assumes `strftime` is broken because `wcsftime` is will be
looking in the wrong place.

### Stdlib test suite

`python3 -m test` was run in full. The results, and what each failure is,
are in [TESTS.md](TESTS.md).

## Repository layout

```
build.sh                             runs on the SCO box, builds py_install/
patches/python-3.10.13-sco.patch     six files, applies clean to 3.10.13
openssl-threads/                     the OpenSSL 3.5.0 threads prerequisite
  build.sh
  sco-compat.h
  patches/openssl-3.5.0-sco.patch
t-threads.py                         threads, locks, queues, blocking I/O
t-ssl.py                             hashlib, handshake, certificate checks
t-310.py                             language features, sqlite3, strftime
t-modules.py                         which stdlib modules import
TESTS.md                             stdlib test suite results
STATUS.md                            build state and what is missing
prebuilt/                            the shipped tarball
```

## License

Python is distributed under the
[PSF License](https://docs.python.org/3.10/license.html). The prebuilt
binary is unmodified upstream Python 3.10.13 with the patches in this
repository applied.

The binary is statically linked against FSU Pthreads 3.14, which the Florida
State University distributes under the GNU Library General Public License
version 2. Its sources, and the patches needed to build it on OpenServer
5.0.7, are at
[FSU-Pthreads-3.14-for-SCO-OpenServer-5](https://github.com/tachytelic/FSU-Pthreads-3.14-for-SCO-OpenServer-5).

It is also statically linked against OpenSSL 3.5.0, which is distributed
under the Apache License 2.0.

The patches and build scripts here are released under the MIT license. See
[LICENSE](LICENSE).

## See also

- [Python 3.7.17 for SCO](https://github.com/tachytelic/Python-3.7.17-for-SCO-OpenServer-5)
  is the previous ceiling, and is still the one to use if you want a build
  that has been in service longer.
- [FSU pthreads 3.14 for OpenServer 5.0.7](https://github.com/tachytelic/FSU-Pthreads-3.14-for-SCO-OpenServer-5)
  gives this build its threads, and is where the threading limits are
  documented.
- [Python 3.6.15 for SCO](https://github.com/tachytelic/Python-3.6.15-for-SCO-OpenServer-5)
  is the most modern Python that needs no threads library on the box.
- [curl 7.88.1 for SCO](https://github.com/tachytelic/curl-7.88.1-for-SCO-OpenServer-5)
  provides the CA bundle this build wants for HTTPS.
- [More SCO OpenServer 5 binaries](https://scoexpert.com/guides/sco-openserver-5-binaries/)
  including bash, rsync, tar and xz, with notes on running these systems
  day to day.
