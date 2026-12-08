# Python 3.10.13 on SCO OpenServer 5.0.7

**State: built, tested and packaged, with threads and TLS 1.3.** 8 Dec 2026.

This retires the Python 3.7.17 ceiling set on 5 Dec 2026, and 3.10 is the
last one there can be natively.

## What is proven

Built natively on `sco` (the ESXi build server, OpenServer 5.0.7) with GCC
3.4.6, from the shipped `build.sh` run end to end in a clean `/u1/py310v`.

```
$ ./py_install/bin/python3 -V
Python 3.10.13
$ ./py_install/bin/python3 -c "import sys; print(sys.version, sys.platform)"
3.10.13 (main, Dec  7 2026, 20:37:28) [GCC 3.4.6] sco_sv3
```

| Check | Result |
|---|---|
| `t-threads.py`, 11 checks | all pass |
| `t-ssl.py`, 9 checks | all pass |
| `t-310.py`, 32 checks | all pass |
| stdlib modules importing | 217 of 230 |
| `ssl.OPENSSL_VERSION` | OpenSSL 3.5.0 8 Apr 2025 |
| handshake with www.python.org | TLS 1.3, `TLS_AES_128_GCM_SHA256` |
| CA certificates loaded | 145, from `/usr/local/ssl/cert.pem` |
| `pip install` from PyPI | works: 20/20 `pip --version` runs, 5/5 install cycles |
| CPython's own stdlib suite | 324 of 424 modules pass; see [TESTS.md](TESTS.md) |

Verified again on **VM 101** (`sco-prox`, the Proxmox test guest), which has
**no threads library installed** and a different OpenSSL, from the release
tarball: all three test scripts pass, 217 of 230 modules import, `pip
install tzdata` works over HTTPS, and `zoneinfo` then resolves 598 zones
with the right summer and winter offsets. `libgthreads.a` and OpenSSL are
both linked statically, so the tarball needs nothing installed.

| Artifact | |
|---|---|
| `prebuilt/python-3.10.13-sco.tar.gz` | 58,769,532 bytes |
| sha256 | `5d39b7572591362b27a482e3785923b33311ad92dddc533602b785553dc969c0` |
| release asset | downloaded back from `v1.0.0` and byte identical |

The install procedure in `README.md` was then followed verbatim on VM 101,
unpacking into `/usr/local/python-3.10.13`, and all three test scripts pass
from there with the interpreter reached through `PATH`.

See [TESTS.md](TESTS.md) for the stdlib test suite.

## Why 3.10 and not newer

**CPython 3.11 puts `-std=c11` into `CFLAGS_NODIST` unconditionally for
GCC**, at `configure.ac:2206`. GCC 3.4.6 predates C11 by seven years and has
no such option, and 4.2.4 is the newest GCC that supports this target at
all, so there is no native route past 3.10. 3.8, 3.9 and 3.10 are all still
C99. Checked against the real `configure.ac` of 3.8.18, 3.9.18, 3.10.13,
3.11.8 and 3.12.2.

## The OpenSSL prerequisite

`_ssl` and `_hashlib` need two things at once: OpenSSL 1.1.1 or later,
because 3.10 uses `SSL_OP_NO_TLSv1_3` and `SN_sha512_224`, and
`OPENSSL_THREADS` defined. Nothing installed satisfied both. The 1.0.2q at
`/usr/local/openssl-1.0.2q-threads` that the 3.7 port uses is too old, and
the 3.5.0 at `/usr/local/openssl-3.5.0` from `openssl-sco` is configured
`no-threads`.

`openssl-threads/build.sh` builds the same 3.5.0 release with threads into
`/usr/local/openssl-3.5.0-threads`, against FSU pthreads, and touches
nothing already installed. That is now done on `sco`, and the resulting
`libcrypto.a` is 7,098,512 bytes and `libssl.a` 1,477,444.

OpenSSL 3.x calls `pthread_*` itself rather than asking the application for
locking callbacks, so unlike 1.0.2 this is a real dependency on the threads
library. It does not reach for `pthread_rwlock_*`, which FSU has not got,
because its rwlock path is guarded by
`#if defined(PTHREAD_RWLOCK_INITIALIZER) && !defined(_KLT_MODEL_)` and FSU
defines no `PTHREAD_RWLOCK_INITIALIZER`.

## What is missing

| Module | Why | Fixable |
|---|---|---|
| `_ctypes` | No libffi for this platform. | Only by porting libffi, which means its i386 SysV closure assembly. |
| `_posixshmem` | No `shm_open`, so no `multiprocessing.shared_memory`. | No. |
| `_uuid` | No libuuid. `uuid` itself works. | Low value. |
| `spwd` | SCO's `struct spwd` has none of `sp_warn`, `sp_inact`, `sp_expire`, `sp_flag`. | Probably, with a shim. Low value. |
| `_tkinter`, `turtle`, `ossaudiodev` | No Tk, no OSS audio. | Not applicable. |
| `msilib`, `msvcrt`, `nt`, `winreg`, `winsound` | Windows only. | Not applicable. |

## multiprocessing

Partly usable, and better than 3.7, which is worth recording because the 3.7
port's README says `Process`, `Pool` and `Queue` all raise. On 3.10,
measured on VM 101:

- **`Process` and `Pipe` work.** A child forks, sends an object back over a
  pipe and exits 0.
- `Queue`, `SimpleQueue`, `Pool`, `Lock` and `Event` raise
  `ImportError: This platform lacks a functioning sem_open implementation`,
  which is CPython's own check.
