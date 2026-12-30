"""Regression checks for the HTTP compatibility changes on the legacy runtime."""

from unittest.mock import patch

import odoo
from odoo.http import FutureResponse, Request, ROUTING_KEYS
from odoo.modules.module import initialize_sys_path

odoo.tools.config.parse_config(['--config=/dev/null', '--addons-path=addons', '--no-http'])
initialize_sys_path()
from odoo.addons.bus.websocket import WebsocketConnectionHandler

assert "websocket" in ROUTING_KEYS
response = FutureResponse()
assert response._charset == response.charset
with patch("odoo.http.request", odoo.tools.misc.DotDict(db=False)):
    response.set_cookie("session_id", "synthetic", secure=True, httponly=True, samesite="Lax")
assert "Secure" in response.headers["Set-Cookie"]
assert "HttpOnly" in response.headers["Set-Cookie"]
fake_request = odoo.tools.misc.DotDict(db=False)
assert Request.redirect(fake_request, "https://example.invalid/shop?a=x&a=y").headers["Location"] == "/shop?a=x&a=y"
handshake = WebsocketConnectionHandler._get_handshake_response({
    "connection": "Upgrade", "upgrade": "websocket", "host": "example.invalid",
    "sec-websocket-key": "dGhlIHNhbXBsZSBub25jZQ==", "sec-websocket-version": "13",
})
assert handshake.status_code == 101
assert handshake.headers["Sec-WebSocket-Accept"] == "s3pPLMBiTxaQ9kYGzzhZRbK+xOo="
print("HTTP compatibility passed: route feature detection, local redirect, session cookie and WebSocket response.")
