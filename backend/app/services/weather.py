from __future__ import annotations

import calendar
import json
import time
from datetime import date, datetime, timedelta
from math import cos, radians
from threading import Lock
from urllib import error, parse, request

from ..analytics.climate import distance_km, nearest_climate_normals, nearest_climate_zone
from ..analytics.degree_days import days_in_month
from ..config import settings
from ..expiring_cache import ExpiringCache
from ..schemas import BuildingProfile, WeatherMonthFeature
from .weather_fixtures import save_fixture, try_load_fixture_by_month


NOAA_CDO_BASE_URL = "https://www.ncei.noaa.gov/cdo-web/api/v2"
NOAA_MAX_RADIUS_KM = 50.0
NOAA_MAX_STATIONS = 10
NOAA_MAX_FAILED_REQUESTS = 3
NOAA_REQUEST_TIMEOUT_SECONDS = 8
NOAA_MAX_ATTEMPTS = 3
# NOAA refuses more than five requests in one second for each token.
NOAA_MIN_INTERVAL_SECONDS = 0.25
# With fewer measured days, the month average is not reliable.
MIN_DAYS_PER_MONTH = 20
# NOAA can still add data to a month for some weeks after its end.
SETTLED_AFTER_DAYS = 45
DAY_SECONDS = 24 * 60 * 60


