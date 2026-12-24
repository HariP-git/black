from datetime import date, timedelta

import frappe
from frappe import _
from frappe.utils import flt, getdate, now_datetime


ALLOWED_ROLES = {
	"System Manager",
	"Administrator",
	"Owner",
	"Business Manager",
	"Accounts Manager",
	"Stock Manager",
	"Rental Manager",
	"Rental Admin",
}

INACTIVE_BOOKING_STATUSES = ("Cancelled", "Expired", "Rejected")


@frappe.whitelist(methods=["GET", "POST"])
def get_dashboard_data(
	from_date: str | None = None,
	to_date: str | None = None,
	company: str | None = None,
	branch: str | None = None,
	warehouse: str | None = None,
	category: str | None = None,
	rental_costume: str | None = None,
	customer: str | None = None,
):
	_validate_access()
	filters = _validate_filters(
		from_date=from_date,
		to_date=to_date,
		company=company,
		branch=branch,
		warehouse=warehouse,
		category=category,
		rental_costume=rental_costume,
		customer=customer,
	)

	costumes = _get_costume_performance(filters)
	settlement_summary = _get_settlement_summary(filters)
	booking_summary = _get_booking_summary(filters)
	unit_summary = _get_unit_summary(filters)
	maintenance_summary = _get_maintenance_summary(filters)
	utilization_days = _rental_utilization_days(filters)

	return {
		"filters": filters,
		"currency": frappe.get_cached_value("Company", filters["company"], "default_currency"),
		"updated_at": now_datetime().strftime("%Y-%m-%d %H:%M:%S"),
		"kpis": _build_kpis(booking_summary, settlement_summary, unit_summary, utilization_days),
		"summary": {**booking_summary, **settlement_summary},
		"costumes": costumes,
		"idle_costumes": _get_idle_costumes(filters),
		"unit_summary": unit_summary,
		"maintenance": maintenance_summary,
		"customers": _get_top_customers(filters),
		"categories": _get_category_revenue(filters),
		"charts": _get_chart_data(filters, costumes, unit_summary),
		"limitations": _get_limitations(),
	}


@frappe.whitelist(methods=["GET", "POST"])
def get_product_detail(
	item_code: str,
	from_date: str | None = None,
	to_date: str | None = None,
	company: str | None = None,
):
	_validate_access()
	filters = _validate_filters(
		from_date=from_date,
		to_date=to_date,
		company=company,
		branch=None,
		warehouse=None,
		category=None,
		rental_costume=item_code,
		customer=None,
	)
	costume = frappe.db.get_value(
		"Rental Costume",
		item_code,
		[
			"name",
			"costume_code",
			"costume_name",
			"category",
			"item",
			"default_rental_rate",
			"default_deposit",
			"replacement_value",
			"is_bundle",
		],
		as_dict=True,
	)
	if not costume:
		frappe.throw(_("Rental Costume {0} does not exist.").format(item_code))

	units = frappe.db.sql(
		"""
		SELECT unit_code, warehouse, operational_status, `condition`, colour, size,
			purchase_value, replacement_value, rental_rate, current_booking
		FROM `tabRental Costume Unit`
		WHERE rental_costume = %s AND company = %s
		ORDER BY unit_code
		""",
		[item_code, filters["company"]],
		as_dict=True,
	)
	bookings = frappe.db.sql(
		"""
		SELECT rb.name, rb.pickup_date, rb.return_date, rb.customer, rb.customer_name,
			rb.booking_status, rbi.qty, rbi.amount, rbi.deposit_amount
		FROM `tabRental Booking` rb
		INNER JOIN `tabRental Booking Item` rbi ON rbi.parent = rb.name
		WHERE rb.docstatus = 1 AND rb.company = %s
			AND rbi.rental_costume = %s
			AND rb.pickup_date <= %s AND rb.return_date >= %s
		ORDER BY rb.pickup_date DESC
		LIMIT 200
		""",
		[filters["company"], item_code, filters["to_date"], filters["from_date"]],
		as_dict=True,
	)
	maintenance = frappe.db.sql(
		"""
		SELECT rm.name, rm.rental_costume_unit, rm.job_type, rm.job_status,
			rm.completed_on, rm.remarks
		FROM `tabRental Maintenance` rm
		INNER JOIN `tabRental Costume Unit` rcu ON rcu.name = rm.rental_costume_unit
		WHERE rm.docstatus = 1 AND rm.company = %s AND rcu.rental_costume = %s
		ORDER BY rm.creation DESC
		LIMIT 100
		""",
		[filters["company"], item_code],
		as_dict=True,
	)
	return {
		"costume": costume,
		"units": units,
		"bookings": bookings,
		"maintenance": maintenance,
	}


