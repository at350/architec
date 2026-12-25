import unittest
from pathlib import Path

from backend.app.analytics.peer import PeerClusterService
from backend.app.analytics.source_energy import ELECTRICITY_RATIO, GAS_RATIO, source_kbtu
from backend.app.config import DATA_DIR
from backend.tests.factories import make_building
from backend.tests.test_audit_pipeline import ocr_readings, run_audit, saved


class SourceEnergyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = PeerClusterService(DATA_DIR / "cbecs_2018_public_use_peers.csv")

    def test_electricity_has_more_losses_than_gas(self):
        self.assertAlmostEqual(source_kbtu(1000, 0), 3412 * 2.8)
        self.assertAlmostEqual(source_kbtu(0, 100), 10000 * 1.05)

    def test_dataset_uses_the_same_ratios(self):
        path = Path(__file__).resolve().parents[1] / "scripts" / "build_cbecs_peer_dataset.py"
        self.assertIn(f'"ELBTU": {ELECTRICITY_RATIO:.2f}, "NGBTU": {GAS_RATIO:.2f}', path.read_text(encoding="utf-8"))

    def test_source_energy_of_each_building_is_in_the_possible_range(self):
        ratio = self.service.rows["source_eui"] / self.service.rows["site_eui"]
        self.assertGreaterEqual(ratio.min(), 1.0)
        self.assertLessEqual(ratio.max(), 2.81)

    def test_electric_building_has_a_lower_rank_with_source_energy(self):
        # The two buildings have the same site energy of 60 kBtu/ft².
        electric = self.service.assign(make_building(), 60, "5A", source_eui=60 * ELECTRICITY_RATIO)
        gas = self.service.assign(make_building(), 60, "5A", source_eui=60 * GAS_RATIO)
        self.assertEqual(electric.percentile, gas.percentile)
        self.assertLess(electric.source_percentile, gas.source_percentile)

    def test_audit_and_report_show_the_comparison(self):
        repository = run_audit(ocr_readings())
        analysis, peer = saved(repository, "save_analysis"), saved(repository, "save_peer_assignment")
        expected = source_kbtu(analysis.totalElectricity, analysis.totalGas) / make_building().squareFeet
        self.assertAlmostEqual(peer.source_eui, expected, delta=0.1)
        self.assertIn("Source EUI", saved(repository, "save_report").markdown)


if __name__ == "__main__":
    unittest.main()
