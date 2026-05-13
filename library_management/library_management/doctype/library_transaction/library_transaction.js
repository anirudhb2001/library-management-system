// Copyright (c) 2026, anirudh and contributors
// For license information, please see license.txt

frappe.ui.form.on("Library Transaction", {
    refresh(frm) {
        // Show Pay Now button only for submitted return transactions with fine
        if (frm.doc.docstatus === 1 && frm.doc.type === "Return" && Number(frm.doc.fine_amount) > 0) {
            frm.add_custom_button(__("Pay Now"), () => {
                frappe.call({
                    method: "library_management.library_management.doctype.library_transaction.library_transaction.pay_fine",
                    args: {
                        transaction_name: frm.doc.name,
                    },
                    freeze: true,
                    callback(r) {
                        if (r.message) {
                            const message = r.message.message || __("Fine paid successfully");
                            frappe.show_alert({
                                message,
                                indicator: "green",
                            });
                            frm.reload_doc();
                        }
                    },
                    error(r) {
                        frappe.show_alert({
                            message: r.responseJSON?.message || __("Error paying fine"),
                            indicator: "red",
                        });
                    },
                });
            });
        }
    },
});

