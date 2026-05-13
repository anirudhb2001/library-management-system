import frappe
from frappe.api.v2 import count
from frappe.model.document import Document
from frappe.model.docstatus import DocStatus
from frappe.utils import add_days, date_diff


class LibraryTransaction(Document):
    def before_submit(self):
        if self.type == "Issue":
            self.validate_issue()
            self.validate_maximum_limit()

            article = frappe.get_doc("Article", self.article)

            article.available_quantity = max(
                0,
                article.available_quantity - 1
            )

            # AUTO STATUS UPDATE
            if article.available_quantity == 0:
                article.status = "Unavailable"
            else:
                article.status = "Available"

            article.save()

        elif self.type == "Return":
            self.validate_return()

            article = frappe.get_doc("Article", self.article)

            article.available_quantity = min(
                article.quantity,
                article.available_quantity + 1
            )

            # AUTO STATUS UPDATE
            if article.available_quantity > 0:
                article.status = "Available"

            article.save()

    def validate_issue(self):
        self.validate_membership()
        self.validate_membership_payment()
        article = frappe.get_doc("Article", self.article)
        # check if copies are available
        if article.available_quantity <= 0:
            frappe.msgprint(
                f"""
                All copies of <b>{article.article_name}</b>
                are currently issued.<br><br>

                Available Stock: 0
                """,
                title="Out of Stock",
                indicator="red"
        )

            frappe.throw("Book stock finished")

    def validate_return(self):
        article = frappe.get_doc("Article", self.article)
        # validate that there is at least one copy issued (available < total)
        if article.available_quantity >= article.quantity:
            frappe.throw(f"Cannot return {article.article_name}. All {article.quantity} copies are already available. (Available: {article.available_quantity}/{article.quantity})")

    def validate_maximum_limit(self):
        max_articles = frappe.db.get_single_value("Library Settings", "max_articles")
        count = frappe.db.count(
            "Library Transaction",
            {"library_member": self.library_member, "type": "Issue", "docstatus": DocStatus.submitted()},
        )
        if count >= max_articles:
            frappe.throw("Maximum limit reached for issuing articles")

    def validate_membership(self):
        # check if a valid membership exist for this library member
        valid_membership = frappe.db.exists(
            "Library Membership",
            {
                "library_member": self.library_member,
                "docstatus": DocStatus.submitted(),
                "from_date": ("<=", self.date),
                "to_date": (">=", self.date),
            },
        )
        if not valid_membership:
            frappe.throw("The member does not have a valid membership")

    def validate_membership_payment(self):
        membership = self.get_membership_for_date(self.date)

        if membership and not membership[0].paid:
            frappe.throw(
                "Membership payment pending."
            )

        unpaid_fines = frappe.db.exists(
            "Library Transaction",
            {
                "library_member": self.library_member,
                "type": "Return",
                "fine_paid": 0,
                "fine_amount": (">", 0),
                "docstatus": DocStatus.submitted()
            }
        )

        if unpaid_fines:
            frappe.throw(
                "Member has unpaid fines. Please clear fines before issuing new books."
            )
    def get_membership_for_date(self, membership_date):

     return frappe.get_all(
        "Library Membership",
        filters={
            "library_member": self.library_member,
            "docstatus": DocStatus.submitted(),
            "from_date": ("<=", membership_date),
            "to_date": (">=", membership_date),
        },
        fields=["name", "paid"],
        order_by="to_date desc",
        limit=1,
    )
    def get_issue_membership(self):
        issue_doc = frappe.get_all(
            "Library Transaction",
            filters={
                "article": self.article,
                "library_member": self.library_member,
                "type": "Issue",
                "docstatus": DocStatus.submitted(),
            },
            fields=["date"],
            order_by="creation desc",
            limit=1,
        )

        if not issue_doc:
            frappe.logger().warning(f"No submitted issue found for article {self.article}, member {self.library_member}")
            return []

        return self.get_membership_for_date(issue_doc[0].date)

    def get_active_membership(self):
        return self.get_membership_for_date(self.date)

    def validate(self):
        settings = frappe.get_single("Library Settings")

        # ISSUE
        if self.type == "Issue":
            self.due_date = add_days(self.date, settings.loan_period)

        # RETURN
        elif self.type == "Return":
            issue_doc = frappe.get_all(
                "Library Transaction",
                filters={
                    "article": self.article,
                    "library_member": self.library_member,
                    "type": "Issue"
                },
                fields=["due_date"],
                order_by="creation desc",
                limit=1
            )

            if issue_doc:
                due_date = issue_doc[0].due_date

                late_days = date_diff(self.date, due_date)

                if late_days > 0:
                    self.fine_amount = late_days * settings.fine_per_day
                else:
                    self.fine_amount = 0


@frappe.whitelist()
def pay_fine(transaction_name):

    transaction = frappe.get_doc(
        "Library Transaction",
        transaction_name
    )

    if transaction.type != "Return":
        frappe.throw(
            "Fine payment only allowed for return transactions"
        )

    if transaction.fine_amount <= 0:
        frappe.throw("No fine available")

    if transaction.fine_paid:
        return {
            "paid": True,
            "message": "Fine already paid"
        }

    transaction.fine_paid = 1
    transaction.fine_amount = 0

    transaction.save(ignore_permissions=True)

    frappe.db.commit()

    return {
        "paid": True,
        "message": "Fine paid successfully"
    }


