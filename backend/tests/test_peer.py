import unittest

import numpy as np

from backend.app.analytics.peer import (
    PeerClusterService,
    _infer_census_division,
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


if __name__ == "__main__":
    unittest.main()
