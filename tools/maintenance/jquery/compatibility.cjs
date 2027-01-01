const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM } = require("jsdom");

const root = process.argv[2] || path.join(__dirname, "../../..");
const addons = path.join(root, "addons");
const libraries = path.join(addons, "web/static/lib");
const { window } = new JSDOM(`
    <form id="form"><input name="tag" value="x y"><input name="tag" value="z"><button type="button">Click</button></form>
    <select id="choice"><option value="a">Alpha</option><option value="b">Beta</option></select>
    <ol id="sortable"><li id="item_1"><div>One</div></li></ol>
`, { url: "https://example.invalid/", runScripts: "outside-only", pretendToBeVisual: true });

try {
    for (const asset of [
        "jquery/jquery.js", "jquery.ui/jquery-ui.js", "jquery/jquery.browser.js",
        "jquery.blockUI/jquery.blockUI.js", "jquery.hotkeys/jquery.hotkeys.js",
        "jquery.placeholder/jquery.placeholder.js", "jquery.form/jquery.form.js",
        "jquery.ba-bbq/jquery.ba-bbq.js", "jquery.mjs.nestedSortable/jquery.mjs.nestedSortable.js",
        "select2/select2.js",
    ]) {
        window.eval(fs.readFileSync(path.join(libraries, asset), "utf8"));
    }

    const $ = window.jQuery;
    assert.equal($.fn.jquery, "3.6.3");
    assert.equal($.htmlPrefilter("<section/>"), "<section/>");

    const form = $("#form");
    let clicks = 0;
    form.on("click.synthetic", "button", () => clicks++);
    form.find("button").trigger("click");
    assert.equal(clicks, 1);
    assert.equal(form.formSerialize(), "tag=x%20y&tag=z");
    assert.equal(form.serializeArray().map(item => item.value).join(","), "x y,z");

    $("#choice").select2().val("b").trigger("change");
    assert.equal($("#choice").select2("val"), "b");
    $("#choice").select2("destroy");
    $("#sortable").nestedSortable({ handle: "div", items: "li", toleranceElement: "> div" });
    assert.equal($("#sortable").nestedSortable("serialize"), "item[1]=null");
    $("#sortable").nestedSortable("destroy");
    $.blockUI({ message: "Synthetic" });
    $.unblockUI();
    assert.equal($.deparam("tag=a%20b").tag, "a b");

    const snippet = $("<div>").append("<section></section><p>Next</p>");
    assert.equal(snippet.children().length, 2);
    const rating = $("<div>").append("<i></i> ").append("<i></i> ");
    assert.equal(rating.text(), "  ");
    assert.equal(rating.children().length, 2);
} finally {
    window.close();
}
console.log("jQuery and Odoo vendor plugin compatibility passed");
