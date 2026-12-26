import unittest
from datetime import date, timedelta
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from backend.app.expiring_cache import ExpiringCache
from backend.app.services.weather import RequestPace, WeatherService
from backend.tests.factories import make_building

STATION = {"id": "GHCND:USW00094846", "name": "O'Hare", "latitude": 41.96, "longitude": -87.93, "datacoverage": 1}


class FakeNoaa:
    """Answer like the NOAA API, which refuses more than one year of daily data."""

    def __init__(self, stations=(STATION,), first_day="2000-01-01", last_day="2030-01-01"):
        self.stations = stations
        self.first_day = first_day
        self.last_day = last_day
        self.data_requests = []

    def __call__(self, path, params):
        if path == "/stations":
            return {"results": [{"mindate": self.first_day, "maxdate": self.last_day, **row} for row in self.stations]}
        self.data_requests.append(params)
        start, end = date.fromisoformat(params["startdate"]), date.fromisoformat(params["enddate"])
        if (end - start).days >= 366:
            raise RuntimeError("The date range must be less than 1 year.")
        rows = []
        day = start
        while day <= end:
            if self.has_day(params["stationid"], day):
                rows.append({"date": f"{day}T00:00:00", "datatype": "TMIN", "value": 20})
                rows.append({"date": f"{day}T00:00:00", "datatype": "TMAX", "value": 40})
            day += timedelta(days=1)
        return {"results": rows[: params["limit"]]}

    def has_day(self, _station, day):
        return self.first_day <= day.isoformat() <= self.last_day


def monthly_weather(noaa, months, service=None, **building):
    service = service or WeatherService("token")
    with (
        patch.object(service, "_request_noaa_json", side_effect=noaa),
        patch("backend.app.services.weather.save_fixture"),
    ):
        return service.build_monthly_features(make_building(**building), months)


class NoaaTests(unittest.TestCase):
    def test_bills_from_more_than_one_year(self):
        months = [f"{year}-{month:02d}" for year in (2023, 2024, 2025) for month in range(1, 13)]
        noaa = FakeNoaa()
        weather = monthly_weather(noaa, months)
        self.assertEqual(len(noaa.data_requests), 3)
        self.assertEqual([feature.month for feature in weather], months)
        self.assertEqual({feature.source for feature in weather}, {"noaa"})
        self.assertEqual((weather[0].avg_temp_f, weather[0].hdd), (30, 35 * 31))

    def test_a_month_that_noaa_does_not_have_yet_uses_the_average(self):
        weather = monthly_weather(FakeNoaa(last_day="2025-11-10"), ["2025-09", "2025-10", "2025-11"])
        self.assertEqual([feature.source for feature in weather], ["noaa", "noaa", "climate_normals"])

    def test_days_without_data_do_not_decrease_degree_days(self):
        weather = monthly_weather(FakeNoaa(first_day="2025-01-08"), ["2025-01"])
        self.assertEqual((weather[0].source, weather[0].hdd), ("noaa", 35 * 31))

    def test_the_next_station_fills_a_gap(self):
        noaa = FakeNoaa(stations=(STATION, {**STATION, "id": "GHCND:USW00014819", "latitude": 41.99, "longitude": -88.1}))
        noaa.has_day = lambda station, day: day.month == 1 or station.endswith("14819")
        weather = monthly_weather(noaa, ["2025-01", "2025-02"])
        self.assertEqual(
            [feature.station_id for feature in weather], ["GHCND:USW00094846", "GHCND:USW00014819"]
        )

    def test_stops_after_three_failed_stations(self):
        noaa = FakeNoaa(stations=[{**STATION, "id": f"GHCND:USW{index}"} for index in range(9)])
        calls = []

        def fail(path, params):
            if path == "/data":
                calls.append(params)
                raise RuntimeError("timeout")
            return noaa(path, params)

        self.assertEqual(monthly_weather(fail, ["2025-01"])[0].source, "climate_normals")
        self.assertEqual(len(calls), 3)


class NoaaCacheTests(unittest.TestCase):
    def setUp(self):
        self.service = WeatherService("token")
        self.noaa = FakeNoaa()

    def requested(self):
        return [(params["startdate"], params["enddate"]) for params in self.noaa.data_requests]

    def test_a_building_in_the_same_area_uses_the_earlier_answers(self):
        first = monthly_weather(self.noaa, ["2025-01", "2025-02"], self.service)
        second = monthly_weather(self.noaa, ["2025-01", "2025-02", "2025-03"], self.service, lat=41.95)
        self.assertEqual(second[:2], first)
        self.assertEqual(self.requested(), [("2025-01-01", "2025-02-28"), ("2025-03-01", "2025-03-31")])

    def test_a_month_without_data_is_not_asked_again(self):
        self.noaa.first_day = "2025-02-01"
        for _ in range(2):
            weather = monthly_weather(self.noaa, ["2025-01", "2025-02"], self.service)
            self.assertEqual([feature.source for feature in weather], ["climate_normals", "noaa"])
        self.assertEqual(len(self.requested()), 1)

    def test_a_new_month_is_asked_again(self):
        month = date.today().strftime("%Y-%m")
        for _ in range(2):
            monthly_weather(self.noaa, [month], self.service)
        self.assertEqual(len(self.requested()), 2)

    def test_a_failed_request_is_asked_again(self):
        def fail(path, params):
            raise RuntimeError("timeout")

        self.assertEqual(monthly_weather(fail, ["2025-01"], self.service)[0].source, "climate_normals")
        self.assertEqual(monthly_weather(self.noaa, ["2025-01"], self.service)[0].source, "noaa")


class ExpiringCacheTests(unittest.TestCase):
    def test_removes_old_values(self):
        cache = ExpiringCache(2, 10)
        with patch("backend.app.expiring_cache.time.monotonic", return_value=100.0) as now:
            for key in "abc":
                cache.set(key, key.upper())
            self.assertEqual(cache.get_many(["a", "b", "c"]), {"b": "B", "c": "C"})
            now.return_value = 110.0
            self.assertEqual(cache.get_many(["b", "c"]), {})


class RequestLimitTests(unittest.TestCase):
    def request(self, answers):
        with (
            patch("backend.app.services.weather.request.urlopen", side_effect=answers) as urlopen,
            patch("backend.app.services.weather.time.sleep"),
        ):
            return WeatherService("token")._request_noaa_json("/data", {}), urlopen.call_count

    def refusal(self):
        return HTTPError("https://example.invalid", 429, "Too many requests", {}, BytesIO(b"limit"))

    def test_tries_again_when_noaa_refuses_too_many_requests(self):
        answer = MagicMock()
        answer.__enter__.return_value.read.return_value = b'{"results": []}'
        self.assertEqual(self.request([self.refusal(), answer]), ({"results": []}, 2))

    def test_stops_after_three_refusals(self):
        with self.assertRaisesRegex(RuntimeError, "limit"):
            self.request([self.refusal() for _ in range(3)])

    def test_keeps_time_between_requests(self):
        pace = RequestPace(0.25)
        with (
            patch("backend.app.services.weather.time.monotonic", return_value=100.0),
            patch("backend.app.services.weather.time.sleep") as sleep,
        ):
            for _ in range(3):
                pace.wait()
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [0.25, 0.5])


if __name__ == "__main__":
    unittest.main()