def _validate_access():
	if not ALLOWED_ROLES.intersection(set(frappe.get_roles())):
		frappe.throw(_("You do not have permission to access Rental Financial Analytics."), frappe.PermissionError)


def _validate_filters(
	from_date,
	to_date,
	company,
	branch,
	warehouse,
	category,
	rental_costume,
	customer,
):
	try:
		to_date = getdate(to_date) if to_date else date.today()
		from_date = getdate(from_date) if from_date else to_date - timedelta(days=29)
	except Exception:
		frappe.throw(_("Please provide valid dashboard dates."))
	if from_date > to_date:
		frappe.throw(_("From Date cannot be later than To Date."))
	if (to_date - from_date).days > 366:
		frappe.throw(_("The dashboard date range cannot exceed one year."))

	companies = frappe.get_list("Company", filters={"is_group": 0}, pluck="name")
	if company and company not in companies:
		frappe.throw(_("Invalid company."))
	if len(companies) == 1:
		company = companies[0]
	elif not company:
		frappe.throw(_("Please select a company."))

	if branch and not frappe.db.exists("B  \\ranch", branch):
		frappe.throw(_("Invalid branch."))
	if warehouse and not frappe.get_list(
		"Warehouse",
		filters={"name": warehouse, "company": company, "disabled": 0},
		pluck="name",
	):
		frappe.throw(_("Invalid warehouse for the selected company."))
	if rental_costume and not frappe.db.exists("Rental Costume", rental_costume):
		frappe.throw(_("Invalid rental costume."))
	if customer and not frappe.db.exists("Customer", customer):
		frappe.throw(_("Invalid customer."))

	return {
		"from_date": from_date.isoformat(),
		"to_date": to_date.isoformat(),
		"company": company,
		"branch": branch or None,
		"warehouse": warehouse or None,
		"category": (category or "").strip() or None,
		"rental_costume": rental_costume or None,
		"customer": customer or None,
	}


def _booking_conditions(filters, alias="rb", args=None):
	args = args if args is not None else []
	conditions = [
		f"{alias}.docstatus = 1",
		f"{alias}.company = %s",
		f"{alias}.pickup_date <= %s",
		f"{alias}.return_date >= %s",
		f"{alias}.booking_status NOT IN %s",
	]
	args.extend([
		filters["company"],
		filters["to_date"],
		filters["from_date"],
		INACTIVE_BOOKING_STATUSES,
	])
	if filters.get("branch"):
		conditions.append(f"{alias}.branch = %s")
		args.append(filters["branch"])
	if filters.get("customer"):
		conditions.append(f"{alias}.customer = %s")
		args.append(filters["customer"])
	return " AND ".join(conditions)


def _costume_filter_conditions(filters, costume_alias="rc", item_alias="rbi", args=None):
	args = args if args is not None else []
	conditions = []
	if filters.get("rental_costume"):
		conditions.append(f"{item_alias}.rental_costume = %s")
		args.append(filters["rental_costume"])
	if filters.get("category"):
		conditions.append(f"{costume_alias}.category = %s")
		args.append(filters["category"])
	return conditions


