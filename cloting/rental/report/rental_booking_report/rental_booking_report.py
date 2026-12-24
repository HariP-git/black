from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt

from cloting.rental.report.query import company_clause, date_clause, filters_dict


def execute(filters=None):
	filters = filters_dict(filters)
	values = {}
	extra = ""
	if filters.get("booking_status"):
		values["booking_status"] = filters.booking_status
		extra += " AND b.booking_status = %(booking_status)s"
	if filters.get("payment_status"):
		values["payment_status"] = filters.payment_status
		extra += " AND b.payment_status = %(payment_status)s"
	if filters.get("customer"):
		values["customer"] = filters.customer
		extra += " AND b.customer = %(customer)s"

	data = frappe.db.sql(
		f"""
		SELECT b.name, b.customer, b.pickup_date, b.return_date, b.booking_status,
			b.payment_status, b.rental_amount, b.deposit_amount, b.grand_total,
			b.advance_received, b.deposit_received, b.company
		FROM `tabRental Booking` b
		WHERE b.docstatus < 2
		{company_clause("b", filters, values)}
		{date_clause("b.pickup_date", filters, values)}
		{extra}
		ORDER BY b.pickup_date DESC
		""",
		values,
		as_dict=True,
	)

	columns = [
		{"label": _("Booking"), "fieldname": "name", "fieldtype": "Link", "options": "Rental Booking", "width": 150},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 160},
		{"label": _("Pickup"), "fieldname": "pickup_date", "fieldtype": "Date", "width": 100},
		{"label": _("Return"), "fieldname": "return_date", "fieldtype": "Date", "width": 100},
		{"label": _("Status"), "fieldname": "booking_status", "width": 140},
		{"label": _("Payment"), "fieldname": "payment_status", "width": 95},
		{"label": _("Rental"), "fieldname": "rental_amount", "fieldtype": "Currency", "width": 110},
		{"label": _("Grand Total"), "fieldname": "grand_total", "fieldtype": "Currency", "width": 115},
		{"label": _("Advance Paid"), "fieldname": "advance_received", "fieldtype": "Currency", "width": 115},
		{"label": _("Deposit"), "fieldname": "deposit_amount", "fieldtype": "Currency", "width": 110},
	]

	chart = _build_chart(data, filters.get("chart_view") or "Status Breakdown")
	report_summary = _build_summary(data)
	return columns, data, None, chart, report_summary


def _build_summary(data):
	total_bookings = len(data)
	total_grand = sum(flt(r.grand_total) for r in data)
	total_advance = sum(flt(r.advance_received) for r in data)
	total_deposit = sum(flt(r.deposit_amount) for r in data)
	overdue_count = sum(1 for r in data if r.booking_status == "Overdue")
	active_count = sum(
		1 for r in data if r.booking_status in ("Confirmed", "Partially Handed Over", "Rented Out", "Partially Returned")
	)

	return [
		{
			"value": total_bookings,
			"label": _("Total Bookings"),
			"datatype": "Int",
			"indicator": "Blue",
		},
		{
			"value": active_count,
			"label": _("Active / Confirmed"),
			"datatype": "Int",
			"indicator": "Green",
		},
		{
			"value": overdue_count,
			"label": _("Overdue"),
			"datatype": "Int",
			"indicator": "Red" if overdue_count else "Green",
		},
		{
			"value": total_grand,
			"label": _("Total Rental Value"),
			"datatype": "Currency",
			"indicator": "Blue",
		},
		{
			"value": total_advance,
			"label": _("Advance Collected"),
			"datatype": "Currency",
			"indicator": "Green",
		},
		{
			"value": total_deposit,
			"label": _("Security Deposit"),
			"datatype": "Currency",
			"indicator": "Orange",
		},
	]


def _build_chart(data, chart_view):
	if not data:
		return None

	if chart_view == "Payment Status":
		counts = defaultdict(int)
		for row in data:
			counts[row.payment_status or _("Unpaid")] += 1
		labels = list(counts.keys())
		return {
			"data": {
				"labels": labels,
				"datasets": [{"name": _("Bookings"), "values": [counts[k] for k in labels]}],
			},
			"type": "donut",
			"colors": ["#29cd42", "#ffa00a", "#ff5858"],
		}

	if chart_view == "Daily Pickup Trend":
		by_date = defaultdict(lambda: {"grand_total": 0.0, "advance": 0.0})
		for row in data:
			key = str(row.pickup_date or "")
			by_date[key]["grand_total"] += flt(row.grand_total)
			by_date[key]["advance"] += flt(row.advance_received)
		labels = sorted(by_date.keys())
		return {
			"data": {
				"labels": labels,
				"datasets": [
					{"name": _("Grand Total"), "values": [by_date[d]["grand_total"] for d in labels]},
					{"name": _("Advance Paid"), "values": [by_date[d]["advance"] for d in labels]},
				],
			},
			"type": "bar",
			"colors": ["#5e64ff", "#29cd42"],
			"fieldtype": "Currency",
		}

	if chart_view == "Revenue by Status":
		by_status = defaultdict(lambda: {"grand_total": 0.0, "advance": 0.0})
		for row in data:
			key = row.booking_status or _("Unknown")
			by_status[key]["grand_total"] += flt(row.grand_total)
			by_status[key]["advance"] += flt(row.advance_received)
		labels = list(by_status.keys())
		return {
			"data": {
				"labels": labels,
				"datasets": [
					{"name": _("Grand Total"), "values": [by_status[s]["grand_total"] for s in labels]},
					{"name": _("Advance Paid"), "values": [by_status[s]["advance"] for s in labels]},
				],
			},
			"type": "bar",
			"colors": ["#5e64ff", "#29cd42"],
			"fieldtype": "Currency",
		}

	# Default: Status Breakdown (booking count per status)
	counts = defaultdict(int)
	for row in data:
		counts[row.booking_status or _("Unknown")] += 1
	labels = list(counts.keys())
	return {
		"data": {
			"labels": labels,
			"datasets": [{"name": _("Bookings"), "values": [counts[k] for k in labels]}],
		},
		"type": "bar",
		"colors": ["#5e64ff"],
	}
