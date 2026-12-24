import frappe
from frappe import _
from frappe.model.document import Document


class RentalSettings(Document):
	def validate(self):
		if (self.cleaning_buffer_days or 0) < 0:
			frappe.throw(_("Cleaning buffer days cannot be negative."))
		if (self.hold_expiry_hours or 0) < 0:
			frappe.throw(_("Hold expiry hours cannot be negative."))
		if self.rental_payment_account:
			account = frappe.db.get_value(
				"Account",
				self.rental_payment_account,
				["account_type", "is_group", "disabled"],
				as_dict=True,
			)
			if not account or account.account_type not in ("Bank", "Cash") or account.is_group or account.disabled:
				frappe.throw(_("Rental Payment Account must be an enabled Cash or Bank account."))