def _get_booking_summary(filters):
	args = []
	conditions = _booking_conditions(filters, alias="rb", args=args)

	item_filters = _costume_filter_conditions(filters, costume_alias="rc", item_alias="rbi", args=args)
	if item_filters:
		extra_where = " AND " + " AND ".join(item_filters)
		row = frappe.db.sql(
			f"""
			SELECT
				COUNT(DISTINCT rb.name) AS booking_count,
				COUNT(DISTINCT CASE WHEN rb.is_overdue = 1 OR rb.booking_status = 'Overdue' THEN rb.name END) AS overdue_count,
				COALESCE(SUM(rbi.amount), 0) AS gross_rental_revenue,
				0 AS discount_amount,
				0 AS tax_amount,
				COALESCE(SUM(rbi.deposit_amount), 0) AS deposit_expected,
				0 AS advance_received,
				0 AS deposit_received
			FROM `tabRental Booking` rb
			INNER JOIN `tabRental Booking Item` rbi ON rbi.parent = rb.name
			LEFT JOIN `tabRental Costume` rc ON rc.name = rbi.rental_costume
			WHERE {conditions}{extra_where}
			""",
			args,
			as_dict=True,
		)[0]
	else:
		row = frappe.db.sql(
			f"""
			SELECT
				COUNT(*) AS booking_count,
				COALESCE(SUM(CASE WHEN rb.is_overdue = 1 OR rb.booking_status = 'Overdue' THEN 1 ELSE 0 END), 0) AS overdue_count,
				COALESCE(SUM(rb.rental_amount), 0) AS gross_rental_revenue,
				COALESCE(SUM(rb.discount_amount), 0) AS discount_amount,
				COALESCE(SUM(rb.tax_amount), 0) AS tax_amount,
				COALESCE(SUM(rb.deposit_amount), 0) AS deposit_expected,
				COALESCE(SUM(rb.advance_received), 0) AS advance_received,
				COALESCE(SUM(rb.deposit_received), 0) AS deposit_received
			FROM `tabRental Booking` rb
			WHERE {conditions}
			""",
			args,
			as_dict=True,
		)[0]

	gross = flt(row.gross_rental_revenue)
	discounts = flt(row.discount_amount)
	return {
		"booking_count": int(row.booking_count or 0),
		"overdue_count": int(row.overdue_count or 0),
		"gross_rental_revenue": gross,
		"rental_discounts": discounts,
		"net_rental_revenue": gross - discounts,
		"tax_amount": flt(row.tax_amount),
		"deposit_expected": flt(row.deposit_expected),
		"advance_received": flt(row.advance_received),
		"deposit_received": flt(row.deposit_received),
	}


def _get_settlement_summary(filters):
	args = [filters["company"], filters["from_date"], filters["to_date"]]
	conditions = [
		"rs.docstatus = 1",
		"rs.company = %s",
		"DATE(rs.creation) BETWEEN %s AND %s",
	]
	if filters.get("branch"):
		conditions.append("rs.branch = %s")
		args.append(filters["branch"])
	if filters.get("customer"):
		conditions.append("rs.customer = %s")
		args.append(filters["customer"])

	row = frappe.db.sql(
		f"""
		SELECT
			COUNT(*) AS settlement_count,
			COALESCE(SUM(rs.late_fee), 0) AS late_fee,
			COALESCE(SUM(rs.damage_deduction), 0) AS damage_deduction,
			COALESCE(SUM(rs.missing_accessories_deduction), 0) AS missing_accessories_deduction,
			COALESCE(SUM(rs.replacement_recovery), 0) AS replacement_recovery,
			COALESCE(SUM(rs.total_deductions), 0) AS total_deductions,
			COALESCE(SUM(rs.refund_amount), 0) AS deposit_refunded,
			COALESCE(SUM(rs.receivable_shortfall), 0) AS receivable_shortfall
		FROM `tabRental Settlement` rs
		WHERE {" AND ".join(conditions)}
		""",
		args,
		as_dict=True,
	)[0]

	late_fee = flt(row.late_fee)
	damage_recovery = (
		flt(row.damage_deduction)
		+ flt(row.missing_accessories_deduction)
		+ flt(row.replacement_recovery)
	)
	return {
		"settlement_count": int(row.settlement_count or 0),
		"late_fee": late_fee,
		"damage_deduction": flt(row.damage_deduction),
		"missing_accessories_deduction": flt(row.missing_accessories_deduction),
		"replacement_recovery": flt(row.replacement_recovery),
		"damage_recovery": damage_recovery,
		"total_recoveries": late_fee + damage_recovery,
		"total_deductions": flt(row.total_deductions),
		"deposit_refunded": flt(row.deposit_refunded),
		"receivable_shortfall": flt(row.receivable_shortfall),
	}


