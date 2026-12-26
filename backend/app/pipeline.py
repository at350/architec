from __future__ import annotations

import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import reduce
from typing import Callable

from .ai_budget import AIBudgetReached
from .analytics.annual import (
    MIN_MONTHS_FOR_WEATHER_MODEL,
    AnnualMonth,
    build_annual_months,
    missing_calendar_months,
)
from .analytics.anomaly import detect_anomalies
from .analytics.costs import electric_gas_price_ratio, fill_missing_costs, fuel_costs, unusual_price_warning
from .analytics.emissions import electricity_tons, fuel_tons, nearest_grid_region
from .analytics.fuels import fuel_mix, is_delivery, spread_deliveries
from .analytics.peer import PeerClusterService
from .analytics.prism import (
    KWH_TO_KBTU,
    THERMS_TO_KBTU,
    estimate_prism_components,
    fit_prism_model,
    fit_prism_series,
)
from .analytics.source_energy import source_kbtu
from .months import readable_months
from .repository import AuditRepository
from .schemas import (
    AnalysisResults,
    BuildingProfile,
    ChangepointSignal,
    MonthlyBreakdown,
    NormalizedUtilityReading,
    OCRDocumentResult,
    OCRReading,
)
from .services.ocr import OCRService
from .schemas import UploadedDocument
from .services.reasoning import ReasoningService
from .services.weather import WeatherService


logger = logging.getLogger(__name__)

UNEXPECTED_FAILURE = "The audit stopped because of an unexpected problem. Try again in a few minutes."


# In the CBECS 2018 survey, 98% of the commercial buildings are between these values, in kBtu/ft².
LOWEST_USUAL_EUI = 4.0
HIGHEST_USUAL_EUI = 460.0

HOURS_PER_MONTH = 730

# For all audits together. More requests at the same time can reach the request limit of Claude.
MAX_BILLS_AT_THE_SAME_TIME = 4


class AuditInputError(RuntimeError):
    """The audit cannot use what the visitor sent. The visitor sees this text."""


def _is_valid_month(month: str) -> bool:
    match = re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])", month)
    return match is not None and 1990 <= int(match.group(1)) <= date.today().year + 1


