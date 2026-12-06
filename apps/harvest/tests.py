from datetime import date, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.batch.models import Batch, PondBatch
from apps.cycle.models import Cycle, CyclePondBatch, ProductionPlan
from apps.farms.models import City, Department, Farm
from apps.monitoring.models import ControlStat
from apps.ponds.models import Pond
from apps.species.models import Specie


class TotalHarvestRouteTests(TestCase):
    """End-to-end total harvest on Django's isolated test database."""

    def setUp(self):
        admin_role = Role.objects.create(name="Admin")
        self.user = User.objects.create_user(
            email="harvest-test@example.com",
            password="test-password",
            role=admin_role,
            is_profile_complete=True,
        )
        department = Department.objects.create(name="Departamento cosecha test")
        city = City.objects.create(name="Ciudad cosecha test", department=department)
        self.farm = Farm.objects.create(
            name="Granja cosecha test",
            department=department,
            city=city,
            address="Prueba aislada",
            total_area_ha=1,
        )
        specie = Specie.objects.create(
            name="Especie cosecha test",
            description="",
            feeding_rate=2,
        )
        self.pond = Pond.objects.create(
            farm=self.farm,
            name="Estanque cosecha test",
            type=Pond.Type.CONCRETE,
            capacity=200,
            area=100,
            volume=100,
            depth=1,
        )
        plan = ProductionPlan.objects.create(
            farm=self.farm,
            specie=specie,
            name="Plan cosecha test",
            type=ProductionPlan.Type.GROWOUT,
            total_days=90,
            expected_mortality_rate=1,
            expected_final_weight=300,
        )
        batch = Batch.objects.create(
            farm=self.farm,
            specie=specie,
            code="B-HARVEST-TEST",
            biological_state=Batch.BiologicalState.FATTING,
            initial_quantity=100,
            min_weight_g=10,
            avg_weight_g=12,
            max_weight_g=14,
        )
        pond_batch = PondBatch.objects.create(
            pond=self.pond,
            batch=batch,
            initial_quantity=100,
            current_quantity=100,
            start_date=date.today(),
        )
        self.cycle = Cycle.objects.create(
            farm=self.farm,
            pond=self.pond,
            specie=specie,
            production_plan=plan,
            name="Ciclo cosecha total test",
            start_date=date.today(),
            estimated_finish_date=date.today() + timedelta(days=90),
            state=Cycle.State.IN_PROGRESS,
        )
        self.cycle_batch = CyclePondBatch.objects.create(
            cycle=self.cycle,
            pond_batch=pond_batch,
            quantity=100,
            min_weight_g=10,
            avg_weight_g=12,
            max_weight_g=14,
        )
        ControlStat.objects.create(
            farm=self.farm,
            cycle=self.cycle,
            pond=self.pond,
            control_date=date.today(),
            sampled_quantity=10,
            live_quantity=100,
            min_weight_g=10,
            avg_weight_g=12,
            max_weight_g=14,
            mortality_percentage=0,
            biomass_kg=1.2,
            created_by=self.user,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_total_harvest_creates_traceability_and_finishes_cycle(self):
        response = self.client.post(
            f"/api/farms/{self.farm.pk}/harvests/",
            {
                "cycle": self.cycle.pk,
                "date": date.today().isoformat(),
                "classifications": [
                    {
                        "size_category": "Medium",
                        "fish_count": 100,
                        "total_weight_g": 1200,
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["type"], "Total")
        self.assertEqual(response.data["total_fish_count"], 100)
        self.assertEqual(str(response.data["total_weight_g"]), "1200.00")
        self.assertEqual(len(response.data["sources"]), 1)
        self.assertEqual(response.data["sources"][0]["cycle_pond_batch_id"], self.cycle_batch.pk)
        self.assertEqual(len(response.data["classifications"]), 1)
        self.assertEqual(response.data["classifications"][0]["fish_count"], 100)

        self.cycle.refresh_from_db()
        self.assertEqual(self.cycle.state, Cycle.State.FINISHED)
        self.assertEqual(self.cycle.finish_date, date.today())

        self.cycle_batch.pond_batch.refresh_from_db()
        self.assertEqual(self.cycle_batch.pond_batch.current_quantity, 0)
