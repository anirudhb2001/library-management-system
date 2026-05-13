# Copyright (c) 2026, anirudh and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from library_management.library_management.doctype.library_transaction.library_transaction import pay_fine


class TestLibraryTransaction(FrappeTestCase):
	def create_member(self, first_name):
		return frappe.get_doc(
			{
				"doctype": "Library Member",
				"first_name": first_name,
				"last_name": "Member",
			}
		).insert()

	def create_article(self, article_name, quantity=1):
		return frappe.get_doc(
			{
				"doctype": "Article",
				"article_name": article_name,
				"quantity": quantity,
				"available_quantity": quantity,
			}
		).insert()

	def create_membership(self, library_member, paid):
		membership = frappe.get_doc(
			{
				"doctype": "Library Membership",
				"library_member": library_member.name,
				"from_date": add_days(today(), -1),
				"paid": paid,
			}
		)
		membership.insert()
		membership.submit()
		return membership

	def create_membership_for_dates(self, library_member, from_date, to_date, paid):
		membership = frappe.get_doc(
			{
				"doctype": "Library Membership",
				"library_member": library_member.name,
				"from_date": from_date,
				"to_date": to_date,
				"paid": paid,
			}
		)
		membership.insert()
		membership.submit()
		return membership

	def test_unpaid_member_cannot_issue_article(self):
		member = self.create_member("Unpaid")
		article = self.create_article("Unpaid Member Article")
		self.create_membership(member, paid=0)

		transaction = frappe.get_doc(
			{
				"doctype": "Library Transaction",
				"article": article.name,
				"library_member": member.name,
				"type": "Issue",
				"date": today(),
			}
		)

		with self.assertRaises(frappe.ValidationError):
			transaction.submit()

	def test_paid_member_can_issue_article(self):
		member = self.create_member("Paid")
		article = self.create_article("Paid Member Article", quantity=5)
		self.create_membership(member, paid=1)

		transaction = frappe.get_doc(
			{
				"doctype": "Library Transaction",
				"article": article.name,
				"library_member": member.name,
				"type": "Issue",
				"date": today(),
			}
		)
		transaction.submit()

		self.assertEqual(transaction.docstatus, 1)
		self.assertEqual(frappe.get_doc("Article", article.name).available_quantity, 4)

	def test_pay_fine_marks_membership_paid(self):
		member = self.create_member("Fine Paid")
		article = self.create_article("Fine Paid Article", quantity=3)
		membership = self.create_membership_for_dates(
			member,
			add_days(today(), -10),
			add_days(today(), -1),
			paid=1,
		)

		issue_date = add_days(today(), -5)
		return_date = today()

		issue_transaction = frappe.get_doc(
			{
				"doctype": "Library Transaction",
				"article": article.name,
				"library_member": member.name,
				"type": "Issue",
				"date": issue_date,
			}
		)
		issue_transaction.insert()
		issue_transaction.submit()

		frappe.db.set_value("Library Membership", membership.name, "paid", 0)
		frappe.db.set_value("Article", article.name, "status", "Issued")

		transaction = frappe.get_doc(
			{
				"doctype": "Library Transaction",
				"article": article.name,
				"library_member": member.name,
				"type": "Return",
				"date": return_date,
			}
		)
		transaction.insert()
		transaction.submit()
		transaction.db_set("fine_amount", 50)

		pay_fine(transaction.name)

		self.assertEqual(frappe.get_doc("Library Membership", membership.name).paid, 1)

	def test_multiple_copies_tracking(self):
		member = self.create_member("Multi Copy")
		article = self.create_article("Multi Copy Article", quantity=5)
		self.create_membership(member, paid=1)

		for i in range(3):
			transaction = frappe.get_doc(
				{
					"doctype": "Library Transaction",
					"article": article.name,
					"library_member": member.name,
					"type": "Issue",
					"date": today(),
				}
			)
			transaction.submit()

		article_after_issues = frappe.get_doc("Article", article.name)
		self.assertEqual(article_after_issues.available_quantity, 2)

		for i in range(2):
			transaction = frappe.get_doc(
				{
					"doctype": "Library Transaction",
					"article": article.name,
					"library_member": member.name,
					"type": "Return",
					"date": today(),
				}
			)
			transaction.insert()
			transaction.submit()

		article_after_returns = frappe.get_doc("Article", article.name)
		self.assertEqual(article_after_returns.available_quantity, 4)
