frappe.query_reports["Rental Booking Report"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
		{
			fieldname: "booking_status",
			label: __("Booking Status"),
			fieldtype: "Select",
			options: [
				"",
				"Draft",
				"Availability Checked",
				"Awaiting Payment",
				"Confirmed",
				"Partially Handed Over",
				"Rented Out",
				"Partially Returned",
				"Return Inspection",
				"Settlement Pending",
				"Closed",
				"Rejected",
				"Cancelled",
				"Expired",
				"Overdue",
				"Disputed",
			].join("\n"),
		},
		{
			fieldname: "payment_status",
			label: __("Payment Status"),
			fieldtype: "Select",
			options: "\nUnpaid\nPartial\nPaid",
		},
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{
			fieldname: "chart_view",
			label: __("Chart View"),
			fieldtype: "Select",
			options: [
				"Status Breakdown",
				"Revenue by Status",
				"Daily Pickup Trend",
				"Payment Status",
			].join("\n"),
			default: "Status Breakdown",
		},
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;

		if (column.fieldname === "booking_status") {
			const statusColors = {
				Confirmed: "green",
				Closed: "green",
				"Rented Out": "blue",
				"Partially Handed Over": "blue",
				"Partially Returned": "blue",
				"Availability Checked": "cyan",
				"Awaiting Payment": "orange",
				"Return Inspection": "orange",
				"Settlement Pending": "orange",
				Draft: "gray",
				Overdue: "red",
				Cancelled: "red",
				Rejected: "red",
				Expired: "red",
				Disputed: "red",
			};
			const color = statusColors[data.booking_status] || "gray";
			return `<span class="indicator-pill ${color}">${value}</span>`;
		}

		if (column.fieldname === "payment_status") {
			const payColors = {
				Paid: "green",
				Partial: "orange",
				Unpaid: "red",
			};
			const color = payColors[data.payment_status] || "gray";
			return `<span class="indicator-pill ${color}">${value}</span>`;
		}

		return value;
	},
};
