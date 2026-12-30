"""Exercise ordinary HTTP and WebSocket functionality on loopback only."""

import socket
import time

import requests

origin = "http://127.0.0.1:8069"
session = requests.Session()
session.trust_env = False
for _ in range(45):
    try:
        if session.get(origin + "/web/health", timeout=3).ok:
            break
    except requests.ConnectionError:
        pass
    time.sleep(1)
else:
    raise RuntimeError("Odoo HTTP fixture did not start")

def rpc(path, params=None):
    response = session.post(origin + path, json={
        "jsonrpc": "2.0", "method": "call", "params": params or {}, "id": 1,
    }, timeout=15)
    response.raise_for_status()
    body = response.json()
    assert "error" not in body, body
    return response, body["result"]

anonymous = session.get(origin + "/test_http/greeting-user", allow_redirects=False, timeout=15)
assert anonymous.is_redirect, anonymous.status_code
login, identity = rpc("/web/session/authenticate", {
    "db": "odoo_patch_lab", "login": "admin", "password": "synthetic-http-fixture",
})
assert identity["uid"] and session.cookies.get("session_id")
assert "HttpOnly" in login.headers["Set-Cookie"]
_, same_identity = rpc("/web/session/get_session_info")
assert same_identity["uid"] == identity["uid"]
greeting = session.get(origin + "/test_http/greeting-user", timeout=15)
assert greeting.status_code == 200 and greeting.text == "Tek'ma'te"

payload = "Fictitious attachment with accents: ñ".encode()
uploaded = session.post(origin + "/test_http/upload_file", files={"ufile": ("fixture.txt", payload)}, timeout=15)
uploaded.raise_for_status()
assert uploaded.content == payload, uploaded.status_code
_, bus = rpc("/websocket/peek_notifications", {"channels": [], "last": 0, "is_first_poll": True})
assert isinstance(bus["channels"], list) and isinstance(bus["notifications"], list)

cookie = session.cookies.get("session_id")
with socket.create_connection(("127.0.0.1", 8069), timeout=10) as connection:
    request = (
        "GET /websocket HTTP/1.1\r\nHost: 127.0.0.1:8069\r\n"
        "Upgrade: websocket\r\nConnection: Upgrade\r\n"
        "Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
        f"Cookie: session_id={cookie}\r\n\r\n"
    )
    connection.sendall(request.encode("ascii"))
    with connection.makefile("rb") as response:
        status = response.readline(1024).decode("ascii").strip()
        assert " 101 " in status, status
        headers = {}
        while True:
            line = response.readline(4096).decode("ascii").strip()
            if not line:
                break
            name, _, value = line.partition(":")
            headers[name.lower()] = value.strip()
        assert headers.get("sec-websocket-accept") == "s3pPLMBiTxaQ9kYGzzhZRbK+xOo="
print("Live Odoo passed session login, protected route, multipart file round trip, bus polling and WebSocket upgrade.")
