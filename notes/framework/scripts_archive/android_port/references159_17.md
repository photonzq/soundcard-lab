- [AD45] Linux man-pages 6.20, unix(7) (dated 8 February 2026): SOCK_SEQPACKET a Unix-domain type since Linux 2.6.4,
  connection-oriented, keeping message boundaries and order; an abstract address, with a null byte first in
  `sun_path`, unconnected with the file system and gone once every reference to the socket is closed, its permissions
  without meaning; SCM_RIGHTS passing references to open file descriptions, like dup(2), at most SCM_MAX_FD = 253 per
  message; read 26 December 2026. https://man7.org/linux/man-pages/man7/unix.7.html
