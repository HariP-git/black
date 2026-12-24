frappe.pages["product-financial-analytics"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Rental Financial Analytics"),
		single_column: true,
	});

	wrapper.product_financial_analytics = new ProductFinancialAnalytics(wrapper, page);
};

class ProductFinancialAnalytics {
	constructor(wrapper, page) {
		this.wrapper = wrapper;
		this.page = page;
		this.charts = [];
		this.setup_filters();
		this.render_shell();
		this.refresh();
	}

	setup_filters() {
		const today = frappe.datetime.get_today();
		this.from_date = this.page.add_field({
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(today),
			change: () => this.refresh(),
		});
		this.to_date = this.page.add_field({
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: today,
			change: () => this.refresh(),
		});
		this.company = this.page.add_field({
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			change: () => this.refresh(),
		});
		this.branch = this.page.add_field({
			fieldname: "branch",
			label: __("Branch"),
			fieldtype: "Link",
			options: "Branch",
			change: () => this.refresh(),
		});
		this.warehouse = this.page.add_field({
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
			get_query: () => ({ filters: { company: this.company.get_value(), disabled: 0 } }),
			change: () => this.refresh(),
		});
		this.category = this.page.add_field({
			fieldname: "category",
			label: __("Costume Category"),
			fieldtype: "Data",
			change: () => this.refresh(),
		});
		this.rental_costume = this.page.add_field({
			fieldname: "rental_costume",
			label: __("Rental Costume"),
			fieldtype: "Link",
			options: "Rental Costume",
			get_query: () => ({ filters: { company: this.company.get_value() } }),
			change: () => this.refresh(),
		});
		this.customer = this.page.add_field({
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
			change: () => this.refresh(),
		});
		this.page.set_primary_action(__("Refresh"), () => this.refresh(), "refresh-cw");
		this.page.add_inner_button(__("Export Costumes"), () => this.export_costumes());
		this.page.add_inner_button(__("Print"), () => window.print());
	}

	render_shell() {
		$(this.page.main).html(`
			<style>
				.pfa-page { padding: 18px; background: #f8fafc; min-height: 100vh; }
				.pfa-header { display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:18px; }
				.pfa-header h1 { margin:0; font-size:26px; color:#111827; }
				.pfa-header p { color:#6b7280; margin:5px 0 0; }
				.pfa-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; }
				.pfa-card,.pfa-panel { background:white; border:1px solid #e5e7eb; border-radius:8px; padding:16px; }
				.pfa-card span,.pfa-card small { display:block; color:#6b7280; }
				.pfa-card b { display:block; margin-top:8px; font-size:21px; color:#111827; }
				.pfa-section { margin-top:20px; }
				.pfa-section h2 { font-size:18px; margin:0 0 10px; color:#111827; }
				.pfa-two { display:grid; grid-template-columns:repeat(auto-fit,minmax(340px,1fr)); gap:14px; }
				.pfa-chart { min-height:260px; }
				.pfa-table { width:100%; border-collapse:collapse; font-size:12px; }
				.pfa-table th,.pfa-table td { border-bottom:1px solid #eef0f2; padding:8px; text-align:right; white-space:nowrap; }
				.pfa-table th:first-child,.pfa-table td:first-child { text-align:left; }
				.pfa-table-wrap { overflow:auto; }
				.pfa-muted { color:#6b7280; font-size:12px; }
				.pfa-note { background:#fffbeb; border:1px solid #fde68a; padding:10px 14px; border-radius:6px; margin-top:14px; color:#78350f; }
			</style>
			<div class="pfa-page">
				<div class="pfa-header">
					<div>
						<h1>${__("Rental Financial Analytics")}</h1>
						<p>${__("Rental bookings, costume performance, security deposits, settlements, and unit utilization")}</p>
					</div>
					<div class="pfa-muted" data-updated></div>
				</div>
				<div data-loading class="pfa-note">${__("Loading rental analytics...")}</div>
				<div data-content></div>
			</div>
		`);
	}

