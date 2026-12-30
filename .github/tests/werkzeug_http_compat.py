"""Check the HTTP contract against the legacy and maintained runtimes."""

from importlib.metadata import version
from os import environ
from unittest.mock import patch

from werkzeug.datastructures import ImmutableOrderedMultiDict
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request as WerkzeugRequest

import odoo
from odoo.http import FutureResponse, Request, ROUTING_KEYS
from odoo.modules.module import initialize_sys_path

odoo.tools.config.parse_config(['--config=/dev/null', '--addons-path=addons', '--no-http'])
initialize_sys_path()
from odoo.addons.bus.websocket import WebsocketConnectionHandler


if environ["ODOO_WERKZEUG_VARIANT"] == "maintained":
    assert {name: version(name) for name in ("Werkzeug", "MarkupSafe", "Jinja2")} == {
        "Werkzeug": "3.1.9", "MarkupSafe": "3.0.3", "Jinja2": "3.1.6",
    }
else:
    assert version("Werkzeug") == "2.0.2"

encoded = "tag=uno&other=x&tag=%C3%B1&empty="
pairs = [("tag", "uno"), ("other", "x"), ("tag", "ñ"), ("empty", "")]
builder = EnvironBuilder(
    method="POST", query_string=encoded, data=encoded,
    content_type="application/x-www-form-urlencoded",
)
try:
    parser = WerkzeugRequest(builder.get_environ())
    # Match the storage class assigned by Odoo's WSGI entry point.
    parser.parameter_storage_class = ImmutableOrderedMultiDict
    for fields in (parser.args, parser.form):
        assert list(fields.items(multi=True)) == pairs
        assert fields.getlist("tag") == ["uno", "ñ"]
        assert fields.get("tag") == "uno" and fields.get("empty") == ""
        try:
            fields.add("tag", "unexpected")
        except TypeError:
            pass
        else:
            raise AssertionError("Odoo's request parameters must remain immutable")
finally:
    builder.close()
print("Ordered immutable query and form fields passed on Werkzeug", version("Werkzeug"))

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
