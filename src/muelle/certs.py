"""Self-signed certificates for the executor transport (ADR 0003).

Each side of an agent connection has one certificate and pins the other's, so
no CA exists. `generate` shells out to `openssl` (the stdlib cannot create
certificates); the private key is written `0600`.
"""

import subprocess
from pathlib import Path


class CertError(Exception):
    pass


def generate(directory: Path, name: str, *, days: int = 3650, hosts: tuple[str, ...] = ()) -> tuple[Path, Path]:
    """Writes `<name>.crt` and `<name>.key` into DIRECTORY; HOSTS (DNS names or IPs) go in the SAN.

    A server certificate must list the names or addresses clients connect to."""
    if not name.replace("-", "").replace("_", "").isalnum():
        raise CertError(f"invalid certificate name {name!r}")
    cert, key = directory / f"{name}.crt", directory / f"{name}.key"
    if cert.exists() or key.exists():
        raise CertError(f"{cert} or {key} exists: refusing to overwrite")
    san = ",".join(f"IP:{h}" if h.replace(".", "").isdigit() or ":" in h else f"DNS:{h}" for h in hosts)
    cmd = [
        "openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
        "-days", str(days), "-subj", f"/CN={name}", "-keyout", str(key), "-out", str(cert),
    ]  # fmt: skip
    if san:
        cmd += ["-addext", f"subjectAltName={san}"]
    try:
        key.touch(mode=0o600)
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as e:
        key.unlink(missing_ok=True)
        cert.unlink(missing_ok=True)
        detail = e.stderr.strip() if isinstance(e, subprocess.CalledProcessError) else str(e)
        raise CertError(f"openssl failed: {detail}") from e
    return cert, key
