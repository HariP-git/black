import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, cint, flt, get_datetime, now_datetime

from cloting.rental.api.rental_availability import (
	allocate_units_for_booking,
	check_rental_availability,
	confirm_holds,
	find_available_units,
	release_allocations,
)
from cloting.rental.utils import default_company, get_settings, money


@frappe.whitelist(methods=["POST"])
def create_rental_booking(
	customer: str,
	pickup_date: str,
	return_date: str,
	items: str | list,
	company: str | None = None,
	branch: str | None = None,
	enquiry: str | None = None,
	idempotency_key: str | None = None,
):
	frappe.has_permission("Rental Booking", "create", throw=True)
	if idempotency_key:
		existing = frappe.db.get_value("Rental Booking", {"idempotency_key": idempotency_key}, "name")
		if existing:
			return frappe.get_doc("Rental Booking", existing).as_dict()

	if isinstance(items, str):
		items = frappe.parse_json(items)

	doc = frappe.new_doc("Rental Booking")
	doc.customer = customer
	doc.pickup_date = pickup_date
	doc.return_date = return_date
	doc.company = company or default_company()
	doc.branch = branch
	doc.rental_enquiry = enquiry
	doc.idempotency_key = idempotency_key
	doc.booking_status = "Draft"
	for row in items:
		doc.append("items", row)
	doc.insert()
	return doc.as_dict()


@frappe.whitelist(methods=["POST"])
def check_booking_availability(booking: str):
	doc = frappe.get_doc("Rental Booking", booking)
	frappe.has_permission(doc, "write", throw=True)
	results = []
	for row in doc.items:
		result = find_available_units(
			row.rental_costume,
			row.size,
			row.colour,
			doc.pickup_date,
			doc.return_date,
			qty=row.qty,
			company=doc.company,
		)
		results.append(result)
		if not result["sufficient"]:
			doc.booking_status = "Draft"
			doc.save()
			return {"ok": False, "lines": results}
	doc.booking_status = "Availability Checked"
	doc.save()
	return {"ok": True, "lines": results}


@frappe.whitelist(methods=["POST"])
def place_temporary_hold(booking: str):
	doc = frappe.get_doc("Rental Booking", booking)
	frappe.has_permission(doc, "write", throw=True)
	if doc.booking_status not in ("Draft", "Availability Checked", "Awaiting Payment"):
		frappe.throw(_("Cannot place a hold on a booking in status {0}.").format(doc.booking_status))

	settings = get_settings()
	if doc.booking_status == "Draft":
		check_booking_availability(doc.name)
		doc.reload()
	existing = frappe.db.exists(
		"Rental Unit Allocation",
		{"rental_booking": doc.name, "docstatus": 1, "allocation_status": ["in", ["Hold", "Confirmed"]]},
	)
	if not existing:
		hold_expires_on = add_to_date(now_datetime(), hours=cint(settings.hold_expiry_hours) or 2)
		doc.hold_expires_on = hold_expires_on
		doc.save()
		allocate_units_for_booking(doc, allocation_status="Hold")
		doc.reload()
		doc.hold_expires_on = hold_expires_on
	doc.booking_status = "Awaiting Payment"
	doc.save()
	return {"hold_expires_on": str(doc.hold_expires_on)}


@frappe.whitelist(methods=["POST"])
def record_booking_payment(
	booking: str,
	rental_amount_paid: float | int | str | None = None,
	deposit_amount_paid: float | int | str | None = None,
):
	"""Record cumulative collected amounts and post any new amount when accounting is enabled."""
	doc = frappe.get_doc("Rental Booking", booking)
	frappe.has_permission(doc, "write", throw=True)
	if doc.booking_status in ("Closed", "Cancelled", "Expired", "Rejected"):
		frappe.throw(_("Payments cannot be recorded for a booking in status {0}.").format(doc.booking_status))
	if rental_amount_paid is not None:
		amount = money(rental_amount_paid)
		if amount < 0 or amount > money(doc.grand_total):
			frappe.throw(_("Rental payments must be between 0 and the booking total."))
		doc.advance_received = amount
	if deposit_amount_paid is not None:
		amount = money(deposit_amount_paid)
		if amount < 0 or amount > money(doc.deposit_amount):
			frappe.throw(_("Deposit payments must be between 0 and the required deposit."))
		doc.deposit_received = amount
	_refresh_payment_status(doc)
	if doc.docstatus == 0:
		doc.save()
	else:
		doc.db_set(
			{
				"advance_received": doc.advance_received,
				"deposit_received": doc.deposit_received,
				"payment_status": doc.payment_status,
			}
		)
		doc.reload()

	if doc.docstatus == 1 and cint(get_settings().auto_create_accounting_documents):
		from cloting.rental.api.rental_accounting import post_booking_accounting

		post_booking_accounting(doc.name)
	return {"payment_status": doc.payment_status, "booking_status": doc.booking_status}