	refresh() {
		const args = {
			from_date: this.from_date.get_value(),
			to_date: this.to_date.get_value(),
			company: this.company.get_value(),
			branch: this.branch.get_value(),
			warehouse: this.warehouse.get_value(),
			category: this.category.get_value(),
			rental_costume: this.rental_costume.get_value(),
			customer: this.customer.get_value(),
		};
		$(this.wrapper).find("[data-loading]").show();
		frappe.call({
			method: "cloting.clothing.page.product_financial_analytics.product_financial_analytics.get_dashboard_data",
			args,
		}).then((response) => {
			this.data = response.message;
			this.render();
		}).catch(() => {
			frappe.msgprint(__("Unable to load Rental Financial Analytics."));
		}).finally(() => $(this.wrapper).find("[data-loading]").hide());
	}

	render() {
		const d = this.data;
		$(this.wrapper).find("[data-updated]").text(__("Updated {0}", [d.updated_at]));
		$(this.wrapper).find("[data-content]").html(`
			<section class="pfa-grid">${[
				[__("Gross Rental Revenue"), format_currency(d.kpis.gross_rental_revenue, d.currency)],
				[__("Rental Discounts"), format_currency(d.kpis.rental_discounts, d.currency)],
				[__("Net Rental Revenue"), format_currency(d.kpis.net_rental_revenue, d.currency)],
				[__("Late Fees & Recoveries"), format_currency(d.kpis.total_recoveries, d.currency)],
				[__("Total Rental Income"), format_currency(d.kpis.total_rental_income, d.currency)],
				[__("Deposits Received"), format_currency(d.kpis.deposit_received, d.currency)],
				[__("Deposits Refunded"), format_currency(d.kpis.deposit_refunded, d.currency)],
				[__("Receivable Shortfall"), format_currency(d.kpis.receivable_shortfall, d.currency)],
				[__("Active Bookings"), Number(d.kpis.booking_count || 0).toLocaleString()],
				[__("Overdue Bookings"), Number(d.kpis.overdue_count || 0).toLocaleString()],
				[__("Utilization Days"), Number(d.kpis.utilization_days || 0).toLocaleString()],
				[__("Available Units"), Number(d.kpis.available_units || 0).toLocaleString()],
				[__("Rented / Reserved Units"), Number(d.kpis.rented_out_units || 0).toLocaleString()],
				[__("Fleet Asset Value"), format_currency(d.kpis.fleet_value, d.currency)],
			].map(([label, value]) => this.card(label, value)).join("")}</section>

			<section class="pfa-section">
				<h2>${__("Rental Revenue & Settlement Breakdown")}</h2>
				<div class="pfa-grid">${[
					[__("Gross Rental Amount"), format_currency(d.summary.gross_rental_revenue, d.currency)],
					[__("Tax Collected"), format_currency(d.summary.tax_amount, d.currency)],
					[__("Advance Received"), format_currency(d.summary.advance_received, d.currency)],
					[__("Deposits Expected"), format_currency(d.summary.deposit_expected, d.currency)],
					[__("Settlements Posted"), Number(d.summary.settlement_count || 0).toLocaleString()],
					[__("Late Fees"), format_currency(d.summary.late_fee, d.currency)],
					[__("Damage Deductions"), format_currency(d.summary.damage_deduction, d.currency)],
					[__("Missing Accessories"), format_currency(d.summary.missing_accessories_deduction, d.currency)],
					[__("Replacement Recovery"), format_currency(d.summary.replacement_recovery, d.currency)],
					[__("Open Maintenance Jobs"), Number(d.maintenance.open_jobs || 0).toLocaleString()],
					[__("Completed Maintenance"), Number(d.maintenance.completed_jobs || 0).toLocaleString()],
					[__("Units in Maintenance"), Number(d.unit_summary.maintenance_units || 0).toLocaleString()],
				].map(([label, value]) => this.card(label, value)).join("")}</div>
			</section>

			<section class="pfa-section pfa-two">
				<div class="pfa-panel"><h2>${__("Monthly Rental Revenue & Recoveries")}</h2><div class="pfa-chart" data-chart="monthly-revenue"></div></div>
				<div class="pfa-panel"><h2>${__("Top Costumes by Rental Revenue")}</h2><div class="pfa-chart" data-chart="top-revenue"></div></div>
				<div class="pfa-panel"><h2>${__("Top Costumes by Qty Rented")}</h2><div class="pfa-chart" data-chart="top-rented"></div></div>
				<div class="pfa-panel"><h2>${__("Costume Unit Status Breakdown")}</h2><div class="pfa-chart" data-chart="unit-status"></div></div>
			</section>

			<section class="pfa-section pfa-panel">
				<h2>${__("Costume Rental Performance")}</h2>
				<div class="pfa-table-wrap">${this.costume_table(d.costumes, d.currency)}</div>
			</section>

			<section class="pfa-section pfa-panel">
				<h2>${__("Idle Costumes (No Bookings in Period)")}</h2>
				<div class="pfa-table-wrap">${this.idle_costumes_table(d.idle_costumes, d.currency)}</div>
			</section>

			<section class="pfa-section pfa-two">
				<div class="pfa-panel"><h2>${__("Top Rental Customers")}</h2><div class="pfa-table-wrap">${this.simple_table(d.customers, ["label", "value"], d.currency)}</div></div>
				<div class="pfa-panel"><h2>${__("Rental Revenue by Category")}</h2><div class="pfa-table-wrap">${this.simple_table(d.categories, ["label", "value"], d.currency)}</div></div>
			</section>

			<section class="pfa-section pfa-panel"><h2>${__("Rental Data Definitions")}</h2><ul>${d.limitations.map((text) => `<li>${esc(text)}</li>`).join("")}</ul></section>
		`);
		$(this.wrapper).find("[data-costume-detail]").on("click", (event) => {
			event.preventDefault();
			this.show_costume_detail($(event.currentTarget).data("costume"));
		});
		this.render_charts();
	}

