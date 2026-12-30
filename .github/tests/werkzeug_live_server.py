"""Start the existing synthetic Odoo registry and its test upload route."""

import sys

import odoo
from odoo.modules.module import initialize_sys_path

odoo.tools.config.parse_config(sys.argv[1:])
initialize_sys_path()
from odoo.addons.test_http import controllers

controllers.should_fail = False
odoo.service.server.start(preload=["odoo_patch_lab"])
