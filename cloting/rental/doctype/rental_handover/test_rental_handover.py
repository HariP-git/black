from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from cloting.rental.api.rental_handover import validate_handover


class TestRentalHandover(UnitTestCase):
	@patch(
		"cloting.rental.api.rental_handover.frappe.get_doc",
		return_value=frappe._dict(name="BOOK-1", docstatus=0, booking_status="Confirmed"),
	)
	def test_draft_booking_cannot_be_handed_over(self, _get_doc):
		doc = frappe._dict(rental_booking="BOOK-1")

		with self.assertRaises(frappe.ValidationError):
			validate_handover(doc)
