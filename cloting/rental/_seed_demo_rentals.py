import frappe

from cloting.rental.api.rental_booking import (
	check_booking_availability,
	create_rental_booking,
	place_temporary_hold,
	record_booking_payment,
)


def seed_demo_rentals():
	settings = frappe.get_single("Rental Settings")
	settings.company = "MrBlack"
	settings.default_warehouse = "Main Warehouse - Mr"
	settings.mode_of_payment = "Cash"
	settings.auto_create_accounting_documents = 0
	settings.save(ignore_permissions=True)

	units = frappe.get_all(
		"Rental Costume Unit",
		filters={
			"rental_costume": "TEST-RENTAL-SHERWANI",
			"colour": "Black",
			"size": "M",
			"company": "MrBlack",
			"operational_status": "Available",
		},
		fields=["name", "barcode"],
		order_by="unit_code asc",
	)
	if len(units) < 4:
		frappe.throw("Demo seeding requires at least four available test Sherwani units.")

	customer_names = []
	for index in range(1, 6):
		customer_name = f"DEMO Rental Customer {index:03d} - TEST ONLY"
		customer_names.append(customer_name)
		if not frappe.db.exists("Customer", customer_name):
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": customer_name,
					"customer_type": "Individual",
					"customer_group": "Individual",
					"territory": "India",
				}
			).insert(ignore_permissions=True)

	periods = [
		("2026-12-01", "2026-12-02"),
		("2026-12-05", "2026-12-06"),
		("2026-12-09", "2026-12-10"),
		("2026-12-13", "2026-12-14"),
		("2026-12-17", "2026-12-18"),
	]
	results = []

	for index, (pickup_date, return_date) in enumerate(periods, start=1):
		idempotency_key = f"demo-rental-workflow-2026-{index:02d}"
		if frappe.db.exists("Rental Booking", {"idempotency_key": idempotency_key}):
			frappe.throw(f"Demo booking {idempotency_key} already exists; refusing to duplicate.")

		customer = customer_names[index - 1]
		marker = f"[DEMO ONLY - NOT A REAL RENTAL] Scenario {index:02d}"

		enquiry = frappe.get_doc(
			{
				"doctype": "Rental Enquiry",
				"customer": customer,
				"company": "MrBlack",
				"pickup_date": pickup_date,
				"return_date": return_date,
				"occasion": marker,
				"items": [
					{
						"rental_costume": "TEST-RENTAL-SHERWANI",
						"colour": "Black",
						"size": "M",
						"qty": 1,
						"notes": marker,
					}
				],
			}
		)
		enquiry.insert(ignore_permissions=True)
		enquiry.submit()

		booking = create_rental_booking(
			customer=customer,
			pickup_date=pickup_date,
			return_date=return_date,
			company="MrBlack",
			enquiry=enquiry.name,
			idempotency_key=idempotency_key,
			items=[
				{
					"rental_costume": "TEST-RENTAL-SHERWANI",
					"colour": "Black",
					"size": "M",
					"qty": 1,
				}
			],
		)
		booking_name = booking["name"]
		booking_doc = frappe.get_doc("Rental Booking", booking_name)
		booking_doc.rental_conditions = f"{marker}. Payment fields are simulated; no money was received."
		booking_doc.save(ignore_permissions=True)

		availability = check_booking_availability(booking_name)
		if not availability.get("ok"):
			frappe.throw(f"No test inventory is available for demo booking {booking_name}.")
		place_temporary_hold(booking_name)
		allocated_unit_name = frappe.db.get_value(
			"Rental Unit Allocation",
			{
				"rental_booking": booking_name,
				"docstatus": 1,
				"allocation_status": "Hold",
			},
			"rental_costume_unit",
		)
		if not allocated_unit_name:
			frappe.throw(f"Booking {booking_name} did not receive a unit allocation.")
		unit = frappe.db.get_value(
			"Rental Costume Unit",
			allocated_unit_name,
			["name", "barcode"],
			as_dict=True,
		)
		booking_doc.reload()
		record_booking_payment(
			booking_name,
			rental_amount_paid=booking_doc.grand_total,
			deposit_amount_paid=booking_doc.deposit_amount,
		)
		booking_doc.reload()
		if booking_doc.docstatus != 1 or booking_doc.booking_status != "Confirmed":
			frappe.throw(f"Demo booking {booking_name} did not reach Confirmed status.")

		handover = frappe.get_doc(
			{
				"doctype": "Rental Handover",
				"rental_booking": booking_name,
				"company": "MrBlack",
				"handover_datetime": f"{pickup_date} 12:00:00",
				"remarks": marker,
				"items": [
					{
						"rental_costume_unit": unit.name,
						"barcode": unit.barcode,
						"condition_at_issue": "Good",
						"remarks": marker,
					}
				],
			}
		)
		handover.insert(ignore_permissions=True)
		handover.submit()

		rental_return = frappe.get_doc(
			{
				"doctype": "Rental Return",
				"rental_booking": booking_name,
				"company": "MrBlack",
				"return_datetime": f"{return_date} 16:00:00",
				"remarks": marker,
				"items": [
					{
						"rental_costume_unit": unit.name,
						"barcode": unit.barcode,
						"condition_at_return": "Good",
						"remarks": marker,
					}
				],
			}
		)
		rental_return.insert(ignore_permissions=True)
		rental_return.submit()

		inspection_name = frappe.db.get_value(
			"Rental Inspection",
			{"rental_return": rental_return.name, "rental_costume_unit": unit.name},
			"name",
		)
		if not inspection_name:
			frappe.throw(f"Return {rental_return.name} did not create its inspection.")
		inspection = frappe.get_doc("Rental Inspection", inspection_name)
		inspection.remarks = marker
		inspection.submit()

		maintenance_name = frappe.db.get_value(
			"Rental Maintenance",
			{"rental_inspection": inspection.name, "rental_costume_unit": unit.name},
			"name",
		)
		if not maintenance_name:
			frappe.throw(f"Inspection {inspection.name} did not create its cleaning task.")
		maintenance = frappe.get_doc("Rental Maintenance", maintenance_name)
		maintenance.job_status = "Completed"
		maintenance.remarks = marker
		maintenance.save(ignore_permissions=True)
		maintenance.submit()

		settlement = frappe.get_doc(
			{
				"doctype": "Rental Settlement",
				"rental_booking": booking_name,
				"customer": customer,
				"company": "MrBlack",
				"remarks": f"{marker}. No accounting or refund entries were posted.",
			}
		)
		settlement.insert(ignore_permissions=True)
		settlement.submit()

		booking_doc.reload()
		unit_status = frappe.db.get_value("Rental Costume Unit", unit.name, "operational_status")
		if booking_doc.booking_status != "Closed" or unit_status != "Available":
			frappe.throw(f"Demo workflow {index} did not close cleanly.")

		results.append(
			{
				"enquiry": enquiry.name,
				"booking": booking_name,
				"handover": handover.name,
				"return": rental_return.name,
				"inspection": inspection.name,
				"maintenance": maintenance.name,
				"settlement": settlement.name,
				"booking_status": booking_doc.booking_status,
				"unit_status": unit_status,
			}
		)

	return results