class AuditPipeline:
    def __init__(
        self,
        repository: AuditRepository,
        ocr_service: OCRService,
        weather_service: WeatherService,
        reasoning_service: ReasoningService,
        peer_service: PeerClusterService,
    ) -> None:
        self.repository = repository
        self.ocr_service = ocr_service
        self.weather_service = weather_service
        self.reasoning_service = reasoning_service
        self.peer_service = peer_service
        self._bill_readers = ThreadPoolExecutor(MAX_BILLS_AT_THE_SAME_TIME, thread_name_prefix="bill-reader")

    def run(self, audit_id: str) -> None:
        self._run(audit_id, self._read_documents)

    def rerun_from_review(self, audit_id: str) -> None:
        """Calculate the results again from the readings that the visitor corrected."""
        self._run(audit_id, self._read_corrected_readings, reviewed=True)

    def _run(
        self,
        audit_id: str,
        read_bills: Callable[[str, BuildingProfile, list[str]], list[NormalizedUtilityReading]],
        reviewed: bool = False,
    ) -> None:
        building = self.repository.get_building(audit_id)
        warnings: list[str] = []
        started = time.monotonic()
        try:
            normalized = read_bills(audit_id, building, warnings)
            self.repository.save_normalized_readings(audit_id, normalized)

            self.repository.update_status(audit_id, status="running", stage="weather", progress=40, warnings=warnings)
            billed_months = [reading.month for reading in normalized]
            weather = self.weather_service.build_monthly_features(
                building, billed_months + missing_calendar_months(billed_months)
            )
            self.repository.save_weather(audit_id, weather)
            if any(feature.source != "noaa" for feature in weather):
                warnings.append(
                    "Weather records were not available for all months. The audit uses 30-year average weather "
                    "for those months, so the heating and cooling results are less accurate."
                )

            self.repository.update_status(audit_id, status="running", stage="analytics", progress=60, warnings=warnings)
            anomalies = detect_anomalies(normalized, weather)
            anomaly_months = {signal.month for signal in anomalies if signal.flagged}
            prism = fit_prism_model(normalized, weather, anomaly_months)
            annual = build_annual_months(normalized, weather, anomaly_months, electric_gas_price_ratio(normalized))
            if all(reading.kwh <= 0 for reading in normalized):
                warnings.append(
                    "The bills show no electricity. If the building uses electricity, the energy use, the cost and the "
                    "rank are not correct. Add the electricity bills."
                )
            self._add_energy_intensity_warning(self._compute_site_eui(annual, building), warnings)
            if building.buildingType == "multifamily":
                warnings.append(
                    "The typical value is the ENERGY STAR median of U.S. apartment buildings, for all climates together. "
                    "The rank is approximate, because the survey of similar buildings has no apartment buildings."
                )
            price_warning = unusual_price_warning(normalized)
            if price_warning:
                warnings.append(price_warning)
            mix = fuel_mix(normalized)
            peer = self.peer_service.assign(
                building,
                self._compute_site_eui(annual, building),
                self.weather_service.derive_climate_zone(building),
                source_eui=sum(source_kbtu(row.kwh, row.therms, mix) for row in annual) / max(building.squareFeet, 1),
            )
            analysis = self._build_analysis(building, normalized, annual, weather, prism, anomalies, peer, anomaly_months)
            self.repository.save_peer_assignment(audit_id, peer)
            self.repository.save_analysis(audit_id, analysis)

            self.repository.update_status(
                audit_id,
                status="running",
                stage="diagnostics",
                progress=75,
                warnings=warnings,
                metadata={"anomalies": [signal.model_dump() for signal in anomalies]},
            )
            hypotheses = self.reasoning_service.diagnose(building, analysis, peer, anomalies)
            self.repository.save_hypotheses(audit_id, hypotheses)

            self.repository.update_status(
                audit_id,
                status="running",
                stage="recommendations",
                progress=88,
                warnings=warnings,
                metadata={"anomalies": [signal.model_dump() for signal in anomalies]},
            )
            recommendations, financials = self.reasoning_service.recommend(building, analysis, peer, hypotheses, anomalies)
            self.repository.save_recommendations(audit_id, recommendations)
            self.repository.save_financials(audit_id, financials)
            # Show one savings total everywhere: the sum of the recommended measures.
            total_savings = sum(recommendation.estimated_savings_usd for recommendation in recommendations)
            analysis = analysis.model_copy(update={"annualSavingsOpportunity": round(total_savings, 2)})
            self.repository.save_analysis(audit_id, analysis)

            self.repository.update_status(
                audit_id,
                status="running",
                stage="report",
                progress=95,
                warnings=warnings,
                metadata={"anomalies": [signal.model_dump() for signal in anomalies]},
            )
            report = self.reasoning_service.write_report(
                building,
                analysis,
                peer,
                anomalies,
                hypotheses,
                recommendations,
                financials,
            )
            self.repository.save_report(audit_id, report)

            needs_review = not reviewed and any(reading.confidence < 0.55 for reading in normalized)
            self.repository.update_status(
                audit_id,
                status="needs_review" if needs_review else "completed",
                stage="needs_review" if needs_review else "completed",
                progress=100,
                warnings=warnings,
                metadata={"anomalies": [signal.model_dump() for signal in anomalies]},
            )
        except Exception as exc:
            # The text of other errors can contain server details, so it goes only to the log.
            has_visitor_text = isinstance(exc, (AuditInputError, AIBudgetReached))
            message = str(exc) if has_visitor_text else UNEXPECTED_FAILURE
            if not has_visitor_text:
                logger.exception("Audit %s failed", audit_id)
            self.repository.update_status(audit_id, status="failed", stage="failed", progress=100, warnings=warnings, error=message)
            raise
        finally:
            logger.info("Audit %s stopped after %.1f seconds", audit_id, time.monotonic() - started)

    def _read_documents(
        self, audit_id: str, building: BuildingProfile, warnings: list[str]
    ) -> list[NormalizedUtilityReading]:
        self.repository.update_status(audit_id, status="running", stage="ocr", progress=10)
        documents = self.repository.list_documents(audit_id)
        if not documents:
            raise AuditInputError("Upload a minimum of one utility bill to start the audit.")
        documents = [self._restore_file(document) for document in documents]
        raw_readings = self._extract_documents(documents, warnings)
        self.repository.save_raw_readings(audit_id, raw_readings)

        self.repository.update_status(audit_id, status="running", stage="normalize", progress=25)
        normalized = self._normalize_readings(raw_readings, building, warnings)
        if not normalized:
            if any(self._is_image_document(document) for document in documents):
                raise AuditInputError(
                    "The audit found no energy data in your images. "
                    "Use the PDF bills from the website of your utility company."
                )
            raise AuditInputError(
                "The audit found no energy data in your files. "
                "Make sure that they are electricity or fuel bills, and use PDF bills from the website of your utility company."
            )
        return normalized

    def _read_corrected_readings(
        self, audit_id: str, building: BuildingProfile, warnings: list[str]
    ) -> list[NormalizedUtilityReading]:
        self.repository.update_status(audit_id, status="running", stage="normalize", progress=25)
        readings = self.repository.list_normalized_readings(audit_id)
        invalid = [reading.month for reading in readings if not _is_valid_month(reading.month)]
        if invalid:
            raise AuditInputError(f"Correct these months, and use the format YYYY-MM: {', '.join(invalid)}.")
        readings = [
            reading.model_copy(update={"kwh": max(0, reading.kwh), "therms": max(0, reading.therms), "cost": max(0, reading.cost)})
            for reading in readings
            if reading.kwh > 0 or reading.therms > 0
        ]
        if not readings:
            raise AuditInputError("Enter the electricity or fuel use for a minimum of one month.")
        by_month: dict[str, list[NormalizedUtilityReading]] = {}
        for reading in fill_missing_costs(readings, warnings):
            by_month.setdefault(reading.month, []).append(reading)
        normalized = self._combine_months(by_month, building, warnings)
        self._add_coverage_warnings(normalized, warnings)
        return normalized

    def _extract_documents(self, documents: list[UploadedDocument], warnings: list[str]) -> list[OCRReading]:
        readings: list[OCRReading] = []
        unread: list[str] = []
        for document, result in zip(documents, self._read_bills(documents)):
            valid = [reading for reading in result.readings if _is_valid_month(reading.month)]
            if not valid:
                unread.append(document.filename)
            readings.extend(valid)
        if unread:
            warnings.append(f"No energy data could be read from {', '.join(unread)}. The results do not include these files.")
        return readings

    def _read_bills(self, documents: list[UploadedDocument]) -> list[OCRDocumentResult]:
        """Read several bills at the same time. The results are in the sequence of the documents."""
        futures = [self._bill_readers.submit(self.ocr_service.extract, document) for document in documents]
        try:
            return [future.result() for future in futures]
        except Exception:
            # The audit stops, so do not pay for the bills that are still in the queue.
            for future in futures:
                future.cancel()
            raise

    def _restore_file(self, document: UploadedDocument) -> UploadedDocument:
        try:
            return self.repository.storage_service.restore_file(document)
        except FileNotFoundError as exc:
            raise AuditInputError(
                f"The server no longer has the file {document.filename}. Start a new audit and upload your bills again."
            ) from exc

    def _is_image_document(self, document: UploadedDocument) -> bool:
        mime_type = (document.mime_type or "").lower()
        filename = document.filename.lower()
        return mime_type.startswith("image/") or filename.endswith((".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif"))

    def _normalize_readings(
        self, readings: list[OCRReading], building: BuildingProfile, warnings: list[str]
    ) -> list[NormalizedUtilityReading]:
        by_month: dict[str, list[NormalizedUtilityReading]] = {}
        without_energy = [reading.month for reading in readings if reading.kwh <= 0 and reading.therms <= 0]
        readings = [reading for reading in readings if reading.kwh > 0 or reading.therms > 0]
        empty_months = sorted(set(without_energy) - {reading.month for reading in readings})
        if empty_months and readings:
            warnings.append(f"The bills for {readable_months(empty_months)} show no energy use. The results do not include them.")
        for reading in fill_missing_costs(readings, warnings):
            by_month.setdefault(reading.month, []).append(
                NormalizedUtilityReading(
                    month=reading.month,
                    kwh=max(0, round(reading.kwh, 2)),
                    therms=max(0, round(reading.therms, 2)),
                    peak_kw=round(reading.peak_kw, 2) if reading.peak_kw is not None else None,
                    cost=max(0, round(reading.cost, 2)),
                    electric_cost=reading.electric_cost,
                    gas_cost=reading.gas_cost,
                    other_fuels=reading.other_fuels,
                    confidence=reading.confidence,
                    warnings=list(reading.extraction_notes),
                    source_document_ids=[reading.source_document_id],
                )
            )
        normalized = self._combine_months(by_month, building, warnings)
        if normalized:
            self._add_coverage_warnings(normalized, warnings)
        return normalized

    def _combine_months(
        self, by_month: dict[str, list[NormalizedUtilityReading]], building: BuildingProfile, warnings: list[str]
    ) -> list[NormalizedUtilityReading]:
        """Return one reading for each month, with the fuel deliveries divided between the months."""
        deliveries = [entry for entries in by_month.values() for entry in entries if is_delivery(entry)]
        metered = {
            month: self._merge_month([entry for entry in entries if not is_delivery(entry)])
            for month, entries in by_month.items()
            if any(not is_delivery(entry) for entry in entries)
        }
        if deliveries:
            warnings.append(
                "Fuel oil and propane bills show deliveries, not the use in each month. The audit divides the deliveries "
                "between the months with the usual local weather, so the heating results are less accurate."
            )
            for part in spread_deliveries(deliveries, sorted(metered), building.lat, building.lng):
                metered[part.month] = _add_readings(metered[part.month], part) if part.month in metered else part
        return [metered[month] for month in sorted(metered)]

    def _merge_month(self, entries: list[NormalizedUtilityReading]) -> NormalizedUtilityReading:
        """Combine separate electric, gas and steam bills. For duplicate bills, keep the highest confidence."""

        def best(candidates: list[NormalizedUtilityReading]) -> NormalizedUtilityReading | None:
            # On equal confidence, the last one wins.
            return max(reversed(candidates), key=lambda entry: entry.confidence, default=None)

        other_fuel = best([entry for entry in entries if entry.kwh <= 0 and entry.other_fuels])
        entries = [entry for entry in entries if entry.kwh > 0 or not entry.other_fuels]
        combined = best([entry for entry in entries if entry.kwh > 0 and entry.therms > 0])
        electric = best([entry for entry in entries if entry.kwh > 0])
        gas = best([entry for entry in entries if entry.therms > 0])
        parts = [combined, other_fuel] if combined is not None else [electric, gas, other_fuel]
        found = [part for part in parts if part is not None]
        return reduce(_add_readings, found) if found else best(entries)

    def _add_coverage_warnings(self, readings: list[NormalizedUtilityReading], warnings: list[str]) -> None:
        missing = missing_calendar_months(reading.month for reading in readings)
        if missing:
            billed = 12 - len(missing)
            message = f"The bills cover {billed} of 12 calendar months. The yearly results include estimates for the other months."
            if billed < MIN_MONTHS_FOR_WEATHER_MODEL:
                message += (
                    " With so few months, the results are not reliable, and the audit cannot separate heating, cooling "
                    "and constant use. Upload more bills."
                )
            warnings.append(message)
        gas = "fuel" if any(reading.other_fuels for reading in readings) else "gas"
        for fuel, months in (
            ("electricity", [reading.month for reading in readings if reading.kwh <= 0]),
            (gas, [reading.month for reading in readings if reading.therms <= 0]),
        ):
            if months and len(months) < len(readings):
                warnings.append(f"The bills show no {fuel} use for {readable_months(months)}. Make sure that no bill is missing.")

    def _add_energy_intensity_warning(self, site_eui: float, warnings: list[str]) -> None:
        if LOWEST_USUAL_EUI <= site_eui <= HIGHEST_USUAL_EUI:
            return
        level = "very low" if site_eui < LOWEST_USUAL_EUI else "very high"
        warnings.append(
            f"The energy use of {site_eui:,.1f} kBtu/ft² is {level}. Make sure that the floor area is correct, "
            "and that the bills are for the full building and for this building only."
        )

    def _compute_site_eui(self, annual: list[AnnualMonth], building: BuildingProfile) -> float:
        total_energy = sum((reading.kwh * KWH_TO_KBTU) + (reading.therms * THERMS_TO_KBTU) for reading in annual)
        return total_energy / max(building.squareFeet, 1)

    def _build_analysis(
        self,
        building: BuildingProfile,
        readings: list[NormalizedUtilityReading],
        annual: list[AnnualMonth],
        weather,
        prism,
        anomalies: list[ChangepointSignal],
        peer,
        anomaly_months: set[str],
    ) -> AnalysisResults:
        flagged_months = {signal.month for signal in anomalies if signal.flagged}
        monthly_breakdown: list[MonthlyBreakdown] = []
        total_electricity = sum(row.kwh for row in annual)
        total_gas = sum(row.therms for row in annual)
        total_cost = sum(row.cost for row in annual)
        total_energy = total_electricity * KWH_TO_KBTU + total_gas * THERMS_TO_KBTU
        for reading in readings:
            electric_kbtu = reading.kwh * KWH_TO_KBTU
            gas_kbtu = reading.therms * THERMS_TO_KBTU
            total_kbtu = electric_kbtu + gas_kbtu
            monthly_breakdown.append(
                MonthlyBreakdown(
                    month=reading.month,
                    label=reading.month,
                    electricKbtu=round(electric_kbtu, 2),
                    gasKbtu=round(gas_kbtu, 2),
                    totalKbtu=round(total_kbtu, 2),
                    cost=reading.cost,
                    isAnomaly=reading.month in flagged_months,
                )
            )

        peak = max(monthly_breakdown, key=lambda row: row.totalKbtu)
        low = min(monthly_breakdown, key=lambda row: row.totalKbtu)
        seasonal_variation = peak.totalKbtu / max(low.totalKbtu, 1)

        modeled_months = [row.month for row in annual if row.month not in anomaly_months]
        weighted_rows = [(reading.month, reading.kwh * KWH_TO_KBTU, max(reading.confidence, 0.25)) for reading in readings]
        electric_prism = fit_prism_series(weighted_rows, weather, anomaly_months)
        gas_rows = [(reading.month, reading.therms * THERMS_TO_KBTU, max(reading.confidence, 0.25)) for reading in readings]
        gas_prism = fit_prism_series(gas_rows, weather, anomaly_months)

        electric_baseload, electric_heating, electric_cooling = estimate_prism_components(electric_prism, weather, modeled_months)
        gas_baseload, gas_heating, _gas_cooling = estimate_prism_components(gas_prism, weather, modeled_months)

        electric_actual = sum(row.kwh * KWH_TO_KBTU for row in annual if row.month in modeled_months)
        gas_actual = sum(row.therms * THERMS_TO_KBTU for row in annual if row.month in modeled_months)

        electric_baseload, electric_heating, electric_cooling = self._scale_components_to_total(
            electric_baseload,
            electric_heating,
            electric_cooling,
            electric_actual,
        )
        gas_baseload, gas_heating = self._scale_two_components_to_total(
            gas_baseload,
            gas_heating,
            gas_actual,
        )

        baseload_total = electric_baseload + gas_baseload
        heating_total = electric_heating + gas_heating
        cooling_total = electric_cooling
        assigned_total = baseload_total + heating_total + cooling_total
        # The model does not include unusual months, so the shares must not include them.
        modeled_energy = electric_actual + gas_actual
        baseload_total += max(0.0, modeled_energy - assigned_total)

        baseload_percent = (baseload_total / max(modeled_energy, 1)) * 100
        heating_percent = (heating_total / max(modeled_energy, 1)) * 100
        cooling_percent = (cooling_total / max(modeled_energy, 1)) * 100
        load_factor = self._load_factor(readings)
        site_eui = total_energy / max(building.squareFeet, 1)
        mix = fuel_mix(readings)
        grid_region = nearest_grid_region(building.lat, building.lng)
        excess_cost = max(0.0, (site_eui - peer.median_eui) * building.squareFeet * (total_cost / max(total_energy, 1)))
        annual_savings = min(total_cost * 0.30, excess_cost * 0.40)

        return AnalysisResults(
            totalElectricity=round(total_electricity, 2),
            totalGas=round(total_gas, 2),
            totalEnergy=round(total_energy, 2),
            totalCost=round(total_cost, 2),
            siteEUI=round(site_eui, 2),
            costPerSqFt=round(total_cost / max(building.squareFeet, 1), 2),
            electricIntensity=round(total_electricity / max(building.squareFeet, 1), 2),
            gasIntensity=round(total_gas / max(building.squareFeet, 1), 2),
            loadFactor=round(load_factor, 3) if load_factor is not None else None,
            monthlyBreakdown=monthly_breakdown,
            peakMonth=peak.label,
            lowestMonth=low.label,
            seasonalVariation=round(seasonal_variation, 2),
            estimatedBaseload=round(baseload_total / max(len(modeled_months), 1), 2),
            heatingPercent=round(max(0.0, heating_percent), 1),
            coolingPercent=round(max(0.0, cooling_percent), 1),
            baseloadPercent=round(max(0.0, baseload_percent), 1),
            annualSavingsOpportunity=round(max(total_cost * 0.12, annual_savings), 2),
            peerPercentile=peer.percentile,
            clusterLabel=peer.archetype_label,
            climateZone=peer.climate_zone,
            electricityEmissionsTons=round(electricity_tons(total_electricity, grid_region), 1),
            gasEmissionsTons=round(fuel_tons(total_gas, mix), 1),
            gridRegion=grid_region,
            anomalyCount=sum(1 for row in monthly_breakdown if row.isAnomaly),
            prism=prism,
            fuelMix={fuel: round(part, 3) for fuel, part in mix.items()} if set(mix) != {"gas"} else None,
            electricGasPriceRatio=round(electric_gas_price_ratio(readings), 3),
        )

    def _load_factor(self, readings: list[NormalizedUtilityReading]) -> float | None:
        """Average demand divided by peak demand, from the months that have a peak demand."""
        measured = [reading for reading in readings if reading.peak_kw]
        if not measured:
            return None
        average_kw = sum(reading.kwh for reading in measured) / (len(measured) * HOURS_PER_MONTH)
        load_factor = average_kw / max(reading.peak_kw for reading in measured)
        # A peak below the average is impossible, so the value on the bill is a different one, or was read wrongly.
        return load_factor if 0 < load_factor <= 1 else None

    def _scale_components_to_total(
        self,
        baseload: float,
        heating: float,
        cooling: float,
        actual_total: float,
    ) -> tuple[float, float, float]:
        modeled_total = baseload + heating + cooling
        if modeled_total <= 0 or actual_total <= 0:
            return 0.0, 0.0, 0.0
        scale = actual_total / modeled_total
        return baseload * scale, heating * scale, cooling * scale

    def _scale_two_components_to_total(
        self,
        baseload: float,
        heating: float,
        actual_total: float,
    ) -> tuple[float, float]:
        modeled_total = baseload + heating
        if modeled_total <= 0 or actual_total <= 0:
            return 0.0, 0.0
        scale = actual_total / modeled_total
        return baseload * scale, heating * scale