def _get_unit_summary(filters):
	args = [filters["company"]]
	conditions = ["rcu.company = %s"]
	if filters.get("branch"):
		conditions.append("rcu.branch = %s")
		args.append(filters["branch"])
	if filters.get("warehouse"):
		conditions.append("rcu.warehouse = %s")
		args.append(filters["warehouse"])
	if filters.get("rental_costume"):
		conditions.append("rcu.rental_costume = %s")
		args.append(filters["rental_costume"])
	if filters.get("category"):
		conditions.append("rc.category = %s")
		args.append(filters["category"])

	status_rows = frappe.db.sql(
		f"""
		SELECT rcu.operational_status AS label,
			COUNT(*) AS value,
			COALESCE(SUM(rcu.purchase_value), 0) AS purchase_value,
			COALESCE(SUM(rcu.replacement_value), 0) AS replacement_value
		FROM `tabRental Costume Unit` rcu
		LEFT JOIN `tabRental Costume` rc ON rc.name = rcu.rental_costume
		WHERE {" AND ".join(conditions)}
		GROUP BY rcu.operational_status
		ORDER BY value DESC
		""",
		args,
		as_dict=True,
	)

	by_status = {row.label: int(row.value or 0) for row in status_rows}
	total_units = sum(by_status.values())
	active_units = total_units - by_status.get("Lost", 0) - by_status.get("Retired", 0)
	fleet_value = sum(
		flt(row.purchase_value)
		for row in status_rows
		if row.label not in ("Lost", "Retired")
	)
	replacement_value = sum(
		flt(row.replacement_value)
		for row in status_rows
		if row.label not in ("Lost", "Retired")
	)
	return {
		"status_breakdown": status_rows,
		"total_units": total_units,
		"active_units": active_units,
		"available_units": by_status.get("Available", 0),
		"rented_out_units": by_status.get("Rented Out", 0) + by_status.get("Reserved", 0),
		"maintenance_units": (
			by_status.get("Under Inspection", 0)
			+ by_status.get("Under Cleaning", 0)
			+ by_status.get("Under Repair", 0)
		),
		"fleet_value": fleet_value,
		"replacement_value": replacement_value,
	}


def _get_maintenance_summary(filters):
	args = [filters["company"]]
	conditions = ["rm.docstatus = 1", "rm.company = %s"]
	if filters.get("branch"):
		conditions.append("rm.branch = %s")
		args.append(filters["branch"])
	if filters.get("rental_costume"):
		conditions.append("rcu.rental_costume = %s")
		args.append(filters["rental_costume"])

	rows = frappe.db.sql(
		f"""
		SELECT rm.job_type, rm.job_status, COUNT(*) AS count
		FROM `tabRental Maintenance` rm
		LEFT JOIN `tabRental Costume Unit` rcu ON rcu.name = rm.rental_costume_unit
		WHERE {" AND ".join(conditions)}
		GROUP BY rm.job_type, rm.job_status
		""",
		args,
		as_dict=True,
	)
	open_jobs = sum(int(r.count or 0) for r in rows if r.job_status in ("Open", "In Progress"))
	completed_jobs = sum(int(r.count or 0) for r in rows if r.job_status == "Completed")
	cleaning_jobs = sum(int(r.count or 0) for r in rows if r.job_type == "Cleaning")
	repair_jobs = sum(int(r.count or 0) for r in rows if r.job_type == "Repair")
	return {
		"open_jobs": open_jobs,
		"completed_jobs": completed_jobs,
		"cleaning_jobs": cleaning_jobs,
		"repair_jobs": repair_jobs,
	}


