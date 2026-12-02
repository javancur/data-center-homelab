# Networking command reference
OSI layers: physical (signals), data link (frames/MAC), network (IP/routing), transport (TCP/UDP), session (dialog), presentation (encoding), application (HTTP/DNS). TCP establishes a reliable ordered stream; UDP sends datagrams. DHCP assigns network settings using discover, offer, request, acknowledge. DNS resolves names; NSS may also use local files. SSH provides encrypted remote administration; verify host keys and never publish keys. CIDR /24 means 24 network bits in IPv4, leaving 8 host bits; routing selects the longest matching prefix. Default route handles unmatched destinations.

| Command | Purpose |
|---|---|
| ip link | Interface state |
| ip route | Routing table |
| ss -ltn | Listening TCP sockets |
| getent hosts localhost | Local name resolution |
| curl --max-time 2 | HTTP response inspection (supply only authorized local URL) |
| stat | Permissions and ownership |
| systemctl is-active | Service state |
| top | CPU and process activity |
| free -h | Memory |
| df -h | Filesystem usage |

Raw output can reveal identifiers; inspect locally only. No external probes are implemented. TCP success does not imply HTTP health; local NSS success does not prove external DNS.