def _add_readings(first: NormalizedUtilityReading, second: NormalizedUtilityReading) -> NormalizedUtilityReading:
    """Add the bills of two different fuels for the same month."""

    def add_costs(index: int, has_energy: Callable[[NormalizedUtilityReading], bool]) -> float | None:
        costs = [fuel_costs(reading)[index] for reading in (first, second) if has_energy(reading)]
        return None if not costs or None in costs else round(sum(costs), 2)

    return first.model_copy(
        update={
            "kwh": round(first.kwh + second.kwh, 2),
            "therms": round(first.therms + second.therms, 2),
            "other_fuels": {
                fuel: round(first.other_fuels.get(fuel, 0) + second.other_fuels.get(fuel, 0), 2)
                for fuel in first.other_fuels | second.other_fuels
            },
            "peak_kw": first.peak_kw if first.peak_kw is not None else second.peak_kw,
            "cost": round(first.cost + second.cost, 2),
            "electric_cost": add_costs(0, lambda reading: reading.kwh > 0),
            "gas_cost": add_costs(1, lambda reading: reading.therms > 0),
            "confidence": min(first.confidence, second.confidence),
            "warnings": list(dict.fromkeys(first.warnings + second.warnings)),
            "source_document_ids": list(dict.fromkeys(first.source_document_ids + second.source_document_ids)),
        }
    )