def _build_kpis(booking, settlement, unit, utilization_days):
	total_rental_income = flt(booking["net_rental_revenue"]) + flt(settlement["total_recoveries"])
	return {
		"gross_rental_revenue": flt(booking["gross_rental_revenue"]),
		"rental_discounts": flt(booking["rental_discounts"]),
		"net_rental_revenue": flt(booking["net_rental_revenue"]),
		"total_recoveries": flt(settlement["total_recoveries"]),
		"total_rental_income": total_rental_income,
		"deposit_received": flt(booking["deposit_received"]),
		"deposit_refunded": flt(settlement["deposit_refunded"]),
		"receivable_shortfall": flt(settlement["receivable_shortfall"]),
		"booking_count": booking["booking_count"],
		"overdue_count": booking["overdue_count"],
		"utilization_days": utilization_days,
		"available_units": unit["available_units"],
		"rented_out_units": unit["rented_out_units"],
		"fleet_value": unit["fleet_value"],
	}


def _get_costume_performance(filters):
	booking_args = []
	booking_conditions = _booking_conditions(filters, alias="rb", args=booking_args)
	item_filters = _costume_filter_conditions(filters, costume_alias="rc", item_alias="rbi", args=booking_args)
	extra_where = (" AND " + " AND ".join(item_filters)) if item_filters else ""

	unit_args = [filters["company"]]
	unit_conditions = ["company = %s", "operational_status NOT IN ('Lost', 'Retired')"]
	if filters.get("branch"):
		unit_conditions.append("branch = %s")
		unit_args.append(filters["branch"])
	if filters.get("warehouse"):
		unit_conditions.append("warehouse = %s")
		unit_args.append(filters["warehouse"])

	rows = frappe.db.sql(
		f"""
		SELECT
			rc.name AS rental_costume,
			rc.costume_code,
			rc.costume_name,
			COALESCE(rc.category, 'Uncategorized') AS category,
			COUNT(DISTINCT rb.name) AS bookings_count,
			COALESCE(SUM(rbi.qty), 0) AS qty_rented,
			COALESCE(SUM(rbi.amount), 0) AS rental_revenue,
			COALESCE(SUM(rbi.deposit_amount), 0) AS deposit_amount,
			COALESCE(MAX(u.total_units), 0) AS total_units,
			COALESCE(MAX(u.available_units), 0) AS available_units,
			COALESCE(MAX(u.fleet_value), 0) AS fleet_value
		FROM `tabRental Booking` rb
		INNER JOIN `tabRental Booking Item` rbi ON rbi.parent = rb.name
		INNER JOIN `tabRental Costume` rc ON rc.name = rbi.rental_costume
		LEFT JOIN (
			SELECT rental_costume,
				COUNT(*) AS total_units,
				SUM(CASE WHEN operational_status = 'Available' THEN 1 ELSE 0 END) AS available_units,
				COALESCE(SUM(purchase_value), 0) AS fleet_value
			FROM `tabRental Costume Unit`
			WHERE {" AND ".join(unit_conditions)}
			GROUP BY rental_costume
		) u ON u.rental_costume = rc.name
		WHERE {booking_conditions}{extra_where}
		GROUP BY rc.name, rc.costume_code, rc.costume_name, rc.category
		ORDER BY rental_revenue DESC
		LIMIT 500
		""",
		unit_args + booking_args,
		as_dict=True,
	)
	for row in rows:
		row["avg_rental_rate"] = flt(row.rental_revenue) / flt(row.qty_rented) if row.qty_rented else 0
	return rows


