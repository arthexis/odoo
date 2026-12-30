"""Seed only fictitious records for the isolated browser job."""

import json
from pathlib import Path
from lxml import html

company = env.company
partner = env["res.partner"].create({"name": "Synthetic Portal Buyer", "email": "buyer@example.invalid"})
login = "qa-buyer@example.invalid"
password = "synthetic-browser-fixture"
env["res.users"].with_context(no_reset_password=True).create({
    "login": login, "password": password, "partner_id": partner.id,
    "groups_id": [(6, 0, [env.ref("base.group_portal").id])],
})
admin = env.ref("base.user_admin")
admin.password = "synthetic-backend-fixture"
product = env["product.product"].create({
    "name": "Synthetic Browser Product", "list_price": 100, "website_published": True,
})
quote = env["sale.order"].create({
    "partner_id": partner.id, "company_id": company.id, "client_order_ref": "SYNTHETIC-REFERENCE",
    "order_line": [(0, 0, {"product_id": product.id, "name": "Synthetic Browser Product", "product_uom_qty": 1, "price_unit": 100})],
})
# Mark the quotation as sent without calling the mail composer.
quote.message_subscribe(partner_ids=[partner.id])
quote.write({"state": "sent"})
env["ir.config_parameter"].sudo().set_param("web.base.url", "http://127.0.0.1:8069")
env["ir.config_parameter"].sudo().set_param("report.url", "http://127.0.0.1:8069")

template = "website_sale.dynamic_filter_template_product_template_ci_marker"
env["ir.ui.view"].create({
    "name": "Synthetic dynamic snippet", "key": template, "type": "qweb",
    "arch": f'<t t-name="{template}"><div id="snippet"><section id="empty"></section><p id="sibling">Synthetic fragment</p></div></t>',
})
records_filter = env["ir.filters"].create({
    "name": "Synthetic product filter", "model_id": "product.template", "domain": repr([("id", "=", product.product_tmpl_id.id)]),
})
snippet = env["website.snippet.filter"].create({"name": "Synthetic", "filter_id": records_filter.id, "field_names": "name", "limit": 1})
[fragment] = snippet._render(template, 1)
node = html.fragment_fromstring(fragment)
assert [child.get("id") for child in node] == ["empty", "sibling"]
assert '</section>' in fragment, fragment

Path("/tmp/portal-fixture.json").write_text(json.dumps({
    "login": login, "password": password, "order_id": quote.id, "order_name": quote.name, "fragment": fragment,
    "product_template_id": product.product_tmpl_id.id, "admin_login": admin.login,
}))
env.cr.commit()
print("Synthetic portal buyer and quotation seeded; website snippet serialized as HTML.")