	card(label, value) {
		return `<div class="pfa-card"><span>${esc(label)}</span><b>${value}</b></div>`;
	}

	costume_table(rows, currency) {
		if (!rows.length) return `<div class="pfa-muted">${__("No rental bookings found for the selected filters.")}</div>`;
		const headers = [
			__("Costume"),
			__("Category"),
			__("Bookings"),
			__("Qty Rented"),
			__("Rental Revenue"),
			__("Avg Rate"),
			__("Deposits"),
			__("Total Units"),
			__("Available"),
			__("Fleet Value"),
		];
		return `<table class="pfa-table"><thead><tr>${headers.map((header) => `<th>${header}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `
			<tr>
				<td><a href="#" data-costume-detail data-costume="${esc(row.rental_costume)}">${esc(row.costume_code || row.rental_costume)}</a><br><span class="pfa-muted">${esc(row.costume_name || "")}</span></td>
				<td>${esc(row.category || "")}</td>
				<td>${Number(row.bookings_count || 0).toLocaleString()}</td>
				<td>${Number(row.qty_rented || 0).toLocaleString()}</td>
				<td>${format_currency(row.rental_revenue, currency)}</td>
				<td>${format_currency(row.avg_rental_rate, currency)}</td>
				<td>${format_currency(row.deposit_amount, currency)}</td>
				<td>${Number(row.total_units || 0).toLocaleString()}</td>
				<td>${Number(row.available_units || 0).toLocaleString()}</td>
				<td>${format_currency(row.fleet_value, currency)}</td>
			</tr>`).join("")}</tbody></table>`;
	}

	idle_costumes_table(rows, currency) {
		if (!rows.length) return `<div class="pfa-muted">${__("All active costumes had bookings in the selected period.")}</div>`;
		return `<table class="pfa-table"><thead><tr><th>${__("Costume")}</th><th>${__("Category")}</th><th>${__("Default Rate")}</th></tr></thead><tbody>${rows.map((row) => `
			<tr>
				<td><a href="#" data-costume-detail data-costume="${esc(row.rental_costume)}">${esc(row.costume_code || row.rental_costume)}</a><br><span class="pfa-muted">${esc(row.costume_name || "")}</span></td>
				<td>${esc(row.category || "")}</td>
				<td>${format_currency(row.default_rental_rate, currency)}</td>
			</tr>`).join("")}</tbody></table>`;
	}

	export_costumes() {
		const rows = this.data && this.data.costumes;
		if (!rows || !rows.length) {
			frappe.msgprint(__("There are no costume rows to export."));
			return;
		}
		const headers = [
			"Rental Costume",
			"Costume Code",
			"Costume Name",
			"Category",
			"Bookings",
			"Qty Rented",
			"Rental Revenue",
			"Avg Rate",
			"Deposits",
			"Total Units",
			"Available Units",
			"Fleet Value",
		];
		const values = rows.map((row) => [
			row.rental_costume,
			row.costume_code,
			row.costume_name,
			row.category,
			row.bookings_count,
			row.qty_rented,
			row.rental_revenue,
			row.avg_rental_rate,
			row.deposit_amount,
			row.total_units,
			row.available_units,
			row.fleet_value,
		]);
		const csv = [headers, ...values]
			.map((line) => line.map((value) => `"${String(value == null ? "" : value).replace(/"/g, '""')}"`).join(","))
			.join("\n");
		const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
		const link = document.createElement("a");
		link.href = URL.createObjectURL(blob);
		link.download = "rental-costume-performance.csv";
		link.click();
		URL.revokeObjectURL(link.href);
	}

	show_costume_detail(rental_costume) {
		const dialog = new frappe.ui.Dialog({
			title: __("Rental Costume Analysis: {0}", [rental_costume]),
			size: "extra-large",
			fields: [{ fieldname: "body", fieldtype: "HTML" }],
		});
		dialog.fields_dict.body.$wrapper.html(__("Loading costume analysis..."));
		dialog.show();
		frappe.call({
			method: "cloting.clothing.page.product_financial_analytics.product_financial_analytics.get_product_detail",
			args: {
				item_code: rental_costume,
				from_date: this.from_date.get_value(),
				to_date: this.to_date.get_value(),
				company: this.company.get_value(),
			},
		}).then((response) => {
			const d = response.message;
			const c = d.costume;
			dialog.fields_dict.body.$wrapper.html(`
				<div class="pfa-grid">
					${this.card(__("Costume Code"), esc(c.costume_code || c.name))}
					${this.card(__("Name"), esc(c.costume_name))}
					${this.card(__("Category"), esc(c.category || __("Uncategorized")))}
					${this.card(__("Default Rental Rate"), format_currency(c.default_rental_rate, this.data.currency))}
					${this.card(__("Default Deposit"), format_currency(c.default_deposit, this.data.currency))}
					${this.card(__("Replacement Value"), format_currency(c.replacement_value, this.data.currency))}
				</div>
				<h4 style="margin-top:16px;">${__("Costume Units")}</h4>
				${this.units_table(d.units, this.data.currency)}
				<h4 style="margin-top:16px;">${__("Rental Booking History")}</h4>
				${this.bookings_table(d.bookings, this.data.currency)}
				<h4 style="margin-top:16px;">${__("Maintenance History")}</h4>
				${this.maintenance_table(d.maintenance)}
			`);
		}).catch(() => {
			dialog.fields_dict.body.$wrapper.html(`<div class="pfa-note">${__("Unable to load costume analysis.")}</div>`);
		});
	}

	units_table(rows, currency) {
		if (!rows.length) return `<div class="pfa-muted">${__("No units registered for this costume.")}</div>`;
		return `<table class="pfa-table"><thead><tr><th>${__("Unit")}</th><th>${__("Warehouse")}</th><th>${__("Status")}</th><th>${__("Condition")}</th><th>${__("Purchase Value")}</th><th>${__("Current Booking")}</th></tr></thead><tbody>${rows.map((row) => `
			<tr>
				<td>${esc(row.unit_code)}</td>
				<td>${esc(row.warehouse || "")}</td>
				<td>${esc(row.operational_status)}</td>
				<td>${esc(row.condition || "")}</td>
				<td>${format_currency(row.purchase_value, currency)}</td>
				<td>${esc(row.current_booking || "")}</td>
			</tr>`).join("")}</tbody></table>`;
	}

	bookings_table(rows, currency) {
		if (!rows.length) return `<div class="pfa-muted">${__("No rental bookings for the selected period.")}</div>`;
		return `<table class="pfa-table"><thead><tr><th>${__("Booking")}</th><th>${__("Pickup")}</th><th>${__("Return")}</th><th>${__("Customer")}</th><th>${__("Status")}</th><th>${__("Qty")}</th><th>${__("Amount")}</th></tr></thead><tbody>${rows.map((row) => `
			<tr>
				<td>${esc(row.name)}</td>
				<td>${esc(row.pickup_date)}</td>
				<td>${esc(row.return_date)}</td>
				<td>${esc(row.customer_name || row.customer)}</td>
				<td>${esc(row.booking_status)}</td>
				<td>${Number(row.qty || 0).toLocaleString()}</td>
				<td>${format_currency(row.amount, currency)}</td>
			</tr>`).join("")}</tbody></table>`;
	}

	maintenance_table(rows) {
		if (!rows.length) return `<div class="pfa-muted">${__("No maintenance records found.")}</div>`;
		return `<table class="pfa-table"><thead><tr><th>${__("Job")}</th><th>${__("Unit")}</th><th>${__("Type")}</th><th>${__("Status")}</th><th>${__("Remarks")}</th></tr></thead><tbody>${rows.map((row) => `
			<tr>
				<td>${esc(row.name)}</td>
				<td>${esc(row.rental_costume_unit)}</td>
				<td>${esc(row.job_type)}</td>
				<td>${esc(row.job_status)}</td>
				<td>${esc(row.remarks || "")}</td>
			</tr>`).join("")}</tbody></table>`;
	}

	simple_table(rows, keys, currency) {
		if (!rows.length) return `<div class="pfa-muted">${__("No data for the selected filters.")}</div>`;
		return `<table class="pfa-table"><thead><tr><th>${__("Name")}</th><th>${__("Amount")}</th></tr></thead><tbody>${rows.map((row) => `<tr><td>${esc(row[keys[0]] || "")}</td><td>${format_currency(row[keys[1]], currency)}</td></tr>`).join("")}</tbody></table>`;
	}

	render_charts() {
		this.charts.forEach((chart) => chart && chart.destroy && chart.destroy());
		this.charts = [];
		const charts = this.data.charts;
		const defs = {
			"monthly-revenue": {
				rows: charts.monthly_revenue,
				datasets: ["rental_revenue", "recoveries"],
				names: [__("Rental Revenue"), __("Recoveries")],
			},
			"top-revenue": {
				rows: charts.top_revenue,
				datasets: ["value"],
				names: [__("Rental Revenue")],
			},
			"top-rented": {
				rows: charts.top_rented,
				datasets: ["value"],
				names: [__("Qty Rented")],
			},
			"unit-status": {
				rows: charts.unit_status,
				datasets: ["value"],
				names: [__("Units")],
			},
		};
		$(this.wrapper).find("[data-chart]").each((_, node) => {
			const definition = defs[$(node).data("chart")];
			if (!definition || !definition.rows.length) {
				$(node).html(`<div class="pfa-muted">${__("No data for this period.")}</div>`);
				return;
			}
			const datasets = definition.datasets.map((key, index) => ({
				name: definition.names[index],
				values: definition.rows.map((row) => Number(row[key] || 0)),
			}));
			this.charts.push(new frappe.Chart(node, {
				data: { labels: definition.rows.map((row) => row.label), datasets },
				type: "bar",
				height: 240,
				colors: ["#111827", "#b8a06a"],
				axisOptions: { xIsSeries: true },
			}));
		});
	}
}

function format_currency(value, currency) {
	return frappe.format(value || 0, { fieldtype: "Currency", options: currency });
}

function esc(value) {
	return frappe.utils.escape_html(String(value == null ? "" : value));
}
