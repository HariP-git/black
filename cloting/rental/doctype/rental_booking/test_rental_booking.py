from datetime import date
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase

from cloting.rental.api.rental_accounting import _post_rental_advance_payment
from cloting.rental.api.rental_availability import find_available_bundles
from cloting.rental.constants import BLOCKING_UNIT_STATUSES, CLEANING_STATUS
from cloting.rental.report.costume_utilization_report.costume_utilization_report import _occupied_days
from cloting.rental.utils import occupancy_end_exclusive


class TestRentalBooking(UnitTestCase):
	def test_cleaning_buffer_starts_after_inclusive_return_date(self):
		return_date = date(2026, 11, 20)
		self.assertEqual(occupancy_end_exclusive(return_date, 0), date(2026, 11, 21))
		self.assertEqual(occupancy_end_exclusive(return_date, 1), date(2026, 11, 22))

	def test_units_requiring_inspection_are_not_available(self):
		self.assertIn("Returned", BLOCKING_UNIT_STATUSES)
		self.assertIn("Under Inspection", BLOCKING_UNIT_STATUSES)
		self.assertEqual(CLEANING_STATUS, "Under Cleaning")

	def test_utilization_merges_overlapping_allocations(self):
		allocations = [
			frappe._dict(start_date=date(2026, 11, 1), end_date=date(2026, 11, 3)),
			frappe._dict(start_date=date(2026, 11, 3), end_date=date(2026, 11, 5)),
		]
		self.assertEqual(
			_occupied_days(allocations, date(2026, 11, 1), date(2026, 11, 10)),
			5,
		)

	@patch("cloting.rental.api.rental_availability.find_available_units")
	@patch("cloting.rental.api.rental_availability._bundle_components")
	@patch("cloting.rental.api.rental_availability.frappe.db.get_value", return_value=1)
	def test_bundle_availability_requires_every_mandatory_component(
		self, _get_value, components, available_units
	):
		components.return_value = [
			frappe._dict(
				component_costume="Sherwani",
				component_role="Sherwani",
				qty=1,
				mandatory=1,
				size=None,
				colour=None,
			),
			frappe._dict(
				component_costume="Turban",
				component_role="Turban",
				qty=1,
				mandatory=1,
				size="Free Size",
				colour=None,
			),
		]
		available_units.side_effect = [
			{"sufficient": True, "available_unit_ids": ["SH-001"], "available_qty": 1},
			{"sufficient": False, "available_unit_ids": [], "available_qty": 0},
		]

		result = find_available_bundles("SH001", "M", "Black", "2026-11-20", "2026-11-22")

		self.assertFalse(result["sufficient"])
		self.assertEqual(result["available_qty"], 0)
		self.assertEqual(result["blocked_component"], "Turban")

	@patch("cloting.rental.api.rental_booking.allocate_units_for_booking")
	@patch("cloting.rental.api.rental_booking.check_booking_availability")
	@patch("cloting.rental.api.rental_booking.frappe.db.exists", return_value=None)
	@patch("cloting.rental.api.rental_booking.frappe.has_permission")
	@patch("cloting.rental.api.rental_booking.get_settings", return_value=frappe._dict(hold_expiry_hours=2))
	@patch("cloting.rental.api.rental_booking.add_to_date", return_value="2026-11-20 12:00:00")
	@patch("cloting.rental.api.rental_booking.now_datetime", return_value="2026-11-20 10:00:00")
	@patch("cloting.rental.api.rental_booking.frappe.get_doc")
	def test_draft_booking_persists_hold_expiry_before_allocating(
		self, get_doc, _now_datetime, _add_to_date, _get_settings, _has_permission,
		_exists, check_availability, allocate_units,
	):
		state = {"booking_status": "Draft", "hold_expires_on": None}

		class Booking:
			name = "BOOK-1"

			def __init__(self):
				self.booking_status = state["booking_status"]
				self.hold_expires_on = state["hold_expires_on"]

			def reload(self):
				self.booking_status = state["booking_status"]
				self.hold_expires_on = state["hold_expires_on"]

			def save(self):
				state["booking_status"] = self.booking_status
				state["hold_expires_on"] = self.hold_expires_on

		booking = Booking()
		get_doc.return_value = booking
		check_availability.side_effect = lambda _name: state.update(booking_status="Availability Checked")

		from cloting.rental.api.rental_booking import place_temporary_hold

		result = place_temporary_hold(booking.name)

		self.assertEqual(allocate_units.call_args.args[0].hold_expires_on, "2026-11-20 12:00:00")
		self.assertEqual(result["hold_expires_on"], "2026-11-20 12:00:00")

	@patch("erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry")
	@patch(
		"cloting.rental.api.rental_accounting.frappe.db.get_value",
		return_value=frappe._dict(company="Company", account_type="Cash", is_group=0, disabled=0),
	)
	@patch(
		"cloting.rental.api.rental_accounting.frappe.get_doc",
		return_value=frappe._dict(name="SINV-1", outstanding_amount=80),
	)
	@patch("cloting.rental.api.rental_accounting.frappe.db.sql", return_value=[(20,)])
	def test_rental_advance_posts_only_the_unallocated_balance(
		self, _sql, _get_doc, _get_value, get_payment_entry
	):
		payment = MagicMock()
		get_payment_entry.return_value = payment
		booking = frappe._dict(
			name="BOOK-1",
			company="Company",
			advance_received=50,
			sales_invoice="SINV-1",
		)
		settings = frappe._dict(rental_payment_account="Cash - Company", mode_of_payment="Cash")

		_post_rental_advance_payment(booking, settings)

		get_payment_entry.assert_called_once_with(
			"Sales Invoice",
			"SINV-1",
			party_amount=30,
			bank_account="Cash - Company",
		)
		self.assertEqual(payment.mode_of_payment, "Cash")
		payment.insert.assert_called_once_with()
		payment.submit.assert_called_once_with()

	@patch("erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry")
	@patch(
		"cloting.rental.api.rental_accounting.frappe.db.get_value",
		return_value=frappe._dict(company="Company", account_type="Cash", is_group=0, disabled=0),
	)
	@patch("cloting.rental.api.rental_accounting.frappe.db.sql", return_value=[(50,)])
	def test_rental_advance_already_paid_to_invoice_is_not_posted_again(
		self, _sql, _get_value, get_payment_entry
	):
		booking = frappe._dict(
			name="BOOK-1",
			company="Company",
			advance_received=50,
			sales_invoice="SINV-1",
		)
		settings = frappe._dict(rental_payment_account="Cash - Company", mode_of_payment="Cash")

		_post_rental_advance_payment(booking, settings)

		get_payment_entry.assert_not_called()