def _get_idle_costumes(filters):
	booking_args = []
	booking_conditions = _booking_conditions(filters, alias="rb", args=booking_args)

	costume_conditions = ["rc.is_active = 1", "rc.company = %s"]
	costume_args = [filters["company"]]
	if filters.get("branch"):
		costume_conditions.append("rc.branch = %s")
		costume_args.append(filters["branch"])
	if filters.get("category"):
		costume_conditions.append("rc.category = %s")
		costume_args.append(filters["category"])
	if filters.get("rental_costume"):
		costume_conditions.append("rc.name = %s")
		costume_args.append(filters["rental_costume"])

	booked_query = f"""
		SELECT DISTINCT rbi.rental_costume
		FROM `tabRental Booking` rb
		INNER JOIN `tabRental Booking Item` rbi ON rbi.parent = rb.name
		WHERE {booking_conditions}
	"""
	return frappe.db.sql(
		f"""
		SELECT rc.name AS rental_costume, rc.costume_code, rc.costume_name,
			COALESCE(rc.category, 'Uncategorized') AS category,
			rc.default_rental_rate
		FROM `tabRental Costume` rc
		LEFT JOIN ({booked_query}) booked ON booked.rental_costume = rc.name
		WHERE {" AND ".join(costume_conditions)} AND booked.rental_costume IS NULL
		ORDER BY rc.costume_code, rc.name
		LIMIT 200
		""",
		booking_args + costume_args,
		as_dict=True,
	)


def _get_top_customers(filters):
	args = []
	conditions = _booking_conditions(filters, alias="rb", args=args)
	return frappe.db.sql(
		f"""
		SELECT COALESCE(rb.customer_name, rb.customer) AS label,
			COALESCE(SUM(rb.rental_amount - rb.discount_amount), 0) AS value
		FROM `tabRental Booking` rb
		WHERE {conditions}
		GROUP BY rb.customer, rb.customer_name
		ORDER BY value DESC
		LIMIT 20
		""",
		args,
		as_dict=True,
	)


def _get_category_revenue(filters):
	args = []
	conditions = _booking_conditions(filters, alias="rb", args=args)
	item_filters = _costume_filter_conditions(filters, costume_alias="rc", item_alias="rbi", args=args)
	extra_where = (" AND " + " AND ".join(item_filters)) if item_filters else ""
	return frappe.db.sql(
		f"""
		SELECT COALESCE(NULLIF(rc.category, ''), 'Uncategorized') AS label,
			COALESCE(SUM(rbi.amount), 0) AS value
		FROM `tabRental Booking` rb
		INNER JOIN `tabRental Booking Item` rbi ON rbi.parent = rb.name
		INNER JOIN `tabRental Costume` rc ON rc.name = rbi.rental_costume
		WHERE {conditions}{extra_where}
		GROUP BY COALESCE(NULLIF(rc.category, ''), 'Uncategorized')
		ORDER BY value DESC
		LIMIT 20
		""",
		args,
		as_dict=True,
	)


def _rental_utilization_days(filters):
	args = [
		filters["to_date"],
		filters["from_date"],
		filters["company"],
		filters["to_date"],
		filters["from_date"],
	]
	conditions = [
		"rua.docstatus = 1",
		"rua.company = %s",
		"rua.allocation_status IN ('Hold', 'Confirmed', 'Released')",
		"rua.start_date <= %s",
		"rua.end_date >= %s",
	]
	if filters.get("branch"):
		conditions.append("rua.branch = %s")
		args.append(filters["branch"])
	return flt(
		frappe.db.sql(
			f"""
			SELECT COALESCE(SUM(DATEDIFF(LEAST(rua.end_date, %s), GREATEST(rua.start_date, %s)) + 1), 0)
			FROM `tabRental Unit Allocation` rua
			WHERE {" AND ".join(conditions)}
			""",
			args,
		)[0][0]
	)


