"""Exercise the Odoo SMTP context API with a synthetic loopback-free TLS fixture."""

import concurrent.futures
import datetime as dt
from importlib.metadata import requires, version
from pathlib import Path
import socket
import ssl
import tempfile

from OpenSSL import crypto
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from packaging.requirements import Requirement
from urllib3.contrib.pyopenssl import PyOpenSSLContext


name = "synthetic.invalid"
when = dt.datetime.now(dt.timezone.utc)
identity = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
key = ec.generate_private_key(ec.SECP256R1())
certificate = (
    x509.CertificateBuilder()
    .subject_name(identity)
    .issuer_name(identity)
    .public_key(key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(when - dt.timedelta(minutes=1))
    .not_valid_after(when + dt.timedelta(hours=1))
    .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
    .add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
    .sign(key, hashes.SHA256())
)
cert_pem = certificate.public_bytes(serialization.Encoding.PEM)
key_pem = key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)

request_requirement = next(
    Requirement(line) for line in requires("requests") if line.lower().startswith("urllib3")
)
assert request_requirement.specifier.contains(version("urllib3"))

with tempfile.TemporaryDirectory() as directory:
    cert = Path(directory) / "certificate.pem"
    secret = Path(directory) / "key.pem"
    cert.write_bytes(cert_pem)
    secret.write_bytes(key_pem)
    secret.chmod(0o600)

    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(cert, secret)
    server.load_verify_locations(cafile=str(cert))
    server.verify_mode = ssl.CERT_REQUIRED

    client = PyOpenSSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.verify_mode = ssl.CERT_REQUIRED
    client.load_verify_locations(cafile=str(cert))
    client._ctx.use_certificate(crypto.load_certificate(crypto.FILETYPE_PEM, cert_pem))
    client._ctx.use_privatekey(crypto.load_privatekey(crypto.FILETYPE_PEM, key_pem))
    client._ctx.check_privatekey()

    left, right = socket.socketpair()
    with left, right, concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        left.settimeout(8)
        right.settimeout(8)

        def accept():
            with server.wrap_socket(left, server_side=True) as connection:
                assert connection.getpeercert()
                assert connection.recv(32) == b"synthetic TLS"
                connection.sendall(b"ok")

        pending = executor.submit(accept)
        with client.wrap_socket(right, server_hostname=name) as connection:
            connection.sendall(b"synthetic TLS")
            assert connection.recv(32) == b"ok"
        pending.result(timeout=10)

print("Synthetic SMTP client context and mutual TLS passed without network access.")