def _refresh_payment_status(doc):
	settings = get_settings()
	required = money(doc.grand_total) * flt(settings.advance_payment_percent or 100) / 100.0
	if money(doc.advance_received) <= 0 and money(doc.deposit_received) <= 0:
		doc.payment_status = "Unpaid"
	elif money(doc.advance_received) + 0.005 < money(doc.grand_total):
		doc.payment_status = "Partial"
	else:
		doc.payment_status = "Paid"

	if money(doc.advance_received) + 0.005 >= required and doc.booking_status in (
		"Awaiting Payment",
		"Availability Checked",
	):
		confirm_booking(doc.name, already_loaded=doc)


@frappe.whitelist(methods=["POST"])
def confirm_booking(booking: str, already_loaded: object | None = None):
	doc = already_loaded or frappe.get_doc("Rental Booking", booking)
	frappe.has_permission(doc, "write", throw=True)
	settings = get_settings()
	required = money(doc.grand_total) * flt(settings.advance_payment_percent or 100) / 100.0
	if money(doc.advance_received) + 0.005 < required:
		frappe.throw(
			_("Advance of {0} is required before confirmation. Received {1}.").format(
				required, doc.advance_received
			)
		)

	holds = frappe.get_all(
		"Rental Unit Allocation",
		filters={"rental_booking": doc.name, "docstatus": 1, "allocation_status": "Hold"},
		pluck="name",
	)
	if not holds and not frappe.db.exists(
		"Rental Unit Allocation",
		{"rental_booking": doc.name, "docstatus": 1, "allocation_status": "Confirmed"},
	):
		allocate_units_for_booking(doc, allocation_status="Confirmed")
	else:
		confirm_holds(doc.name)

	doc.booking_status = "Confirmed"
	if doc.docstatus == 0:
		doc.save()
		doc.submit()
	else:
		doc.db_set("booking_status", "Confirmed")

	if doc.rental_enquiry:
		frappe.db.set_value("Rental Enquiry", doc.rental_enquiry, "status", "Converted to Booking")
		frappe.db.set_value("Rental Enquiry", doc.rental_enquiry, "converted_booking", doc.name)

	if cint(get_settings().auto_create_accounting_documents):
		from cloting.rental.api.rental_accounting import post_booking_accounting

		post_booking_accounting(doc.name)
	return doc.name


@frappe.whitelist(methods=["POST"])
def cancel_booking(booking: str, reason: str | None = None):
	doc = frappe.get_doc("Rental Booking", booking)
	frappe.has_permission(doc, "cancel", throw=True)
	if doc.booking_status in ("Partially Handed Over", "Rented Out", "Partially Returned", "Return Inspection"):
		frappe.throw(_("Cannot cancel after handover. Manager must resolve this as a dispute."))
	if not set(frappe.get_roles()).intersection({"Rental Manager", "Rental Admin", "System Manager"}):
		frappe.throw(_("Only a Rental Manager can cancel a booking."), frappe.PermissionError)
	release_allocations(doc.name)
	doc.booking_status = "Cancelled"
	if doc.docstatus == 1:
		doc.cancel()
	else:
		doc.save()
	if reason:
		doc.add_comment("Comment", reason)
	return doc.name


def refresh_overdue_bookings():
	# Rental dates are date-only; the return date remains due through that
	# calendar day and becomes overdue at the start of the next day.
	for name in frappe.get_all(
		"Rental Booking",
		filters={
			"docstatus": 1,
			"booking_status": ["in", ["Rented Out", "Partially Handed Over", "Partially Returned"]],
		},
		pluck="name",
	):
		return_date = frappe.db.get_value("Rental Booking", name, "return_date")
		if not return_date or now_datetime() < get_datetime(add_days(return_date, 1)):
			continue
		frappe.db.set_value("Rental Booking", name, "is_overdue", 1)
		frappe.db.set_value("Rental Booking", name, "booking_status", "Overdue")
