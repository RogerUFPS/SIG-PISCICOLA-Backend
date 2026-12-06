from django.test import TestCase
from decimal import Decimal

from apps.accounts.models import Role, User
from apps.core.models import Alert
from apps.farms.models import City, Department, Farm

from .models import Sale


class SaleCreatedAlertTests(TestCase):
    def setUp(self):
        role = Role.objects.create(name="Sales test")
        self.user = User.objects.create_user(
            email="sales-test@example.com",
            password="test-password",
            role=role,
        )
        department = Department.objects.create(name="Sales test department")
        city = City.objects.create(name="Sales test city", department=department)
        self.farm = Farm.objects.create(
            name="Sales test farm",
            department=department,
            city=city,
            address="Test",
            total_area_ha=1,
        )

    def test_sale_creation_alert_uses_custom_user_name_fields(self):
        sale = Sale.objects.create(
            farm=self.farm,
            invoice_number="TEST-001",
            payment_method=Sale.PaymentMethod.EFECTIVO,
            created_by=self.user,
            total=Decimal("25.00"),
        )

        alert = Alert.objects.get(
            source_type=Alert.SourceType.SALE,
            source_id=sale.pk,
        )
        self.assertIn(self.user.email, alert.message)

    def test_sale_creation_alert_uses_name_and_lastname_when_available(self):
        self.user.name = "Ana"
        self.user.lastname = "Pérez"
        self.user.save(update_fields=["name", "lastname"])

        sale = Sale.objects.create(
            farm=self.farm,
            invoice_number="TEST-002",
            payment_method=Sale.PaymentMethod.EFECTIVO,
            created_by=self.user,
            total=Decimal("25.00"),
        )

        alert = Alert.objects.get(
            source_type=Alert.SourceType.SALE,
            source_id=sale.pk,
        )
        self.assertIn("Ana Pérez", alert.message)
