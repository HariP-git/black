import json
import frappe


HERO_HTML = """
<div class="rh-wrap">
  <div class="rh-hero">
    <div class="rh-hero-bg"></div>
    <div class="rh-hero-content">
      <div class="rh-badge">Costume Rental Command Center</div>
      <h1 class="rh-title">Welcome to Rental Operations</h1>
      <p class="rh-subtitle">
        Manage enquiries, confirm bookings, track physical costume units, and monitor returns &amp; settlements in one place.
      </p>
      <div class="rh-actions">
        <button class="rh-btn rh-btn-primary" data-action="new-enquiry">
          <span class="rh-btn-icon">+</span> New Rental Enquiry
        </button>
        <button class="rh-btn rh-btn-accent" data-action="new-booking">
          <span class="rh-btn-icon">+</span> New Rental Booking
        </button>
        <button class="rh-btn rh-btn-ghost" data-action="list-enquiry">
          View Enquiries
        </button>
        <button class="rh-btn rh-btn-ghost" data-action="list-booking">
          View Bookings
        </button>
        <button class="rh-btn rh-btn-ghost" data-action="booking-report">
          Booking Report &amp; Charts
        </button>
      </div>
    </div>
  </div>

  <div class="rh-stats">
    <div class="rh-stat-card" data-route="List/Rental Booking">
      <div class="rh-stat-label">Total Bookings</div>
      <div class="rh-stat-value" data-stat="bookings">—</div>
      <div class="rh-stat-hint">All active &amp; closed bookings</div>
    </div>
    <div class="rh-stat-card" data-route="List/Rental Enquiry">
      <div class="rh-stat-label">Open Enquiries</div>
      <div class="rh-stat-value" data-stat="enquiries">—</div>
      <div class="rh-stat-hint">Customer requests</div>
    </div>
    <div class="rh-stat-card rh-stat-green" data-route="List/Rental Costume Unit">
      <div class="rh-stat-label">Available Units</div>
      <div class="rh-stat-value" data-stat="available_units">—</div>
      <div class="rh-stat-hint">Ready on rack for rent</div>
    </div>
    <div class="rh-stat-card rh-stat-blue" data-route="List/Rental Booking">
      <div class="rh-stat-label">Currently Rented Out</div>
      <div class="rh-stat-value" data-stat="rented_out">—</div>
      <div class="rh-stat-hint">With customers right now</div>
    </div>
  </div>

  <div class="rh-flow-card">
    <div class="rh-flow-header">
      <span class="rh-flow-title">Rental Lifecycle</span>
      <span class="rh-flow-sub">Click any stage to open</span>
    </div>
    <div class="rh-flow-steps">
      <div class="rh-step" data-route="List/Rental Enquiry">
        <div class="rh-step-num">1</div>
        <div class="rh-step-name">Enquiry</div>
        <div class="rh-step-desc">Capture customer dates</div>
      </div>
      <div class="rh-arrow">→</div>
      <div class="rh-step" data-route="List/Rental Booking">
        <div class="rh-step-num">2</div>
        <div class="rh-step-name">Booking</div>
        <div class="rh-step-desc">Hold &amp; collect payment</div>
      </div>
      <div class="rh-arrow">→</div>
      <div class="rh-step" data-route="List/Rental Handover">
        <div class="rh-step-num">3</div>
        <div class="rh-step-name">Handover</div>
        <div class="rh-step-desc">Dispatch units</div>
      </div>
      <div class="rh-arrow">→</div>
      <div class="rh-step" data-route="List/Rental Return">
        <div class="rh-step-num">4</div>
        <div class="rh-step-name">Return</div>
        <div class="rh-step-desc">Receive back at shop</div>
      </div>
      <div class="rh-arrow">→</div>
      <div class="rh-step" data-route="List/Rental Inspection">
        <div class="rh-step-num">5</div>
        <div class="rh-step-name">Inspection</div>
        <div class="rh-step-desc">Check condition</div>
      </div>
      <div class="rh-arrow">→</div>
      <div class="rh-step" data-route="List/Rental Settlement">
        <div class="rh-step-num">6</div>
        <div class="rh-step-name">Settlement</div>
        <div class="rh-step-desc">Refund deposit &amp; close</div>
      </div>
    </div>
  </div>
</div>
"""

