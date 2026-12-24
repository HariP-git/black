from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from cloting.rental.api.rental_settlement import (
	_assert_booking_ready_for_settlement,
	calculate_settlement_values,
)


class TestRentalSettlement(UnitTestCase):
	@patch("cloting.rental.api.rental_settlement.frappe.db.sql")
	@patch(
		"cloting.rental.api.rental_settlement.frappe.get_doc",
		return_value=frappe._dict(name="BOOK-1", docstatus=1, booking_status="Settlement Pending"),
	)
	def test_settlement_waits_for_each_returned_unit_inspection(self, _get_doc, sql):
		sql.side_effect = [[("UNIT-1",)], [("UNIT-1",)], []]

		with self.assertRaises(frappe.ValidationError):
			_assert_booking_ready_for_settlement("BOOK-1")

	@patch("cloting.rental.api.rental_settlement.frappe.db.get_value")
	@patch("cloting.rental.api.rental_settlement.frappe.get_all", return_value=[])
	@patch(
		"cloting.rental.api.rental_settlement.get_settings",
		return_value=frappe._dict(late_fee_per_day=0, auto_approve_deduction_limit=0),
	)
	@patch(
		"cloting.rental.api.rental_settlement.frappe.get_doc",
		return_value=frappe._dict(
			name="BOOK-1",
			return_date="2026-11-20",
			rental_amount=100,
			deposit_amount=50,
			deposit_received=0,
		),
	)
	def test_unreceived_deposit_is_not_refunded(
		self, _get_doc, _get_settings, _get_all, _get_value
	):
		values = calculate_settlement_values("BOOK-1")

		self.assertEqual(values["deposit_amount"], 0)
		self.assertEqual(values["refund_amount"], 0)
