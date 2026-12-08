"""Does Python 3.10's ssl module actually work on OpenServer 5.0.7?

Needs the box to be able to reach the host named below over HTTPS.
Run it with the interpreter under test:
    py_install/bin/python3 -u t-ssl.py
"""
import hashlib
import socket
import ssl
import sys
import urllib.request

HOST = "www.python.org"

print(sys.version.replace("\n", " "))
print("linked against:", ssl.OPENSSL_VERSION)
fails = []


def check(what, ok):
    print("  %-46s %s" % (what, "ok" if ok else "FAIL"))
    if not ok:
        fails.append(what)


# 1. hashlib, which shares libcrypto with ssl
check("hashlib sha256 digest is correct",
      hashlib.sha256(b"abc").hexdigest() ==
      "ba7816bf8f01cfea414140de5dae2223"
      "b00361a396177a9cb410ff61f20015ad")
check("hashlib sha3_256 digest is correct",
      hashlib.sha3_256(b"abc").hexdigest() ==
      "3a985da74fe225b2045c172d6bd390bd"
      "855f086e3e9d525b46bfe24511431532")

# 2. A default context finds the compiled-in CA bundle
ctx = ssl.create_default_context()
check("the default context verifies certificates",
      ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname)
cafile = ssl.get_default_verify_paths().cafile
print("    default cafile: %s" % cafile)
nca = len(ctx.get_ca_certs())
print("    CA certificates loaded: %d" % nca)
check("a CA bundle was loaded", nca > 0)

# 3. A real handshake, with the certificate checked
proto = cipher = None
try:
    raw = socket.create_connection((HOST, 443), timeout=30)
    tls = ctx.wrap_socket(raw, server_hostname=HOST)
    proto, cipher = tls.version(), tls.cipher()[0]
    tls.sendall(b"HEAD / HTTP/1.1\r\nHost: " + HOST.encode() +
                b"\r\nConnection: close\r\n\r\n")
    status = tls.recv(64).split(b"\r\n")[0]
    tls.close()
    check("handshake with %s succeeded" % HOST, True)
    print("    %s, %s" % (proto, cipher))
    check("an HTTP response came back over it", b"200" in status)
except Exception as exc:
    check("handshake with %s succeeded" % HOST, False)
    print("    %s: %s" % (type(exc).__name__, exc))
    status = b""

check("the negotiated protocol is TLS 1.2 or better",
      proto in ("TLSv1.2", "TLSv1.3"))

# 4. Verification is real: the same certificate under the wrong name fails
try:
    raw = socket.create_connection((HOST, 443), timeout=30)
    ctx.wrap_socket(raw, server_hostname="wrong.example.com")
    check("a mismatched hostname is refused", False)
except ssl.SSLError:
    check("a mismatched hostname is refused", True)
except ssl.CertificateError:
    check("a mismatched hostname is refused", True)
except Exception as exc:
    check("a mismatched hostname is refused", False)
    print("    unexpected %s: %s" % (type(exc).__name__, exc))

# 5. The whole stack above it
try:
    url = "https://www.python.org/ftp/python/3.10.13/"
    with urllib.request.urlopen(url, timeout=60) as resp:
        body = resp.read()
    check("urllib.request fetched an https URL", resp.status == 200 and body)
except Exception as exc:
    check("urllib.request fetched an https URL", False)
    print("    %s: %s" % (type(exc).__name__, exc))

print("FAILURES: %d" % len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
