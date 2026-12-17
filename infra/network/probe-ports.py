"""probe-ports.py: tests the tml-app security group from outside the VPC (T6 network boundary tests).

Usage    python probe-ports.py <public-ip-or-dns>
Works on Windows, macOS and Linux with only the Python standard library.

How to read the result
  TIMEOUT  the security group dropped the packet: the port is blocked from this source
  REFUSED  the packet reached the host (the SG allows it) but nothing is listening yet
  OPEN     the SG allows it and a service answered
Expected  22 is TIMEOUT unless this machine's /32 is in the SSH rules; 5432 and 8000 are always
          TIMEOUT; 80 and 443 are OPEN once Caddy runs (REFUSED before that).
"""
import datetime
import socket
import sys
import time

PORTS = [
    (22, "SSH (blocked unless this source is in the team /32 list)"),
    (5432, "PostgreSQL (must always be blocked)"),
    (8000, "API port directly (must always be blocked)"),
    (80, "HTTP (allowed by the security group)"),
    (443, "HTTPS (allowed by the security group)"),
]


def probe(host, port, timeout=6.0):
    s = socket.socket()
    s.settimeout(timeout)
    start = time.time()
    try:
        s.connect((host, port))
        result = "OPEN"
    except socket.timeout:
        result = "TIMEOUT (dropped by the security group)"
    except ConnectionRefusedError:
        result = "REFUSED (reached the host, nothing listening)"
    except OSError as exc:
        result = f"ERROR {exc}"
    finally:
        s.close()
    return result, time.time() - start


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    host = sys.argv[1]
    now = datetime.datetime.now(datetime.timezone.utc)
    print(f"# Security group probe of {host} from outside the VPC, {now:%Y-%m-%d %H:%M:%S} UTC, 6 s timeout")
    for port, label in PORTS:
        result, took = probe(host, port)
        print(f"{port:>5}/tcp  {label:<58} -> {result}  [{took:.1f}s]")


if __name__ == "__main__":
    main()
