import ipaddress
import socket
from urllib.parse import urlparse


def validate_public_url(raw_url: str) -> tuple[bool, str, str]:
    """Validate http/https URL and block localhost, private, and reserved IP ranges (SSRF guard)."""
    candidate = raw_url.strip()
    if not candidate:
        return False, "", "Empty URL."
    if not candidate.startswith(("http://", "https://")):
        candidate = "https://" + candidate

    parsed = urlparse(candidate)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False, "", "Only valid http/https URLs are allowed."

    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local"):
        return False, "", "Localhost and internal hostnames are blocked."

    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
                return False, "", f"Blocked non-public IP address ({ip})."
    except socket.gaierror:
        return False, "", f"Could not resolve hostname: {host}"
    except Exception as exc:
        return False, "", f"URL validation failed: {exc}"

    return True, candidate, ""
