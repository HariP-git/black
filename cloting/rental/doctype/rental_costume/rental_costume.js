frappe.ui.form.on('Rental Costume', {
	is_bundle(frm) {
		if (frm.doc.is_bundle) frm.set_value("item", null);
	},
	refresh(frm) {}
});