- `Value` and `Array` need `_ctypes`.
- `Manager` fails because its server calls
  `setsockopt(SOL_SOCKET, SO_REUSEADDR)` on an `AF_UNIX` socket and
  OpenServer answers `EOPNOTSUPP`, errno 99.
- `cpu_count()` raises and `os.cpu_count()` is `None`: OpenServer has
  neither `_SC_NPROCESSORS_ONLN` nor `_SC_NPROCESSORS_CONF`, even on an SMP
  kernel where `uname -X` reports `NumCPU = 2`.

## The patch

`patches/python-3.10.13-sco.patch`, six files, verified to apply cleanly to
a pristine 3.10.13 tree. Five hunks are ports of the 3.7 patch and two are
new to 3.8 and later.

Carried over from 3.7: the `pid_t` is a `short` fix in `longobject.h`; the
empty `nl_langinfo(CODESET)` fallback in `_localemodule.c`;
`INET_ADDRSTRLEN` in `socketmodule.c`; the weak time and pid fallback for
the absent `/dev/urandom` in `bootstrap_hash.c`, two sites; and the
`SIZE_MAX` correction in libmpdec, since OpenServer's `<stdint.h>` defines
`SIZE_MAX` as `INT32_MAX`.

**New, and both in `Modules/posixmodule.c`.**

- **`os.ttyname`.** CPython 3.8 moved it to `sysconf(_SC_TTY_NAME_MAX)` plus
  `ttyname_r`. OpenServer has no `_SC_TTY_NAME_MAX` at all, and the trap is
  that simply defining it would have produced a function that compiles and
  is wrong: **SCO's `ttyname_r` is declared to return `char *`**, not the
  `int` POSIX specifies, so CPython's `if (ret != 0)` would read a pointer
  as a status and treat every success as a failure. The patch uses plain
  `ttyname()`, which is what CPython itself did through 3.7.
- **`setenv` and `unsetenv`.** OpenServer has `putenv` and neither of these,
  and CPython 3.9 and later call both unconditionally from `os.putenv` and
  `os.unsetenv`, with no configure test and no `HAVE_SETENV` guard to switch
  on. The patch supplies both, `unsetenv` by compacting `environ` so the
  entry really goes away. Note that `putenv` here keeps the pointer it is
  given rather than copying, so each distinct assignment leaks a few bytes
  for the life of the process.

## The configure recipe

The whole 3.7 recipe transferred unchanged and is worth not re-deriving:
`unistd_defines_pthreads=no`, `THREAD_STACK_SIZE` at 1 MiB, `HAVE_POLL`
undefined, `HAVE_KQUEUE` undefined, `-std=gnu99` rather than `-std=c99`,
`--without-pymalloc` and `--without-c-locale-coercion`.

**One addition, and it affects the 3.7 and 3.6 ports too.** `configure`
finds `wcsftime()` in OpenServer's libc and defines `HAVE_WCSFTIME`, after
which `time_strftime()` calls `wcsftime` instead of `strftime`. SCO's
`wcsftime` returns 0 for almost every real format string, and CPython turns
a 0 return into an empty string with no error, so `time.strftime` and
`datetime.strftime` silently produce nothing: `"%Y"` gives `"2026"` but
`"%Y-%m-%d"`, `"%H:%M"` and even `"%%"` all give `""`. libc's `strftime` is
correct for the same formats against the same `struct tm`, measured in C
over 22 formats and four `tm` variants. `build.sh` undefines
`HAVE_WCSFTIME`, which is what CPython itself does for Windows in
`Modules/timemodule.c` over a narrower `wcsftime` fault.

**`/u1/py37-verify/Python-3.7.17/pyconfig.h` has `#define HAVE_WCSFTIME 1`,
so the published 3.7.17 port has this defect.** The same will be true of the
3.6 and 3.4 ports. Fixing them is a one-line `build.sh` change plus a
rebuild and a new release asset.

**A second addition: `SIZE_MAX` is corrected for the whole build.** SCO's
`<stdint.h>` defines `SIZE_MAX` as `INT32_MAX`, half the real maximum of a
32-bit `size_t`. The 3.7 patch corrected it inside libmpdec only, because
that is where it was first noticed, and most of CPython's other uses are
overflow guards where too small a value is merely conservative.
`Modules/_pickle.c` is not one of them: it uses `SIZE_MAX` as the
wraparound sentinel of a `size_t` loop counter,

    for (size_t i = new_memo_size - 1; i != SIZE_MAX; i--)

which with the wrong value never terminates at 0 and runs off the start of
the array, so `pickle.Unpickler(f).memo = {-1: None}` segfaults where it
should raise `ValueError`. `build.sh` now appends the correction to
`pyconfig.h`, which every translation unit sees, rather than patching each
module that trips over it. `UINT32_MAX` is used rather than `(size_t)-1`
because several headers test `SIZE_MAX` inside `#if`, where a cast is not
valid and would silently evaluate to -1: `Modules/_lzmamodule.c` has
`#if OUTPUT_BUFFER_MAX_BLOCK_SIZE > SIZE_MAX` with an `#error` behind it.
The libmpdec hunk stays in the patch and is now a no-op, since its own
`SIZE_MAX == INT32_MAX` test no longer fires.

## Where things are

| What | Where |
|---|---|
| Build tree, from the shipped `build.sh` | `sco:/u1/py310v` |
| Earlier exploratory tree | `sco:/u1/py310` |
| OpenSSL 3.5.0 threads build tree | `sco:/u1/ssl35t` |
| OpenSSL 3.5.0 threads install | `sco:/usr/local/openssl-3.5.0-threads` |
| FSU pthreads | `sco:/usr/local/fsu-pthreads-3.14` |
