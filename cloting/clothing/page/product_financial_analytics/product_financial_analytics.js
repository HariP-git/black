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
				.rfa-wrap { padding: 16px 20px 32px; background: #f8fafc; min-height: 100vh; }
				.rfa-topbar { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:16px; }
				.rfa-subtitle { color:#64748b; font-size:13px; margin:0; }
				.rfa-status { display:flex; align-items:center; gap:10px; font-size:12px; color:#64748b; }
				.rfa-loading { display:none; padding:4px 10px; border-radius:999px; background:#fef3c7; color:#92400e; font-weight:500; }

				.rfa-heroes { display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:14px; margin-bottom:20px; }
				.rfa-hero { background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid var(--accent, #0f172a); border-radius:10px; padding:16px 18px; box-shadow:0 1px 2px rgba(15,23,42,0.04); }
				.rfa-hero-label { font-size:12px; font-weight:600; text-transform:uppercase; letter-spacing:0.04em; color:#64748b; }
				.rfa-hero-val { font-size:24px; font-weight:700; color:#0f172a; margin:6px 0 4px; line-height:1.2; }
				.rfa-hero-sub { font-size:12px; color:#64748b; }

				.rfa-grid-2 { display:grid; grid-template-columns:repeat(auto-fit,minmax(360px,1fr)); gap:16px; margin-bottom:20px; }
				.rfa-panel { background:#ffffff; border:1px solid #e2e8f0; border-radius:10px; padding:18px 20px; box-shadow:0 1px 2px rgba(15,23,42,0.04); }
				.rfa-panel-head { display:flex; justify-content:space-between; align-items:baseline; margin-bottom:12px; }
				.rfa-panel-head h3 { margin:0; font-size:15px; font-weight:600; color:#0f172a; }
				.rfa-panel-head span { font-size:12px; color:#94a3b8; }

				.rfa-kv-list { display:flex; flex-direction:column; }
				.rfa-kv { display:flex; justify-content:space-between; align-items:center; padding:9px 4px; border-bottom:1px solid #f1f5f9; font-size:13px; }
				.rfa-kv:last-child { border-bottom:none; }
				.rfa-kv-k { color:#475569; }
				.rfa-kv-v { font-weight:600; color:#0f172a; font-variant-numeric:tabular-nums; }
				.rfa-kv-v.is-accent { color:#b45309; }
				.rfa-kv-v.is-good { color:#0f766e; }

				.rfa-chart { min-height:240px; }
				.rfa-section { margin-bottom:20px; }

				.rfa-table-wrap { overflow-x:auto; }
				.rfa-table { width:100%; border-collapse:collapse; font-size:12.5px; }
				.rfa-table th { background:#f8fafc; color:#475569; font-weight:600; font-size:11.5px; text-transform:uppercase; letter-spacing:0.03em; padding:10px 10px; border-bottom:1px solid #e2e8f0; text-align:right; white-space:nowrap; }
				.rfa-table td { padding:10px 10px; border-bottom:1px solid #f1f5f9; text-align:right; color:#1e293b; white-space:nowrap; font-variant-numeric:tabular-nums; }
				.rfa-table th:first-child,.rfa-table td:first-child { text-align:left; }
				.rfa-table tbody tr:hover { background:#f8fafc; }
				.rfa-link { font-weight:600; color:#0f172a; text-decoration:none; }
				.rfa-link:hover { text-decoration:underline; color:#0369a1; }
				.rfa-muted { color:#64748b; font-size:12px; }
				.rfa-badge { display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:600; }
				.rfa-badge-green { background:#dcfce7; color:#166534; }
				.rfa-badge-gray { background:#f1f5f9; color:#475569; }

				.rfa-defs { background:transparent; border:1px dashed #cbd5e1; border-radius:8px; padding:12px 16px; color:#64748b; font-size:12px; }
				.rfa-defs summary { cursor:pointer; font-weight:600; color:#475569; }
				.rfa-defs ul { margin:8px 0 0; padding-left:18px; }
				.rfa-defs li { margin-bottom:4px; }
			</style>
			<div class="rfa-wrap">
				<div class="rfa-topbar">
					<p class="rfa-subtitle">${__("Rental bookings, costume performance, deposits, settlements, and unit utilization")}</p>
					<div class="rfa-status">
						<span class="rfa-loading" data-loading>${__("Refreshing...")}</span>
						<span data-updated></span>
					</div>
				</div>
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
		const k = d.kpis;
		const s = d.summary;
		const c = d.currency;

		$(this.wrapper).find("[data-updated]").text(__("Updated {0}", [d.updated_at]));
		$(this.wrapper).find("[data-content]").html(`
			<section class="rfa-heroes">
				${this.hero_card(
					__("Net Rental Revenue"),
					format_currency(k.net_rental_revenue, c),
					__("Gross {0} · Discounts {1}", [format_currency(k.gross_rental_revenue, c), format_currency(k.rental_discounts, c)]),
					"#0f172a"
				)}
				${this.hero_card(
					__("Total Rental Income"),
					format_currency(k.total_rental_income, c),
					__("Includes {0} late & damage recoveries", [format_currency(k.total_recoveries, c)]),
					"#0f766e"
				)}
				${this.hero_card(
					__("Active Bookings"),
					Number(k.booking_count || 0).toLocaleString(),
					__("{0} utilization days · {1} overdue", [Number(k.utilization_days || 0).toLocaleString(), Number(k.overdue_count || 0).toLocaleString()]),
					"#b45309"
				)}
				${this.hero_card(
					__("Fleet Readiness"),
					__("{0} Available", [Number(k.available_units || 0).toLocaleString()]),
					__("{0} rented/reserved · Asset {1}", [Number(k.rented_out_units || 0).toLocaleString(), format_currency(k.fleet_value, c)]),
					"#1d4ed8"
				)}
			</section>

			<section class="rfa-grid-2">
				<div class="rfa-panel">
					<div class="rfa-panel-head">
						<h3>${__("Bookings & Security Deposits")}</h3>
						<span>${__("Selected period")}</span>
					</div>
					<div class="rfa-kv-list">
						${this.kv_row(__("Gross Rental Amount"), format_currency(s.gross_rental_revenue, c))}
						${this.kv_row(__("Tax Collected"), format_currency(s.tax_amount, c))}
						${this.kv_row(__("Advance Received"), format_currency(s.advance_received, c), "is-good")}
						${this.kv_row(__("Deposits Expected"), format_currency(s.deposit_expected, c))}
						${this.kv_row(__("Deposits Received"), format_currency(k.deposit_received, c))}
						${this.kv_row(__("Deposits Refunded"), format_currency(k.deposit_refunded, c))}
						${this.kv_row(__("Receivable Shortfall"), format_currency(k.receivable_shortfall, c), k.receivable_shortfall > 0 ? "is-accent" : "")}
					</div>
				</div>
				<div class="rfa-panel">
					<div class="rfa-panel-head">
						<h3>${__("Settlements & Maintenance")}</h3>
						<span>${__("Recoveries & unit care")}</span>
					</div>
					<div class="rfa-kv-list">
						${this.kv_row(__("Settlements Posted"), Number(s.settlement_count || 0).toLocaleString())}
						${this.kv_row(__("Late Fees"), format_currency(s.late_fee, c))}
						${this.kv_row(__("Damage Deductions"), format_currency(s.damage_deduction, c))}
						${this.kv_row(__("Missing Accessories"), format_currency(s.missing_accessories_deduction, c))}
						${this.kv_row(__("Replacement Recovery"), format_currency(s.replacement_recovery, c))}
						${this.kv_row(__("Open Maintenance Jobs"), Number(d.maintenance.open_jobs || 0).toLocaleString(), d.maintenance.open_jobs > 0 ? "is-accent" : "")}
						${this.kv_row(__("Completed Maintenance / Units in Care"), `${Number(d.maintenance.completed_jobs || 0).toLocaleString()} / ${Number(d.unit_summary.maintenance_units || 0).toLocaleString()}`)}
					</div>
				</div>
			</section>

			<section class="rfa-grid-2">
				<div class="rfa-panel">
					<div class="rfa-panel-head"><h3>${__("Monthly Rental Revenue & Recoveries")}</h3></div>
					<div class="rfa-chart" data-chart="monthly-revenue"></div>
				</div>
				<div class="rfa-panel">
					<div class="rfa-panel-head"><h3>${__("Costume Unit Status Breakdown")}</h3></div>
					<div class="rfa-chart" data-chart="unit-status"></div>
				</div>
				<div class="rfa-panel">
					<div class="rfa-panel-head"><h3>${__("Top Costumes by Rental Revenue")}</h3></div>
					<div class="rfa-chart" data-chart="top-revenue"></div>
				</div>
				<div class="rfa-panel">
					<div class="rfa-panel-head"><h3>${__("Top Costumes by Qty Rented")}</h3></div>
					<div class="rfa-chart" data-chart="top-rented"></div>
				</div>
			</section>

			<section class="rfa-panel rfa-section">
				<div class="rfa-panel-head">
					<h3>${__("Costume Rental Performance")}</h3>
					<span>${__("Click a costume for unit & booking history")}</span>
				</div>
				<div class="rfa-table-wrap">${this.costume_table(d.costumes, c)}</div>
			</section>

			<section class="rfa-grid-2">
				<div class="rfa-panel">
					<div class="rfa-panel-head"><h3>${__("Top Rental Customers")}</h3></div>
					<div class="rfa-table-wrap">${this.simple_table(d.customers, ["label", "value"], c)}</div>
				</div>
				<div class="rfa-panel">
					<div class="rfa-panel-head"><h3>${__("Rental Revenue by Category")}</h3></div>
					<div class="rfa-table-wrap">${this.simple_table(d.categories, ["label", "value"], c)}</div>
				</div>
			</section>

			<section class="rfa-panel rfa-section">
				<div class="rfa-panel-head">
					<h3>${__("Idle Costumes (No Bookings in Period)")}</h3>
					<span>${__("{0} costumes", [d.idle_costumes.length])}</span>
				</div>
				<div class="rfa-table-wrap">${this.idle_costumes_table(d.idle_costumes, c)}</div>
			</section>

			<details class="rfa-defs">
				<summary>${__("Rental Data Definitions & Scope")}</summary>
				<ul>${d.limitations.map((text) => `<li>${esc(text)}</li>`).join("")}</ul>
			</details>
		`);

		$(this.wrapper).find("[data-costume-detail]").on("click", (event) => {
			event.preventDefault();
			this.show_costume_detail($(event.currentTarget).data("costume"));
		});
		this.render_charts();
	}

	hero_card(label, value, sub, accent) {
		return `
			<div class="rfa-hero" style="--accent:${accent};">
				<div class="rfa-hero-label">${esc(label)}</div>
				<div class="rfa-hero-val">${value}</div>
				<div class="rfa-hero-sub">${sub}</div>
			</div>
		`;
	}

	kv_row(label, value, cls = "") {
		return `
			<div class="rfa-kv">
				<span class="rfa-kv-k">${esc(label)}</span>
				<span class="rfa-kv-v ${cls}">${value}</span>
			</div>
		`;
	}

	costume_table(rows, currency) {
		if (!rows.length) return `<div class="rfa-muted">${__("No rental bookings found for the selected filters.")}</div>`;
		const headers = [
			__("Costume"),
			__("Category"),
			__("Bookings"),
			__("Qty Rented"),
			__("Rental Revenue"),
			__("Avg Rate"),
			__("Deposits"),
			__("Units (Avail / Total)"),
			__("Fleet Value"),
		];
		return `<table class="rfa-table"><thead><tr>${headers.map((header) => `<th>${header}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => {
			const avail = Number(row.available_units || 0);
			const total = Number(row.total_units || 0);
			const badge_cls = avail > 0 ? "rfa-badge-green" : "rfa-badge-gray";
			return `
			<tr>
				<td><a href="#" class="rfa-link" data-costume-detail data-costume="${esc(row.rental_costume)}">${esc(row.costume_code || row.rental_costume)}</a><br><span class="rfa-muted">${esc(row.costume_name || "")}</span></td>
				<td>${esc(row.category || "")}</td>
				<td>${Number(row.bookings_count || 0).toLocaleString()}</td>
				<td>${Number(row.qty_rented || 0).toLocaleString()}</td>
				<td><strong>${format_currency(row.rental_revenue, currency)}</strong></td>
				<td>${format_currency(row.avg_rental_rate, currency)}</td>
				<td>${format_currency(row.deposit_amount, currency)}</td>
				<td><span class="rfa-badge ${badge_cls}">${avail} / ${total}</span></td>
				<td>${format_currency(row.fleet_value, currency)}</td>
			</tr>`;
		}).join("")}</tbody></table>`;
	}

	idle_costumes_table(rows, currency) {
		if (!rows.length) return `<div class="rfa-muted">${__("All active costumes had bookings in the selected period.")}</div>`;
		return `<table class="rfa-table"><thead><tr><th>${__("Costume")}</th><th>${__("Category")}</th><th>${__("Default Rate")}</th></tr></thead><tbody>${rows.map((row) => `
			<tr>
				<td><a href="#" class="rfa-link" data-costume-detail data-costume="${esc(row.rental_costume)}">${esc(row.costume_code || row.rental_costume)}</a><br><span class="rfa-muted">${esc(row.costume_name || "")}</span></td>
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
				<div class="rfa-heroes" style="margin-bottom:16px;">
					${this.hero_card(__("Costume"), esc(c.costume_code || c.name), esc(c.costume_name), "#0f172a")}
					${this.hero_card(__("Category"), esc(c.category || __("Uncategorized")), c.is_bundle ? __("Bundle") : __("Single"), "#0f766e")}
					${this.hero_card(__("Default Rate"), format_currency(c.default_rental_rate, this.data.currency), __("Deposit {0}", [format_currency(c.default_deposit, this.data.currency)]), "#b45309")}
					${this.hero_card(__("Replacement Value"), format_currency(c.replacement_value, this.data.currency), __("{0} units registered", [d.units.length]), "#1d4ed8")}
				</div>
				<h4 style="margin:14px 0 8px;">${__("Costume Units")}</h4>
				${this.units_table(d.units, this.data.currency)}
				<h4 style="margin:14px 0 8px;">${__("Rental Booking History")}</h4>
				${this.bookings_table(d.bookings, this.data.currency)}
				<h4 style="margin:14px 0 8px;">${__("Maintenance History")}</h4>
				${this.maintenance_table(d.maintenance)}
			`);
		}).catch(() => {
			dialog.fields_dict.body.$wrapper.html(`<div class="rfa-muted">${__("Unable to load costume analysis.")}</div>`);
		});
	}

	units_table(rows, currency) {
		if (!rows.length) return `<div class="rfa-muted">${__("No units registered for this costume.")}</div>`;
		return `<table class="rfa-table"><thead><tr><th>${__("Unit")}</th><th>${__("Warehouse")}</th><th>${__("Status")}</th><th>${__("Condition")}</th><th>${__("Purchase Value")}</th><th>${__("Current Booking")}</th></tr></thead><tbody>${rows.map((row) => `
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
		if (!rows.length) return `<div class="rfa-muted">${__("No rental bookings for the selected period.")}</div>`;
		return `<table class="rfa-table"><thead><tr><th>${__("Booking")}</th><th>${__("Pickup")}</th><th>${__("Return")}</th><th>${__("Customer")}</th><th>${__("Status")}</th><th>${__("Qty")}</th><th>${__("Amount")}</th></tr></thead><tbody>${rows.map((row) => `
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
		if (!rows.length) return `<div class="rfa-muted">${__("No maintenance records found.")}</div>`;
		return `<table class="rfa-table"><thead><tr><th>${__("Job")}</th><th>${__("Unit")}</th><th>${__("Type")}</th><th>${__("Status")}</th><th>${__("Remarks")}</th></tr></thead><tbody>${rows.map((row) => `
			<tr>
				<td>${esc(row.name)}</td>
				<td>${esc(row.rental_costume_unit)}</td>
				<td>${esc(row.job_type)}</td>
				<td>${esc(row.job_status)}</td>
				<td>${esc(row.remarks || "")}</td>
			</tr>`).join("")}</tbody></table>`;
	}

	simple_table(rows, keys, currency) {
		if (!rows.length) return `<div class="rfa-muted">${__("No data for the selected filters.")}</div>`;
		return `<table class="rfa-table"><thead><tr><th>${__("Name")}</th><th>${__("Amount")}</th></tr></thead><tbody>${rows.map((row) => `<tr><td>${esc(row[keys[0]] || "")}</td><td>${format_currency(row[keys[1]], currency)}</td></tr>`).join("")}</tbody></table>`;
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
				type: "bar",
				colors: ["#0f172a", "#d97706"],
			},
			"top-revenue": {
				rows: charts.top_revenue,
				datasets: ["value"],
				names: [__("Rental Revenue")],
				type: "bar",
				colors: ["#0f766e"],
			},
			"top-rented": {
				rows: charts.top_rented,
				datasets: ["value"],
				names: [__("Qty Rented")],
				type: "bar",
				colors: ["#1d4ed8"],
			},
			"unit-status": {
				rows: charts.unit_status,
				datasets: ["value"],
				names: [__("Units")],
				type: "donut",
				colors: ["#0f766e", "#1d4ed8", "#d97706", "#64748b", "#dc2626"],
			},
		};
		$(this.wrapper).find("[data-chart]").each((_, node) => {
			const definition = defs[$(node).data("chart")];
			if (!definition || !definition.rows.length) {
				$(node).html(`<div class="rfa-muted">${__("No data for this period.")}</div>`);
				return;
			}
			const datasets = definition.datasets.map((key, index) => ({
				name: definition.names[index],
				values: definition.rows.map((row) => Number(row[key] || 0)),
			}));
			this.charts.push(new frappe.Chart(node, {
				data: { labels: definition.rows.map((row) => row.label), datasets },
				type: definition.type,
				height: 240,
				colors: definition.colors,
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
