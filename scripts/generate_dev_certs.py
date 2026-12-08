"""Generate self-signed TLS certificates for local Nginx HTTPS development."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def generate_certs(output_dir: Path) -> None:
    """Create server.crt and server.key in output_dir if OpenSSL is available."""
    openssl = shutil.which("openssl")
    if openssl is None:
        raise RuntimeError("openssl binary not found in PATH")

    output_dir.mkdir(parents=True, exist_ok=True)
    cert_path = output_dir / "server.crt"
    key_path = output_dir / "server.key"

    subprocess.run(
        [
            openssl,
            "req",
            "-x509",
            "-nodes",
            "-newkey",
            "rsa:2048",
            "-days",
            "365",
            "-keyout",
            str(key_path),
            "-out",
            str(cert_path),
            "-subj",
            "/CN=localhost/O=PulseHook Dev/C=BR",
            "-addext",
            "subjectAltName=DNS:localhost,IP:127.0.0.1",
        ],
        check=True,
    )
    print(f"Generated TLS certificate and key in {output_dir}")


if __name__ == "__main__":
    generate_certs(Path(__file__).resolve().parent.parent / "certs")
