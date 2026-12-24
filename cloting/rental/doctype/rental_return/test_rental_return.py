from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from cloting.rental.api.rental_return import validate_return


class TestRentalReturn(UnitTestCase):
	@patch("cloting.rental.api.rental_return.frappe.db.sql", return_value=[])
	@patch("cloting.rental.api.rental_return.frappe.db.get_value", return_value=None)
	@patch("cloting.rental.api.rental_return._handed_units", return_value={"UNIT-1"})
	@patch(
		"cloting.rental.api.rental_return.frappe.get_doc",
		return_value=frappe._dict(booking_status="Rented Out"),
	)
	def test_duplicate_unit_on_one_return_is_rejected(
		self, _get_doc, _handed_units, _get_value, _sql
	):
		doc = SimpleNamespace(
			rental_booking="BOOK-1",
			return_datetime="2026-11-20 10:00:00",
			items=[
				SimpleNamespace(rental_costume_unit="UNIT-1", barcode=""),
				SimpleNamespace(rental_costume_unit="UNIT-1", barcode=""),
			],
		)

		with self.assertRaises(frappe.ValidationError):
			validate_return(doc)
