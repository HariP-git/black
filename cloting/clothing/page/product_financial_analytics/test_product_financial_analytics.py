import frappe
from frappe.tests import UnitTestCase

from cloting.clothing.page.product_financial_analytics.product_financial_analytics import (
	_build_kpis,
	_margin,
)


class TestProductFinancialAnalytics(UnitTestCase):
	def test_margin_handles_zero_revenue(self):
		self.assertEqual(_margin(100, 0), 0)

	def test_margin_is_percentage(self):
		self.assertEqual(_margin(25, 100), 25)

	def test_dashboard_page_is_registered(self):
		self.assertTrue(frappe.db.exists("Page", "product-financial-analytics"))

	def test_build_kpis_combines_net_rental_revenue_and_recoveries(self):
		kpis = _build_kpis(
			{
				"gross_rental_revenue": 1000,
				"rental_discounts": 100,
				"net_rental_revenue": 900,
				"deposit_received": 500,
				"booking_count": 4,
				"overdue_count": 1,
			},
			{
				"total_recoveries": 150,
				"deposit_refunded": 350,
				"receivable_shortfall": 50,
			},
			{
				"available_units": 8,
				"rented_out_units": 2,
				"fleet_value": 25000,
			},
			12,
		)
		self.assertEqual(kpis["net_rental_revenue"], 900)
		self.assertEqual(kpis["total_rental_income"], 1050)
		self.assertEqual(kpis["utilization_days"], 12)
		self.assertEqual(kpis["fleet_value"], 25000)