def _get_chart_data(filters, costumes, unit_summary):
	booking_args = []
	booking_conditions = _booking_conditions(filters, alias="rb", args=booking_args)
	monthly_bookings = frappe.db.sql(
		f"""
		SELECT DATE_FORMAT(rb.pickup_date, '%%Y-%%m') AS label,
			COALESCE(SUM(rb.rental_amount - rb.discount_amount), 0) AS rental_revenue
		FROM `tabRental Booking` rb
		WHERE {booking_conditions}
		GROUP BY DATE_FORMAT(rb.pickup_date, '%%Y-%%m')
		ORDER BY label
		""",
		booking_args,
		as_dict=True,
	)

	settlement_args = [filters["company"], filters["from_date"], filters["to_date"]]
	settlement_conditions = [
		"rs.docstatus = 1",
		"rs.company = %s",
		"DATE(rs.creation) BETWEEN %s AND %s",
	]
	if filters.get("branch"):
		settlement_conditions.append("rs.branch = %s")
		settlement_args.append(filters["branch"])
	monthly_recoveries = frappe.db.sql(
		f"""
		SELECT DATE_FORMAT(rs.creation, '%%Y-%%m') AS label,
			COALESCE(SUM(rs.late_fee + rs.damage_deduction + rs.missing_accessories_deduction + rs.replacement_recovery), 0) AS recoveries
		FROM `tabRental Settlement` rs
		WHERE {" AND ".join(settlement_conditions)}
		GROUP BY DATE_FORMAT(rs.creation, '%%Y-%%m')
		ORDER BY label
		""",
		settlement_args,
		as_dict=True,
	)

	monthly_map = {}
	for row in monthly_bookings:
		monthly_map[row.label] = {"label": row.label, "rental_revenue": flt(row.rental_revenue), "recoveries": 0.0}
	for row in monthly_recoveries:
		entry = monthly_map.setdefault(row.label, {"label": row.label, "rental_revenue": 0.0, "recoveries": 0.0})
		entry["recoveries"] = flt(row.recoveries)

	monthly_revenue = [monthly_map[k] for k in sorted(monthly_map.keys())]
	top_revenue = sorted(costumes, key=lambda row: flt(row.rental_revenue), reverse=True)[:10]
	top_rented = sorted(costumes, key=lambda row: flt(row.qty_rented), reverse=True)[:10]

	return {
		"monthly_revenue": monthly_revenue,
		"top_revenue": [
			{"label": row.costume_code or row.rental_costume, "value": flt(row.rental_revenue)}
			for row in top_revenue
		],
		"top_rented": [
			{"label": row.costume_code or row.rental_costume, "value": flt(row.qty_rented)}
			for row in top_rented
		],
		"unit_status": [
			{"label": row.label, "value": int(row.value or 0)}
			for row in unit_summary["status_breakdown"]
		],
	}


def _margin(profit, revenue):
	return flt(profit) / flt(revenue) * 100 if flt(revenue) else 0


def _get_limitations():
	return [
		_("This dashboard tracks rental operations only; retail sales, purchasing, and manufacturing transactions are excluded."),
		_("Rental revenue and booking counts include submitted Rental Bookings overlapping the selected date range (excluding Cancelled, Expired, and Rejected)."),
		_("Security deposits are tracked separately from rental revenue; only late fees, damage deductions, missing accessories, and replacement recoveries count toward recoveries."),
		_("Fleet asset value is the sum of purchase values of active Rental Costume Units (excluding Lost and Retired units)."),
		_("Utilization days are calculated from submitted Rental Unit Allocations overlapping the selected date range."),
	]
