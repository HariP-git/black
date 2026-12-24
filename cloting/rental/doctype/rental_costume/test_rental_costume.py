from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from cloting.rental.doctype.rental_costume.rental_costume import RentalCostume


class TestRentalCostume(UnitTestCase):
	def test_bundle_does_not_require_or_keep_a_parent_item(self):
		doc = SimpleNamespace(
			name="BUNDLE-1",
			company="Company",
			item="STALE-ITEM",
			is_bundle=1,
			components=[
				SimpleNamespace(component_costume="SHIRT-1", component_role="Shirt", qty=1),
			],
		)

		with patch("cloting.rental.doctype.rental_costume.rental_costume.frappe.db.exists", return_value=True):
			RentalCostume.validate(doc)

		self.assertIsNone(doc.item)

	def test_regular_costume_still_requires_an_item(self):
		doc = SimpleNamespace(
			name="COSTUME-1",
			company="Company",
			item=None,
			is_bundle=0,
			components=[],
		)

		with self.assertRaises(frappe.ValidationError):
			RentalCostume.validate(doc)
