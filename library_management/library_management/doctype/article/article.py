import frappe
from frappe.website.website_generator import WebsiteGenerator

class Article(WebsiteGenerator):

    def validate(self):

        # only first time initialization
        if self.available_quantity is None:
            self.available_quantity = self.quantity

        # prevent invalid stock
        if self.available_quantity > self.quantity:
            self.available_quantity = self.quantity

    def get_context(self, context):
        context.no_cache = 1
        return context