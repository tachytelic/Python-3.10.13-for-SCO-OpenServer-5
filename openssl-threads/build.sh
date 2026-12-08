#!/bin/sh
# Build OpenSSL 3.5.0 WITH threads on SCO OpenServer 5.0.7, for Python
# 3.10's _ssl and _hashlib.
#
# Run this script ON the SCO machine, in a writable directory on /u1.
#
# Why a second copy of OpenSSL:
#   Python 3.10 requires OpenSSL 1.1.1 or later, so the 1.0.2q that the
#   Python 3.7 port uses is too old.  openssl-sco installs 3.5.0 at
#   /usr/local/openssl-3.5.0, but configures it no-threads, and _ssl.c
#   refuses to compile unless OPENSSL_THREADS is defined.  This builds the
#   same release with threads into its own prefix and touches nothing that
#   is already installed.
#
#   The difference between 1.0.2 and 3.x matters here.  1.0.2 asks the
#   application to supply locking callbacks, so "threads" costs it nothing.
#   3.x calls pthread_* itself, so this build genuinely links against FSU
#   pthreads.  The thing to watch is pthread_rwlock_*, which FSU has not
#   got: OpenSSL guards its rwlock path with
#       #if defined(PTHREAD_RWLOCK_INITIALIZER) && !defined(_KLT_MODEL_)
#   and FSU's <pthread.h> defines no PTHREAD_RWLOCK_INITIALIZER, so the
#   mutex path is taken and nothing missing is referenced.
#
# Required:
#   GCC 3.4.6, at /usr/local/bin/gcc-3.4.6 or in $GCC.
#   Perl 5.10 or newer.  OpenSSL's Configure opens with "use 5.10.0;" and
#       OpenServer ships 5.8.8; perl-sco installs 5.38.2.
#   FSU pthreads 3.14 at /usr/local/fsu-pthreads-3.14.
#   openssl-3.5.0.tar.gz next to this script, or curl to fetch it.
#
# Output: installed to /usr/local/openssl-3.5.0-threads.

set -e

SCRIPT_DIR=`cd \`dirname "$0"\` && pwd`
VERSION=3.5.0
TARBALL=openssl-${VERSION}.tar.gz
SRCDIR=openssl-${VERSION}

PREFIX=/usr/local/openssl-${VERSION}-threads
FSU=/usr/local/fsu-pthreads-3.14

PATH=/usr/local/bin:/usr/gnu/bin:/usr/ccs/bin:/usr/bin:/bin
export PATH
umask 022

if [ -n "$GCC" ]; then
    CC="$GCC"
elif [ -x /usr/local/bin/gcc-3.4.6 ]; then
    CC=/usr/local/bin/gcc-3.4.6
else
    CC="${CC:-gcc}"
fi
export CC
echo "Using $CC"

PERL=${PERL:-/usr/local/perl-5.38.2/bin/perl}
if [ ! -x "$PERL" ]; then
    PERL=`which perl 2>/dev/null` || true
fi
if [ -z "$PERL" ] || [ ! -x "$PERL" ]; then
    echo "ERROR: no perl found.  OpenSSL's Configure requires Perl 5.10+;" >&2
    echo "       OpenServer ships 5.8.8.  See ../../perl-sco." >&2
    exit 1
fi
pv=`"$PERL" -e 'printf "%vd", $^V'`
case "$pv" in
    5.8.*|5.6.*|5.9.*)
        echo "ERROR: $PERL is $pv, older than the 5.10 Configure needs." >&2
        exit 1 ;;
esac
echo "Using $PERL ($pv)"

if [ ! -f "$FSU/lib/libgthreads.a" ]; then
    echo "ERROR: FSU pthreads not found at $FSU." >&2
    echo "       See ../../fsu-pthreads-probe/README.md." >&2
    exit 1
fi
echo "Using FSU pthreads at $FSU"

if [ ! -f "$TARBALL" ]; then
    echo "Fetching $TARBALL..."
    /usr/local/bin/curl -LO "https://github.com/openssl/openssl/releases/download/openssl-${VERSION}/${TARBALL}"
fi

rm -rf "$SRCDIR"
gtar xzf "$TARBALL"
# GNU tar writes PaxHeaders directories that SCO's find trips over later.
find "$SRCDIR" -name 'PaxHeaders*' -exec rm -rf {} + 2>/dev/null || true
cd "$SRCDIR"

echo "Applying the SCO patch..."
patch -p1 < "$SCRIPT_DIR/patches/openssl-${VERSION}-sco.patch"

# The sco5-gcc target leaves thread_cflag as "(unknown)", and Configure then
# refuses "threads" until a compiler option is supplied by hand: that is what
# -D_REENTRANT is doing on the command line, not a hint to the source.
#
# --openssldir=/usr/local/ssl is deliberate and must not change.  It makes
# the compiled-in default CA file /usr/local/ssl/cert.pem, which curl-sco
# already provides as a symlink to the Mozilla bundle, so
# ssl.create_default_context() in Python finds certificates unaided.  Only
# install_sw is run below, so nothing under /usr/local/ssl is written.
echo "Configuring with threads..."
"$PERL" Configure sco5-gcc \
    --prefix="$PREFIX" \
    --openssldir=/usr/local/ssl \
    no-shared threads no-tests no-asm \
    --with-rand-seed=egd \
    -D_REENTRANT \
    -DSHUT_RD=0 -DSHUT_WR=1 -DSHUT_RDWR=2 \
    -Dsocklen_t=int \
    -Din_addr_t=unsigned \
    -DOPENSSL_USE_IPV6=0 \
    -DOPENSSL_USE_USLEEP \
    -I"$FSU/include" \
    -L"$FSU/lib" \
    -lgthreads \
    -include"$SCRIPT_DIR/sco-compat.h" \
    CC="$CC"

if grep "define OPENSSL_THREADS" include/openssl/configuration.h >/dev/null; then
    echo "OPENSSL_THREADS is defined."
else
    echo "ERROR: OPENSSL_THREADS is not defined after configure." >&2
    exit 1
fi

echo "Compiling..."
gmake

echo "Installing to $PREFIX (install_sw only)..."
gmake install_sw

echo
"$PREFIX/bin/openssl" version -a | head -3
echo
echo "Built and installed: $PREFIX"
echo "Now build Python with ../build.sh, which looks there."