HERO_STYLE = """
.rh-wrap {
  font-family: inherit;
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 4px 0 8px;
}
.rh-hero {
  position: relative;
  overflow: hidden;
  border-radius: 16px;
  padding: 28px 32px;
  background: linear-gradient(135deg, #1e1b4b 0%, #312e81 48%, #0f766e 100%);
  color: #ffffff;
  box-shadow: 0 10px 30px rgba(30, 27, 75, 0.18);
}
.rh-hero-bg {
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 85% 20%, rgba(45, 212, 191, 0.28), transparent 45%),
              radial-gradient(circle at 15% 80%, rgba(129, 140, 248, 0.25), transparent 45%);
  pointer-events: none;
}
.rh-hero-content {
  position: relative;
  z-index: 1;
}
.rh-badge {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.15);
  border: 1px solid rgba(255, 255, 255, 0.22);
  margin-bottom: 10px;
}
.rh-title {
  margin: 0 0 6px;
  font-size: 24px;
  font-weight: 700;
  color: #ffffff;
}
.rh-subtitle {
  margin: 0 0 20px;
  max-width: 680px;
  font-size: 14px;
  line-height: 1.5;
  color: rgba(255, 255, 255, 0.85);
}
.rh-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.rh-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 9px 16px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 600;
  border: none;
  cursor: pointer;
  transition: transform 0.15s ease, box-shadow 0.15s ease, background 0.15s ease;
}
.rh-btn:hover {
  transform: translateY(-1px);
}
.rh-btn-primary {
  background: #ffffff;
  color: #1e1b4b;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.18);
}
.rh-btn-accent {
  background: #14b8a6;
  color: #ffffff;
  box-shadow: 0 4px 14px rgba(20, 184, 166, 0.35);
}
.rh-btn-ghost {
  background: rgba(255, 255, 255, 0.14);
  color: #ffffff;
  border: 1px solid rgba(255, 255, 255, 0.25);
}
.rh-btn-ghost:hover {
  background: rgba(255, 255, 255, 0.22);
}
.rh-btn-icon {
  font-size: 16px;
  line-height: 1;
}
.rh-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 14px;
}
.rh-stat-card {
  background: var(--card-bg, #ffffff);
  border: 1px solid var(--border-color, #e5e7eb);
  border-radius: 12px;
  padding: 16px 18px;
  cursor: pointer;
  transition: transform 0.15s ease, border-color 0.15s ease;
}
.rh-stat-card:hover {
  transform: translateY(-2px);
  border-color: #6366f1;
}
.rh-stat-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted, #6b7280);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.rh-stat-value {
  font-size: 26px;
  font-weight: 700;
  margin: 6px 0 2px;
  color: var(--text-color, #111827);
}
.rh-stat-green .rh-stat-value { color: #059669; }
.rh-stat-blue .rh-stat-value { color: #2563eb; }
.rh-stat-hint {
  font-size: 12px;
  color: var(--text-muted, #6b7280);
}
.rh-flow-card {
  background: var(--card-bg, #ffffff);
  border: 1px solid var(--border-color, #e5e7eb);
  border-radius: 12px;
  padding: 16px 18px;
}
.rh-flow-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.rh-flow-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color, #111827);
}
.rh-flow-sub {
  font-size: 12px;
  color: var(--text-muted, #6b7280);
}
.rh-flow-steps {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.rh-step {
  flex: 1 1 120px;
  background: var(--subtle-fg, #f9fafb);
  border: 1px solid var(--border-color, #e5e7eb);
  border-radius: 10px;
  padding: 10px 12px;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}
.rh-step:hover {
  border-color: #6366f1;
}
.rh-step-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 999px;
  background: #312e81;
  color: #ffffff;
  font-size: 11px;
  font-weight: 700;
  margin-bottom: 4px;
}
.rh-step-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-color, #111827);
}
.rh-step-desc {
  font-size: 11px;
  color: var(--text-muted, #6b7280);
}
.rh-arrow {
  color: var(--text-muted, #9ca3af);
  font-weight: 700;
  font-size: 14px;
}
"""

