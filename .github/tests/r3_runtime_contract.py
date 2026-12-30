"""Assert the installed and imported runtime for the public integration jobs."""

import importlib.util
import os
from importlib.metadata import distributions, version

from odoo.tools import pdf

assert version("typing_extensions") == "4.16.0"

maintained = os.environ["ODOO_PDF_VARIANT"] == "maintained"
if maintained:
    assert pdf.PDF_BACKEND == "pypdf", pdf.PDF_BACKEND
    assert version("pypdf") == "7.4.2"
    assert importlib.util.find_spec("PyPDF2") is None
    assert all(item.metadata.get("Name", "").lower() != "pypdf2" for item in distributions())
else:
    assert pdf.PDF_BACKEND == "PyPDF2"
    assert version("PyPDF2") == "2.12.1"

if os.environ["ODOO_WERKZEUG_VARIANT"] == "maintained":
    assert {name: version(name) for name in ("Werkzeug", "MarkupSafe", "Jinja2")} == {
        "Werkzeug": "3.1.9", "MarkupSafe": "3.0.3", "Jinja2": "3.1.6",
    }
else:
    assert version("Werkzeug") == "2.0.2"

print("Integrated runtime verified:", pdf.PDF_BACKEND, version("Werkzeug"))