class WeatherService:
    def __init__(self, noaa_api_token: str = "") -> None:
        self.noaa_api_token = noaa_api_token
        # The value None means that the station does not have sufficient data for the month.
        self._station_months: ExpiringCache[WeatherMonthFeature | None] = ExpiringCache(5000, 30 * DAY_SECONDS)
        self._station_lists: ExpiringCache[dict[str, object]] = ExpiringCache(200, DAY_SECONDS)

    def derive_climate_zone(self, building: BuildingProfile) -> str:
        return nearest_climate_zone(building.lat, building.lng)

    def build_monthly_features(self, building: BuildingProfile, months: list[str]) -> list[WeatherMonthFeature]:
        requested_months = sorted(set(months))
        if not requested_months:
            return []

        by_month: dict[str, WeatherMonthFeature] = {}
        if self.noaa_api_token:
            try:
                by_month = self._fetch_measured_months(building, requested_months)
            except Exception:
                # The audit must still run if NOAA is unavailable or the token is invalid.
                pass

        missing = [month for month in requested_months if month not in by_month]
        if missing:
            if not settings.prod:
                estimated = self._materialize_weather_from_fixture_or_fallback(building, missing)
            else:
                estimated = self._build_fallback_monthly_features(building, missing)
            by_month.update({feature.month: feature for feature in estimated})
        features = [by_month[month] for month in requested_months]

        save_fixture(requested_months, features)

        return features

    def _fetch_measured_months(self, building: BuildingProfile, months: list[str]) -> dict[str, WeatherMonthFeature]:
        """Get as many months as possible. If a station has gaps, the next station can fill them."""
        by_month: dict[str, WeatherMonthFeature] = {}
        failures = 0
        for station in self._find_candidate_stations(building.lat, building.lng, months)[:NOAA_MAX_STATIONS]:
            missing = [month for month in months if month not in by_month]
            if not missing or failures >= NOAA_MAX_FAILED_REQUESTS:
                break
            try:
                features = self._get_station_months(station, missing)
            except RuntimeError:
                failures += 1
                continue
            by_month.update({feature.month: feature for feature in features})
        return by_month

    def _materialize_weather_from_fixture_or_fallback(
        self,
        building: BuildingProfile,
        requested_months: list[str],
    ) -> list[WeatherMonthFeature]:
        by_month = try_load_fixture_by_month()
        if by_month is None:
            return self._build_fallback_monthly_features(building, requested_months)
        out: list[WeatherMonthFeature] = []
        for month in requested_months:
            if month in by_month:
                out.append(by_month[month])
            else:
                out.extend(self._build_fallback_monthly_features(building, [month]))
        return out

    def _build_fallback_monthly_features(
        self,
        building: BuildingProfile,
        months: list[str],
    ) -> list[WeatherMonthFeature]:
        """Use the 30-year averages of the nearest station."""
        normals = nearest_climate_normals(building.lat, building.lng)
        features: list[WeatherMonthFeature] = []
        for month in months:
            index = int(month.split("-")[1]) - 1
            features.append(
                WeatherMonthFeature(
                    month=month,
                    avg_temp_f=normals.avg_temp_f[index],
                    hdd=normals.hdd[index],
                    cdd=normals.cdd[index],
                    station_id=normals.station_id,
                    station_name=normals.name,
                    source="climate_normals",
                )
            )
        return features

    def _find_candidate_stations(self, lat: float, lng: float, months: list[str]) -> list[dict[str, object]]:
        start_date, end_date = _month_bounds(months)
        extent = _bounding_box(lat, lng, NOAA_MAX_RADIUS_KM)
        params: dict[str, object] = {
            "datasetid": "GHCND",
            "startdate": start_date.isoformat(),
            "enddate": end_date.isoformat(),
            "extent": ",".join(f"{value:.4f}" for value in extent),
            "limit": 100,
            "sortfield": "datacoverage",
            "sortorder": "desc",
        }
        key = tuple(params.values())
        payload = self._station_lists.get_many([key]).get(key)
        if payload is None:
            payload = self._request_noaa_json("/stations", params)
            self._station_lists.set(key, payload)

        candidates = payload.get("results", [])
        if not isinstance(candidates, list):
            return []

        viable: list[tuple[float, dict[str, object]]] = []
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            station_lat = float(candidate.get("latitude") or 0.0)
            station_lng = float(candidate.get("longitude") or 0.0)
            distance = distance_km(lat, lng, station_lat, station_lng)
            if distance > NOAA_MAX_RADIUS_KM:
                continue
            mindate = _parse_api_date(str(candidate.get("mindate") or ""))
            maxdate = _parse_api_date(str(candidate.get("maxdate") or ""))
            if (mindate and mindate > end_date) or (maxdate and maxdate < start_date):
                continue
            viable.append((distance, candidate))

        viable.sort(
            key=lambda item: (
                _station_temperature_priority(str(item[1].get("id") or "")),
                item[0],
                -float(item[1].get("datacoverage") or 0.0),
            )
        )
        return [candidate for _distance, candidate in viable]

    def _get_station_months(self, station: dict[str, object], months: list[str]) -> list[WeatherMonthFeature]:
        """Ask NOAA only for the months that an earlier audit did not get from this station."""
        station_id = str(station["id"])
        cached = self._station_months.get_many([(station_id, month) for month in months])
        by_month = {month: cached[(station_id, month)] for month in months if (station_id, month) in cached}
        missing = [month for month in months if month not in by_month]
        if missing:
            fetched = {feature.month: feature for feature in self._fetch_monthly_features_from_noaa(station, missing)}
            settled_before = date.today() - timedelta(days=SETTLED_AFTER_DAYS)
            for month in missing:
                by_month[month] = fetched.get(month)
                if _month_bounds([month])[1] < settled_before:
                    self._station_months.set((station_id, month), by_month[month])
        return [feature for month in months if (feature := by_month[month]) is not None]

    def _fetch_monthly_features_from_noaa(
        self,
        station: dict[str, object],
        months: list[str],
    ) -> list[WeatherMonthFeature]:
        station_id = str(station["id"])
        station_name = str(station.get("name") or station_id)
        rows: list[object] = []
        for year_months in _split_by_year(months):
            start_date, end_date = _month_bounds(year_months)
            payload = self._request_noaa_json(
                "/data",
                {
                    "datasetid": "GHCND",
                    "stationid": station_id,
                    "startdate": start_date.isoformat(),
                    "enddate": end_date.isoformat(),
                    "datatypeid": ["TMIN", "TMAX"],
                    "units": "standard",
                    "limit": 1000,
                },
            )
            results = payload.get("results", [])
            if isinstance(results, list):
                rows.extend(results)

        daily_temps: dict[str, dict[str, float]] = {}
        for row in rows:
            if not isinstance(row, dict):
                continue
            reading_date = str(row.get("date") or "")[:10]
            datatype = str(row.get("datatype") or "")
            value = row.get("value")
            if datatype not in {"TMIN", "TMAX"} or value is None:
                continue
            daily_temps.setdefault(reading_date, {})[datatype] = float(value)

        monthly_stats: dict[str, dict[str, float]] = {
            month: {"temp_sum": 0.0, "hdd_sum": 0.0, "cdd_sum": 0.0, "days": 0.0}
            for month in months
        }

        for reading_date, values in daily_temps.items():
            if "TMIN" not in values or "TMAX" not in values:
                continue
            month = reading_date[:7]
            if month not in monthly_stats:
                continue
            mean_temp_f = (values["TMIN"] + values["TMAX"]) / 2
            monthly_stats[month]["temp_sum"] += mean_temp_f
            monthly_stats[month]["hdd_sum"] += max(65.0 - mean_temp_f, 0.0)
            monthly_stats[month]["cdd_sum"] += max(mean_temp_f - 65.0, 0.0)
            monthly_stats[month]["days"] += 1

        features: list[WeatherMonthFeature] = []
        for month in months:
            stats = monthly_stats[month]
            if stats["days"] < MIN_DAYS_PER_MONTH:
                continue
            # Degree days are a total, so days without data must not decrease them.
            full_month = days_in_month(month) / stats["days"]
            features.append(
                WeatherMonthFeature(
                    month=month,
                    avg_temp_f=round(stats["temp_sum"] / stats["days"], 2),
                    hdd=round(stats["hdd_sum"] * full_month, 2),
                    cdd=round(stats["cdd_sum"] * full_month, 2),
                    station_id=station_id,
                    station_name=station_name,
                    source="noaa",
                )
            )
        return features

    def _request_noaa_json(self, path: str, params: dict[str, object]) -> dict[str, object]:
        if not self.noaa_api_token:
            raise RuntimeError("NOAA_API_TOKEN is not configured")
        query = parse.urlencode(params, doseq=True)
        req = request.Request(
            f"{NOAA_CDO_BASE_URL}{path}?{query}",
            headers={"token": self.noaa_api_token},
        )
        for attempt in range(NOAA_MAX_ATTEMPTS):
            _request_pace.wait()
            try:
                with request.urlopen(req, timeout=NOAA_REQUEST_TIMEOUT_SECONDS) as response:
                    return json.loads(response.read().decode("utf-8"))
            except error.HTTPError as exc:
                if exc.code == 429 and attempt < NOAA_MAX_ATTEMPTS - 1:
                    # A different server process can use the same token.
                    time.sleep(1)
                    continue
                raise RuntimeError(exc.read().decode("utf-8")) from exc
            except Exception as exc:
                raise RuntimeError(str(exc)) from exc
        raise RuntimeError("NOAA did not answer")


