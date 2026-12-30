"""Exercise the real portal, frontend bundle and protected quotation PDF."""

import hashlib
import json
from pathlib import Path
import time
from urllib.error import URLError
from urllib.request import urlopen
from urllib.parse import urlsplit

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

origin = "http://127.0.0.1:8069"
fixture = json.loads(Path("/tmp/portal-fixture.json").read_text())
for retry in range(90):
    try:
        with urlopen(origin + "/web/health", timeout=3) as response:
            if response.status == 200:
                break
    except (TimeoutError, URLError):
        time.sleep(1)
else:
    raise RuntimeError("Synthetic Odoo HTTP server did not start")

raw_asset = urlopen(origin + "/web/static/lib/jquery/jquery.js", timeout=30).read()
blob = hashlib.sha1(f"blob {len(raw_asset)}\0".encode() + raw_asset).hexdigest()
assert blob == "cee32527fad8cb136231073fec2ad28d26af886a", blob

options = webdriver.ChromeOptions()
options.add_argument("--headless")
options.add_argument("--no-sandbox")
options.add_argument("--disable-background-networking")
options.add_argument("--disable-dev-shm-usage")
browser = webdriver.Chrome(options=options)
browser.set_page_load_timeout(90)
browser.set_script_timeout(90)

try:
    quote = f"/my/orders/{fixture['order_id']}"
    browser.get(origin + quote)
    assert "Synthetic Browser Product" not in browser.page_source

    browser.get(origin + "/web/login?redirect=/my/quotes")
    browser.find_element(By.NAME, "login").send_keys(fixture["login"])
    browser.find_element(By.NAME, "password").send_keys(fixture["password"])
    browser.find_element(By.CSS_SELECTOR, 'button[type="submit"]').click()
    WebDriverWait(browser, 45).until(lambda current: urlsplit(current.current_url).path == "/my/quotes")
    assert fixture["order_name"] in browser.page_source

    browser.get(origin + quote)
    assert "Synthetic Browser Product" in browser.page_source
    WebDriverWait(browser, 60).until(lambda current: current.execute_script("return !!(window.jQuery && window.odoo && $.fn.select2)"))
    info = browser.execute_script("""
        const fragment = $(arguments[0]);
        const rating = $("<div>").append("<i></i> ").append("<i></i> ");
        const form = $('<form><input name="item" value="one"><input name="item" value="two"></form>');
        return {
          version: $.fn.jquery,
          plugins: [$.fn.formSerialize, $.fn.nestedSortable, $.fn.select2, $.blockUI].every(fn => typeof fn === "function"),
          fragment: fragment.children().map((_, child) => child.id).get(),
          rating: rating.text(), form: form.formSerialize(),
          assets: [...document.scripts].some(script => script.src.includes("web.assets_frontend")),
        };
    """, fixture["fragment"])
    assert info == {"version": "3.6.3", "plugins": True, "fragment": ["empty", "sibling"], "rating": "  ", "form": "item=one&item=two", "assets": True}, info
    rating_result = browser.execute_async_script("""
        const done = arguments[arguments.length - 1];
        fetch("/website/static/src/snippets/s_rating/options.js").then(async response => {
            if (!response.ok) throw new Error("Rating asset unavailable");
            const source = await response.text();
            const options = {registry: {}, Class: {extend: implementation => implementation}};
            const loader = {define: (_name, build) => build(key => key === "web_editor.snippets.options" ? options : {})};
            new Function("odoo", source)(loader);
            const implementation = options.registry.Rating;
            const target = $('<div class="s_rating_icons"><span class="s_rating_active_icons"></span><span class="s_rating_inactive_icons"></span></div>');
            implementation._createIcons.call({
                $target: target, nbActiveIcons: 2, nbTotalIcons: 3, iconType: "fa-star",
                _renderIcons: implementation._renderIcons,
            });
            done({active: target.find(".fa-star").length, inactive: target.find(".fa-star-o").length, spacing: target.text()});
        }).catch(error => done({error: String(error)}));
    """)
    assert rating_result == {"active": 2, "inactive": 1, "spacing": "   "}, rating_result
    result = browser.execute_async_script("""
        const done = arguments[arguments.length - 1];
        fetch(arguments[0]).then(async response => {
            const bytes = new Uint8Array(await response.arrayBuffer());
            done({status: response.status, type: response.headers.get("content-type"), magic: String.fromCharCode(...bytes.slice(0, 5)), size: bytes.length});
        }).catch(error => done({error: String(error)}));
    """, quote + "?report_type=pdf&download=1")
    assert result["status"] == 200 and result["type"].startswith("application/pdf"), result
    assert result["magic"] == "%PDF-" and result["size"] > 1000, result
    print("Chromium passed protected quotation listing and detail, bundled jQuery and plugins, rendered fragment and rating markup, and served quotation PDF.")
    print("Served exact jQuery asset git blob", blob)
    browser.get(origin + f"/shop/product/{fixture['product_template_id']}")
    add_to_cart = WebDriverWait(browser, 30).until(
        lambda current: current.find_element(By.ID, "add_to_cart")
    )
    add_to_cart.click()
    WebDriverWait(browser, 30).until(
        lambda current: current.execute_async_script("""
            const done = arguments[arguments.length - 1];
            fetch("/shop/cart/quantity", {
              method: "POST", headers: {"Content-Type": "application/json"},
              body: JSON.stringify({jsonrpc: "2.0", method: "call", params: {}, id: 1}),
            }).then(response => response.json()).then(data => done(data.result)).catch(() => done(null));
        """) == 1
    )
    browser.get(origin + "/shop/cart")
    assert "Synthetic Browser Product" in browser.page_source
    print("Chromium passed the storefront add-to-cart form without checkout or payment.")

    browser.delete_all_cookies()
    browser.get(origin + "/web/login?redirect=/web")
    browser.find_element(By.NAME, "login").send_keys(fixture["admin_login"])
    browser.find_element(By.NAME, "password").send_keys("synthetic-backend-fixture")
    browser.find_element(By.CSS_SELECTOR, 'button[type="submit"]').click()
    WebDriverWait(browser, 60).until(lambda current: current.execute_script("""
        return Boolean(document.querySelector(".o_web_client") && window.jQuery && window.odoo);
    """))
    backend = browser.execute_script("""
        return {
            version: window.jQuery.fn.jquery,
            assets: [...document.scripts].some(script => script.src.includes("web.assets_backend")),
        };
    """)
    assert backend == {"version": "3.6.3", "assets": True}, backend
    print("Chromium passed synthetic backend login and verified jQuery in the backend bundle.")
finally:
    browser.quit()
