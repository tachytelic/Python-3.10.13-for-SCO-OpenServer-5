/*
 * sco-compat.h -- POSIX bits OpenServer 5.0.7 predates, force-included into
 * every OpenSSL translation unit with -include.
 *
 * SHUT_RD/WR/RDWR, socklen_t, in_addr_t and OPENSSL_USE_IPV6 are handled on
 * the command line; this file carries what cannot be expressed as a -D.
 */
#ifndef SCO_COMPAT_H
#define SCO_COMPAT_H

/* OpenSSL compiles .s files through gcc, which applies -include to them too.
 * Everything below is C and must be invisible to the assembler. */
#ifndef __ASSEMBLER__

#include <sys/types.h>
#include <sys/socket.h>

/* OpenServer has no struct sockaddr_storage. Same shape as the POSIX one:
 * large enough for any sockaddr, aligned for the widest member. */
#ifndef _SS_MAXSIZE
# define _SS_MAXSIZE    128
# define _SS_ALIGNSIZE  (sizeof(long))
# define _SS_PAD1SIZE   (_SS_ALIGNSIZE - sizeof(unsigned short))
# define _SS_PAD2SIZE   (_SS_MAXSIZE - (sizeof(unsigned short) + \
                         _SS_PAD1SIZE + _SS_ALIGNSIZE))
struct sockaddr_storage {
    unsigned short  ss_family;
    char            __ss_pad1[_SS_PAD1SIZE];
    long            __ss_align;
    char            __ss_pad2[_SS_PAD2SIZE];
};
#endif

/* OpenServer has no /dev/urandom and no getrandom(). The only entropy source
 * is PRNGD, which SCO's own ssh package runs, serving the EGD protocol on this
 * socket. Built with --with-rand-seed=egd to use it. */
#ifndef DEVRANDOM_EGD
# define DEVRANDOM_EGD "/etc/egd-pool"
#endif

#endif /* !__ASSEMBLER__ */

#endif /* SCO_COMPAT_H */
