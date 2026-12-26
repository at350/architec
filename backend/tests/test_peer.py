import unittest

import numpy as np

from backend.app.analytics.peer import (
    PeerClusterService,
    _infer_census_division,
    _infer_pba_codes,
    _weighted_percentile_rank,
    _weighted_quantile,
)
from backend.app.config import DATA_DIR
from backend.tests.factories import make_building


class WeightedStatisticsTests(unittest.TestCase):
    values = np.array([30.0, 10.0, 20.0])
    weights = np.array([1.0, 1.0, 2.0])

    def test_quantile_uses_weights(self):
        self.assertEqual(_weighted_quantile(self.values, self.weights, 0.25), 10.0)
        self.assertEqual(_weighted_quantile(self.values, self.weights, 0.50), 20.0)
        self.assertEqual(_weighted_quantile(self.values, self.weights, 1.0), 30.0)

    def test_rank_is_high_for_low_energy_use(self):
        self.assertEqual(_weighted_percentile_rank(self.values, self.weights, 5), 100)
        self.assertEqual(_weighted_percentile_rank(self.values, self.weights, 20), 50)
        self.assertEqual(_weighted_percentile_rank(self.values, self.weights, 40), 0)


class PeerServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = PeerClusterService(DATA_DIR / "cbecs_2018_public_use_peers.csv")

    def test_office_gets_office_peers(self):
        peer = self.service.assign(make_building(), 80, "5A")
        self.assertEqual(peer.cluster_id, "cbecs-2018-2-3")
        self.assertIn("Office", peer.archetype_label)
        self.assertIn("East North Central", peer.archetype_label)
        self.assertLess(peer.top_quartile_eui, peer.median_eui)

    def test_median_building_ranks_near_50(self):
        building = make_building()
        median = self.service.assign(building, 80, "5A").median_eui
        self.assertAlmostEqual(self.service.assign(building, median, "5A").percentile, 50, delta=2)

    def test_rank_decreases_when_energy_use_increases(self):
        ranks = [self.service.assign(make_building(), eui, "5A").percentile for eui in (10, 50, 100, 300)]
        self.assertEqual(ranks, sorted(ranks, reverse=True))
        self.assertGreater(ranks[0], ranks[-1])

    def test_apartment_building_gets_the_energy_star_median(self):
        building = make_building(buildingType="multifamily")
        peer = self.service.assign(building, 59.6, "5A", source_eui=118.1)
        self.assertEqual((peer.median_eui, peer.source_median_eui), (59.6, 118.1))
        self.assertAlmostEqual(peer.percentile, 50, delta=2)
        self.assertAlmostEqual(peer.source_percentile, 50, delta=2)
        self.assertLess(peer.top_quartile_eui, peer.median_eui)
        self.assertEqual(peer.archetype_label, "Apartment buildings")
        self.assertGreater(self.service.assign(building, 40, "5A").percentile, self.service.assign(building, 90, "5A").percentile)

    def test_legacy_clusters_also_rank(self):
        legacy = PeerClusterService(DATA_DIR / "cbecs_clusters.json")
        low = legacy.assign(make_building(), 40, "5A")
        high = legacy.assign(make_building(), 200, "5A")
        self.assertEqual(low.source, "cbecs_seed")
        self.assertGreater(low.percentile, high.percentile)

    def test_census_division_from_address(self):
        self.assertEqual(_infer_census_division("1 Main St, Austin, TX 78701"), 7)
        self.assertEqual(_infer_census_division("1 Main St, Albany, New York"), 2)
        self.assertIsNone(_infer_census_division("1 Main St"))

    def test_street_with_the_name_of_a_different_state(self):
        self.assertEqual(_infer_census_division("1 La Jolla Village Dr, San Diego, California 92122, United States"), 9)
        self.assertEqual(_infer_census_division("7 Virginia St, Seattle, Washington 98101"), 9)
        self.assertEqual(_infer_census_division("55 Ohio St, Austin, TX"), 7)

    def test_building_use_does_not_come_from_the_street_or_the_state(self):
        for address in ("12 College St, Mobile, Alabama", "5 Church St, Chicago, Illinois", "1 Firestone Blvd, Austin"):
            with self.subTest(address=address):
                self.assertEqual(_infer_pba_codes(make_building(address=address)), [2])

    def test_building_use_for_each_type(self):
        expected = {
            "office": [2], "university": [14], "lab": [4], "retail": [23, 24, 25], "multifamily": [18],
            "hospital": [8, 16], "k12_school": [14], "warehouse": [5, 11], "other": [91],
        }
        for building_type, codes in expected.items():
            with self.subTest(building_type=building_type):
                self.assertEqual(_infer_pba_codes(make_building(buildingType=building_type)), codes)

    def test_place_name_gives_the_use_of_an_other_building(self):
        library = make_building(buildingType="other", address="Evanston Public Library, 1703 Orrington Ave, Evanston, IL")
        self.assertEqual(_infer_pba_codes(library), [13])


if __name__ == "__main__":
    unittest.main()