class RequestPace:
    """Keep a minimum time between requests, also when more than one audit runs."""

    def __init__(self, interval_seconds: float) -> None:
        self.interval_seconds = interval_seconds
        self._lock = Lock()
        self._next_start = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next_start)
            self._next_start = start + self.interval_seconds
        if start > now:
            time.sleep(start - now)


_request_pace = RequestPace(NOAA_MIN_INTERVAL_SECONDS)


def _split_by_year(months: list[str]) -> list[list[str]]:
    """NOAA permits a maximum of one year of daily data in each request."""
    by_year: dict[str, list[str]] = {}
    for month in sorted(months):
        by_year.setdefault(month[:4], []).append(month)
    return list(by_year.values())


def _month_bounds(months: list[str]) -> tuple[date, date]:
    first_year, first_month = (int(part) for part in min(months).split("-"))
    last_year, last_month = (int(part) for part in max(months).split("-"))
    start_date = date(first_year, first_month, 1)
    last_day = calendar.monthrange(last_year, last_month)[1]
    end_date = date(last_year, last_month, last_day)
    return start_date, end_date


def _parse_api_date(value: str) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _bounding_box(lat: float, lng: float, radius_km: float) -> tuple[float, float, float, float]:
    lat_delta = radius_km / 111.0
    lng_scale = max(cos(radians(lat)), 0.01)
    lng_delta = radius_km / (111.320 * lng_scale)
    return (lat - lat_delta, lng - lng_delta, lat + lat_delta, lng + lng_delta)


def _station_temperature_priority(station_id: str) -> int:
    if station_id.startswith("GHCND:USW"):
        return 0
    if station_id.startswith("GHCND:USC"):
        return 1
    if station_id.startswith("GHCND:CA"):
        return 2
    if station_id.startswith("GHCND:US1"):
        return 4
    return 3