HERO_SCRIPT = """
const actionMap = {
  "new-enquiry": () => frappe.new_doc("Rental Enquiry"),
  "new-booking": () => frappe.new_doc("Rental Booking"),
  "list-enquiry": () => frappe.set_route("List", "Rental Enquiry"),
  "list-booking": () => frappe.set_route("List", "Rental Booking"),
  "booking-report": () => frappe.set_route("query-report", "Rental Booking Report"),
};

root_element.querySelectorAll("[data-action]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const fn = actionMap[btn.getAttribute("data-action")];
    if (fn) fn();
  });
});

root_element.querySelectorAll("[data-route]").forEach((el) => {
  el.addEventListener("click", () => {
    const parts = el.getAttribute("data-route").split("/");
    frappe.set_route(...parts);
  });
});

const setStat = (key, value) => {
  const el = root_element.querySelector(`[data-stat="${key}"]`);
  if (el) el.textContent = value;
};

frappe.db.count("Rental Booking", { docstatus: ["<", 2] }).then((c) => setStat("bookings", c));
frappe.db.count("Rental Enquiry", { docstatus: ["<", 2] }).then((c) => setStat("enquiries", c));
frappe.db.count("Rental Costume Unit", { operational_status: "Available" }).then((c) => setStat("available_units", c));
frappe.db.count("Rental Booking", { docstatus: 1, booking_status: "Rented Out" }).then((c) => setStat("rented_out", c));
"""


def setup_rental_home():
	block_name = "Rental Home Hero"
	if frappe.db.exists("Custom HTML Block", block_name):
		block = frappe.get_doc("Custom HTML Block", block_name)
	else:
		block = frappe.new_doc("Custom HTML Block")
		block.name = block_name
	block.private = 0
	block.html = HERO_HTML.strip()
	block.style = HERO_STYLE.strip()
	block.script = HERO_SCRIPT.strip()
	block.save(ignore_permissions=True)

	ws = frappe.get_doc("Workspace", "Rental")
	ws.title = "Rental"
	ws.type = "Workspace"
	ws.public = 1
	ws.is_hidden = 0

	ws.set("custom_blocks", [{"custom_block_name": block_name, "label": block_name}])
	ws.set(
		"shortcuts",
		[
			{"label": "Rental Enquiry", "link_to": "Rental Enquiry", "type": "DocType", "color": "Blue"},
			{"label": "Rental Booking", "link_to": "Rental Booking", "type": "DocType", "color": "Green"},
			{"label": "Rental Costume Unit", "link_to": "Rental Costume Unit", "type": "DocType", "color": "Orange"},
			{"label": "Rental Booking Report", "link_to": "Rental Booking Report", "type": "Report", "color": "Purple"},
		],
	)
	ws.content = json.dumps(
		[
			{"id": "rental_hero", "type": "custom_block", "data": {"custom_block_name": block_name, "col": 12}},
			{"id": "rental_shortcuts_hdr", "type": "header", "data": {"text": "<span class=\"h4\"><b>Quick Shortcuts</b></span>", "col": 12}},
			{"id": "sc_enquiry", "type": "shortcut", "data": {"shortcut_name": "Rental Enquiry", "col": 3}},
			{"id": "sc_booking", "type": "shortcut", "data": {"shortcut_name": "Rental Booking", "col": 3}},
			{"id": "sc_units", "type": "shortcut", "data": {"shortcut_name": "Rental Costume Unit", "col": 3}},
			{"id": "sc_report", "type": "shortcut", "data": {"shortcut_name": "Rental Booking Report", "col": 3}},
		]
	)
	ws.save(ignore_permissions=True)
	frappe.db.commit()
	return {"block": block.name, "workspace": ws.name}
