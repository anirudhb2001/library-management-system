from frappe import _

def get_data():
    return {
        "fieldname": "library_member",
        "transactions": [
            {
                "label": _("Library Transactions"),
                "items": ["Library Transaction"]
            }
        ]
    }