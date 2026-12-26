"use client";

import React, { useCallback, useEffect, useEffectEvent, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Map, { Marker } from "@vis.gl/react-maplibre";
import "maplibre-gl/dist/maplibre-gl.css";
import { Check } from "lucide-react";

import { useAudit } from "@/context/AuditContext";
import { FileUpload } from "@/components/ui/FileUpload";
import { LoadingPipeline } from "@/components/ui/LoadingPipeline";
import { MonthlyNumbers } from "@/components/ui/MonthlyNumbers";
import { MapUnavailable } from "@/components/visualization/MapUnavailable";
import { MAP_STYLE_LIGHT } from "@/lib/map-config";
import type { AuditResultsBundle, AuditStatus } from "@/lib/audit-api";
import { checkStep, NUMBER_FIELDS, parseWholeNumber, type NumberFieldName } from "@/lib/audit-form";
import { waitForAudit } from "@/lib/audit-polling";
import { messageForError, requestJson, VisitorError } from "@/lib/audit-request";
import { forgetFormDraft, loadFormDraft, saveFormDraft } from "@/lib/form-draft";
import { forgetRunningAudit, getRunningAuditId, saveRunningAuditId } from "@/lib/saved-audit";
import { monthKey, readTypedMonths, yearEndingWith, type TypedMonth } from "@/lib/typed-readings";

const steps = ["Building", "Details", "Systems", "Bills"];

const billSources = [
  { id: "files", label: "Upload the bills" },
  { id: "typed", label: "Type the numbers" },
] as const;

const buildingTypes = [
  { value: "office", label: "Office" },
  { value: "university", label: "College / University" },
  { value: "lab", label: "Laboratory" },
  { value: "retail", label: "Retail Store" },
  { value: "multifamily", label: "Multifamily Housing" },
  { value: "hospital", label: "Hospital / Healthcare" },
  { value: "k12_school", label: "K-12 School" },
  { value: "warehouse", label: "Warehouse" },
  { value: "other", label: "Other" },
];

const hvacTypes = [
  { value: "packaged_rtu", label: "Packaged rooftop units" },
  { value: "chiller_boiler", label: "Central chiller / boiler plant" },
  { value: "vav", label: "VAV system" },
  { value: "vrf", label: "VRF / heat pump" },
  { value: "split", label: "Split systems" },
  { value: "unknown", label: "Not sure" },
];

const lightingTypes = [
  { value: "led", label: "Mostly LED" },
  { value: "fluorescent", label: "Mostly fluorescent" },
  { value: "mixed", label: "Mixed lighting" },
];

type LocationSuggestion = {
  id: string;
  name: string;
  full_address: string;
  place_formatted: string;
  feature_type: string;
  center: [number, number];
};

const SEARCH_FAILED = "The address search did not answer. Check your internet connection, then try again.";

const stageToIndex: Record<AuditStatus["stage"], number> = {
  created: 0,
  queued: 0,
  ocr: 1,
  normalize: 1,
  weather: 2,
  analytics: 2,
  diagnostics: 3,
  recommendations: 3,
  report: 3,
  completed: 4,
  needs_review: 4,
  failed: 4,
};

export default function AuditWizard() {
  const router = useRouter();
  const { startAddress, setStartAddress, buildingInfo, setBuildingInfo, setAuditId, setAuditResults } = useAudit();

  const [activeStep, setActiveStep] = useState(0);
  const [addressSearch, setAddressSearch] = useState(startAddress || buildingInfo.address);
  const [locationSuggestions, setLocationSuggestions] = useState<LocationSuggestion[]>([]);
  const [isSearchingLocation, setIsSearchingLocation] = useState(startAddress !== "");
  const [locationError, setLocationError] = useState("");
  const [mapFailed, setMapFailed] = useState(false);
  const [files, setFiles] = useState<File[]>([]);
  const [billSource, setBillSource] = useState<(typeof billSources)[number]["id"]>("files");
  const [lastBillMonth, setLastBillMonth] = useState(() => monthKey(new Date(), -1));
  const [typedValues, setTypedValues] = useState<Record<string, TypedMonth>>({});
  const typedMonths = yearEndingWith(lastBillMonth);
  const typed = readTypedMonths(typedMonths, typedValues);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [analysisStage, setAnalysisStage] = useState(0);
  const [analysisError, setAnalysisError] = useState("");
  // The audit that can still be running, although the service does not answer.
  const [lostAuditId, setLostAuditId] = useState<string | null>(null);
  const isOpenRef = useRef(false);
  const hasStartedRef = useRef(false);
  const [isFormReady, setIsFormReady] = useState(false);
  const [showStepError, setShowStepError] = useState(false);
  const skipNextAutocompleteRef = useRef(addressSearch !== "");
  const cancelAutocompleteRef = useRef<() => void>(() => {});
  const stepHeadingRef = useRef<HTMLHeadingElement>(null);
  const addressInputRef = useRef<HTMLInputElement>(null);
  const suggestionListRef = useRef<HTMLUListElement>(null);

  // `submitted`: the visitor pushed the button. Some search services do not permit searches during typing.
  const searchLocations = async (query: string, submitted: boolean, signal?: AbortSignal) => {
    const parameters = new URLSearchParams({ query, ...(submitted && { submitted: "1" }) });
    const response = await fetch(`/api/geocode?${parameters}`, {
      signal,
      cache: "no-store",
    });
    // A proxy can answer with an HTML error page.
    const data = await response.json().catch(() => null);

    if (!response.ok || data === null) {
      throw new VisitorError(data?.error || SEARCH_FAILED);
    }

    return (data.features ?? []) as LocationSuggestion[];
  };

  const selectLocation = (feature: LocationSuggestion) => {
    skipNextAutocompleteRef.current = true;
    setAddressSearch(feature.full_address);
    setLocationSuggestions([]);
    setIsSearchingLocation(false);
    setLocationError("");
    setBuildingInfo({
      address: feature.full_address,
      lng: feature.center[0],
      lat: feature.center[1],
    });
  };

  useEffect(() => {
    const query = addressSearch.trim();

    if (skipNextAutocompleteRef.current) {
      skipNextAutocompleteRef.current = false;
      return;
    }

    if (query.length < 3) {
      return;
    }

    const controller = new AbortController();
    const timeoutId = window.setTimeout(async () => {
      try {
        setLocationSuggestions(await searchLocations(query, false, controller.signal));
      } catch {
        // The button searches one more service, so a failure here is not an error for the visitor.
        if (!controller.signal.aborted) {
          setLocationSuggestions([]);
        }
      }
    }, 400);

    const cancel = () => {
      controller.abort();
      window.clearTimeout(timeoutId);
    };
    cancelAutocompleteRef.current = cancel;
    return cancel;
  }, [addressSearch]);

  const handleGeocode = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!addressSearch.trim()) {
      return;
    }

    // A late answer to the typed text must not replace the answer to the button.
    cancelAutocompleteRef.current();
    setLocationError("");
    setIsSearchingLocation(true);
    await findAddress(addressSearch.trim());
  };

  const findAddress = async (address: string) => {
    try {
      const features = await searchLocations(address, true);

      if (features.length === 1) {
        selectLocation(features[0]);
        return;
      }

      setLocationSuggestions(features);
      setLocationError(
        features.length > 1
          ? "Select your building in the list."
          : "No address found. Type the street number, the street, and the city.",
      );
    } catch (error) {
      setLocationError(error instanceof VisitorError ? error.message : SEARCH_FAILED);
    } finally {
      setIsSearchingLocation(false);
    }
  };

  // The visitor typed the address on the home page.
  const findStartAddress = useEffectEvent(() => {
    if (startAddress) {
      setStartAddress("");
      void findAddress(startAddress);
    }
  });
  useEffect(() => findStartAddress(), []);

  // The page loads again, or the visitor comes back from a different page.
  const restoreForm = useEffectEvent(() => {
    // A new address from the home page starts a new form.
    const draft = startAddress ? null : loadFormDraft();
    void Promise.resolve().then(() => {
      if (draft) {
        skipNextAutocompleteRef.current = true;
        setAddressSearch(draft.addressSearch);
        setBuildingInfo(draft.building);
        setBillSource(draft.billSource);
        setLastBillMonth(draft.lastBillMonth);
        setTypedValues(draft.typedValues);
        setActiveStep(draft.step);
      }
      setIsFormReady(true);
    });
  });
  useEffect(() => restoreForm(), []);

  useEffect(() => {
    // After the audit, `buildingInfo` is the building of the results, not the typed form.
    if (isFormReady && !isSubmitting) {
      saveFormDraft({ step: activeStep, addressSearch, building: buildingInfo, billSource, lastBillMonth, typedValues });
    }
  }, [isFormReady, isSubmitting, activeStep, addressSearch, buildingInfo, billSource, lastBillMonth, typedValues]);

  const followAudit = useCallback(async (auditId: string) => {
    setLostAuditId(null);
    try {
      await waitForAudit({
        getStatus: () => requestJson<AuditStatus>(`/api/audits/${auditId}/status`, { cache: "no-store" }),
        onStatus: (status) => setAnalysisStage(stageToIndex[status.stage]),
      });
      const results = await requestJson<AuditResultsBundle>(`/api/audits/${auditId}/results`, { cache: "no-store" });
      // The visitor went to a different page. The audit opens when they come back.
      if (!isOpenRef.current) {
        return;
      }
      forgetRunningAudit();
      forgetFormDraft();
      setAuditResults(results);
      setAnalysisStage(4);
      setTimeout(() => {
        router.push("/results");
      }, 900);
    } catch (error) {
      if (error instanceof VisitorError && error.temporary) {
        setLostAuditId(auditId);
        return;
      }
      // The visitor went to a different page. The message shows when they come back.
      if (!isOpenRef.current) {
        return;
      }
      forgetRunningAudit();
      setAnalysisError(messageForError(error));
      setIsSubmitting(false);
    }
  }, [router, setAnalysisError, setAuditResults]);

  useEffect(() => {
    // React runs this two times in development.
    const isFirstRun = !hasStartedRef.current;
    hasStartedRef.current = true;
    isOpenRef.current = true;
    const auditId = getRunningAuditId();
    if (isFirstRun && auditId) {
      // The page loads again while an audit runs.
      void Promise.resolve().then(() => {
        setIsSubmitting(true);
        setAnalysisStage(1);
        return followAudit(auditId);
      });
    }
    return () => {
      isOpenRef.current = false;
    };
  }, [followAudit]);

  const runFullAnalysis = async () => {
    const firstWrongStep = steps.findIndex((_, step) => checkStep(buildingInfo, step).message !== "");
    if (firstWrongStep !== -1) {
      goToStep(firstWrongStep);
      setShowStepError(true);
      return;
    }

    if (billSource === "typed" && typed.message) {
      setShowStepError(true);
      return;
    }
    if (billSource === "files" && files.length === 0) {
      setAnalysisError("Upload one utility bill or more before you run the audit.");
      return;
    }

    setIsSubmitting(true);
    setAnalysisStage(0);
    setAnalysisError("");

    try {
      const { audit_id: auditId } = await requestJson<{ audit_id: string }>("/api/audits", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ building: buildingInfo }),
      });
      setAuditId(auditId);

      setAnalysisStage(1);
      if (billSource === "typed") {
        // This also starts the audit.
        await requestJson(`/api/audits/${auditId}/readings/review`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            readings: typed.readings.map(({ month, kwh, therms, cost }) => ({ month, kwh, therms, cost, confidence: 1 })),
          }),
        });
      } else {
        const uploadFormData = new FormData();
        files.forEach((file) => uploadFormData.append("files", file));
        await requestJson(`/api/audits/${auditId}/files`, { method: "POST", body: uploadFormData });
        await requestJson(`/api/audits/${auditId}/run`, { method: "POST" });
      }

      saveRunningAuditId(auditId);
      void followAudit(auditId);
    } catch (error) {
      setAnalysisError(messageForError(error));
      setIsSubmitting(false);
    }
  };

  const goToStep = (step: number) => {
    setShowStepError(false);
    setAnalysisError("");
    setActiveStep(step);
    // Moves the keyboard and the screen reader to the new step.
    requestAnimationFrame(() => stepHeadingRef.current?.focus());
  };

  // The message goes away by itself when the visitor corrects the field.
  const { message: stepMessage, invalidFields } = checkStep(buildingInfo, activeStep);
  const showInvalid = (field: string) => showStepError && invalidFields.includes(field);
  const stepError = showStepError ? stepMessage || (activeStep === 3 && billSource === "typed" ? typed.message : "") : "";

  const continueToNextStep = () => {
    if (stepMessage) {
      setShowStepError(true);
      return;
    }
    goToStep(activeStep + 1);
  };

  /** Arrow keys move between the address field and the list. Escape closes the list. */
  const handleSuggestionKeys = (event: React.KeyboardEvent) => {
    const options = Array.from(suggestionListRef.current?.querySelectorAll("button") ?? []);
    if (options.length === 0) {
      return;
    }

    if (event.key === "Escape") {
      event.preventDefault();
      setLocationSuggestions([]);
      addressInputRef.current?.focus();
      return;
    }

    const current = options.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === "ArrowDown") {
      event.preventDefault();
      options[Math.min(current + 1, options.length - 1)].focus();
    } else if (event.key === "ArrowUp" && current !== -1) {
      event.preventDefault();
      (current === 0 ? addressInputRef.current : options[current - 1])?.focus();
    }
  };

  if (lostAuditId) {
    return (
      <main className="mx-auto max-w-2xl px-5 py-16 sm:px-8 lg:py-24">
        <div role="alert">
          <h1 className="title">The audit service does not answer</h1>
          <p className="mt-4 text-lg text-body">Your audit can still be running. Check your internet connection, then try again.</p>
        </div>
        <button type="button" className="btn-primary mt-8" onClick={() => void followAudit(lostAuditId)}>
          Try again
        </button>
      </main>
    );
  }

  if (isSubmitting) {
    return (
      <main className="mx-auto max-w-2xl px-5 py-16 sm:px-8 lg:py-24">
        <h1 className="title">Your audit is running</h1>
        <p className="mt-4 text-lg text-body">This can take a few minutes. After the bills are sent, you can close this page and come back later in the same browser.</p>
        <div className="mt-12">
          <LoadingPipeline
            activeStageIdx={analysisStage}
            stages={[
              "Create the audit",
              "Read the bills",
              "Compare with the weather and with similar buildings",
              "Find upgrades and write the report",
              "Open the results",
            ]}
          />
        </div>
      </main>
    );
  }

  const stepTitles = ["Where is the building?", "Describe the building", "What systems does it have?", "Add your utility bills"];
  const labelFor = (options: Array<{ value: string; label: string }>, value: string) =>
    options.find((option) => option.value === value)?.label;

  return (
    <main className="mx-auto max-w-[80rem] px-5 pb-24 pt-8 sm:px-8 lg:pt-12">
      <ol className="grid grid-cols-4 gap-2 sm:gap-4" aria-label="Steps">
        {steps.map((step, index) => {
          const isActive = activeStep === index;
          const isDone = activeStep > index;
          return (
            <li key={step}>
              <button
                type="button"
                onClick={() => goToStep(index)}
                disabled={index > activeStep}
                aria-current={isActive ? "step" : undefined}
                className={[
                  "flex w-full items-center gap-1.5 border-t-4 pt-3 text-left text-sm sm:text-base",
                  isActive ? "border-heat font-semibold" : isDone ? "cursor-pointer border-ink hover:underline" : "border-line text-muted",
                ].join(" ")}
              >
                {step}
                {isDone && <Check className="h-4 w-4 shrink-0" aria-label="complete" />}
              </button>
            </li>
          );
        })}
      </ol>

      <div className="mt-12 grid items-start gap-x-20 gap-y-14 lg:mt-16 lg:grid-cols-[minmax(0,1fr)_19rem]">
        <div>
          <h1 ref={stepHeadingRef} tabIndex={-1} className="title outline-none">
            {stepTitles[activeStep]}
          </h1>

          {activeStep === 0 && (
            <div className="mt-4" onKeyDown={handleSuggestionKeys}>
              <p className="max-w-xl text-lg text-body">
                Type the street address or the name of the building, then push Search and select it in the list.
              </p>

              <form onSubmit={handleGeocode} className="mt-8 flex flex-col gap-3 sm:flex-row">
                <input
                  ref={addressInputRef}
                  type="text"
                  value={addressSearch}
                  onChange={(event) => {
                    skipNextAutocompleteRef.current = false;
                    setAddressSearch(event.target.value);
                    if (buildingInfo.address) {
                      // The text no longer names the selected building, so the audit must not use that building.
                      setBuildingInfo({ address: "", lat: 0, lng: 0 });
                    }
                    if (event.target.value.trim().length < 3) {
                      setLocationSuggestions([]);
                      setIsSearchingLocation(false);
                    }
                    setLocationError("");
                    setShowStepError(false);
                  }}
                  aria-label="Address or name of the building"
                  aria-invalid={showInvalid("address")}
                  autoComplete="off"
                  placeholder="For example, 233 S Wacker Dr, Chicago"
                  className="field flex-1"
                />
                <button type="submit" className="btn-secondary sm:w-36" disabled={isSearchingLocation}>
                  {isSearchingLocation ? "Searching" : "Search"}
                </button>
              </form>

              <p role="status" className="sr-only">
                {locationSuggestions.length > 0 &&
                  `${locationSuggestions.length} found. Use the arrow keys to select your building.`}
              </p>

              {locationSuggestions.length > 0 && (
                <ul ref={suggestionListRef} className="panel mt-3 overflow-hidden py-1.5" aria-label="Buildings found">
                  {locationSuggestions.map((feature, index) => (
                    <li key={`${feature.id}-${index}`}>
                      <button
                        type="button"
                        onClick={() => {
                          setShowStepError(false);
                          selectLocation(feature);
                          // The list closes, so the keyboard goes back to the field.
                          addressInputRef.current?.focus();
                        }}
                        className="w-full cursor-pointer px-4 py-3 text-left hover:bg-page focus-visible:-outline-offset-2"
                      >
                        <span className="block font-semibold">{feature.name || feature.full_address}</span>
                        <span className="block text-body">{feature.full_address}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}

              <p className="mt-3 text-sm text-body">
                Address data ©{" "}
                <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer" className="underline">
                  OpenStreetMap contributors
                </a>
              </p>

              {locationError && (
                <p role="status" className="mt-3 text-heat-text">
                  {locationError}
                </p>
              )}

              {buildingInfo.lat !== 0 && (
                <div className="panel mt-6 overflow-hidden">
                  <div className="relative h-80">
                    <Map
                      key={`${buildingInfo.lng},${buildingInfo.lat}`}
                      initialViewState={{
                        longitude: buildingInfo.lng,
                        latitude: buildingInfo.lat,
                        zoom: 16,
                        pitch: 42,
                      }}
                      mapStyle={MAP_STYLE_LIGHT}
                      onLoad={() => setMapFailed(false)}
                      onError={(event) => {
                        console.error("Map error:", event.error);
                        // One missing tile is not a problem. A style that did not load is.
                        if (!event.target.isStyleLoaded()) {
                          setMapFailed(true);
                        }
                      }}
                    >
                      <Marker longitude={buildingInfo.lng} latitude={buildingInfo.lat} color="#ff5b1f" />
                    </Map>
                    {mapFailed && <MapUnavailable />}
                  </div>
                  <p className="flex items-center gap-3 p-4">
                    <Check className="h-5 w-5 shrink-0" aria-hidden />
                    <span>
                      <span className="sr-only">Selected: </span>
                      {buildingInfo.address}
                    </span>
                  </p>
                </div>
              )}
            </div>
          )}

          {activeStep === 1 && (
            <div className="mt-4">
              <p className="max-w-xl text-lg text-body">An estimate is fine. You can change it later.</p>
              <div className="mt-8 grid gap-x-6 gap-y-6 sm:grid-cols-2">
                <FormField label="Main use">
                  <select
                    value={buildingInfo.buildingType}
                    onChange={(event) => setBuildingInfo({ buildingType: event.target.value })}
                    className="field"
                  >
                    {buildingTypes.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </FormField>
                <NumberField
                  label="Floor area"
                  unit="square feet, all floors"
                  name="squareFeet"
                  value={buildingInfo.squareFeet}
                  invalid={showInvalid("squareFeet")}
                  onChange={(squareFeet) => setBuildingInfo({ squareFeet })}
                />
                <NumberField
                  label="Year of construction"
                  name="yearBuilt"
                  value={buildingInfo.yearBuilt}
                  invalid={showInvalid("yearBuilt")}
                  onChange={(yearBuilt) => setBuildingInfo({ yearBuilt })}
                />
                <NumberField
                  label="Number of floors"
                  name="floors"
                  value={buildingInfo.floors}
                  invalid={showInvalid("floors")}
                  onChange={(floors) => setBuildingInfo({ floors })}
                />
                <NumberField
                  label="Opening hours"
                  unit="hours each week"
                  name="operatingHours"
                  value={buildingInfo.operatingHours}
                  invalid={showInvalid("operatingHours")}
                  onChange={(operatingHours) => setBuildingInfo({ operatingHours })}
                />
                <NumberField
                  label="Usual occupancy"
                  unit="% of capacity"
                  name="occupancy"
                  value={buildingInfo.occupancy}
                  invalid={showInvalid("occupancy")}
                  onChange={(occupancy) => setBuildingInfo({ occupancy })}
                />
              </div>
            </div>
          )}

          {activeStep === 2 && (
            <div className="mt-4">
              <p className="max-w-xl text-lg text-body">
                This helps to find the cause of high energy use. If you do not know the heating and cooling type, select
                &ldquo;Not sure&rdquo;.
              </p>
              <div className="mt-8 grid gap-x-6 gap-y-6 sm:grid-cols-2">
                <FormField label="Heating and cooling">
                  <select
                    value={buildingInfo.hvacType}
                    onChange={(event) => setBuildingInfo({ hvacType: event.target.value })}
                    className="field"
                  >
                    {hvacTypes.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </FormField>
                <FormField label="Lighting">
                  <select
                    value={buildingInfo.lightingType}
                    onChange={(event) => setBuildingInfo({ lightingType: event.target.value })}
                    className="field"
                  >
                    {lightingTypes.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </FormField>
              </div>

              <label className="mt-8 flex cursor-pointer items-start gap-3">
                <input
                  type="checkbox"
                  checked={buildingInfo.hasRenovations}
                  onChange={(event) => setBuildingInfo({ hasRenovations: event.target.checked })}
                  className="mt-1 h-5 w-5 shrink-0 accent-[var(--ink)]"
                />
                <span>
                  <span className="font-semibold">Large renovation in the last 5 years</span>
                  <span className="mt-1 block text-body">
                    For example, new heating or cooling equipment, a new roof, or new windows.
                  </span>
                </span>
              </label>
            </div>
          )}

          {activeStep === 3 && (
            <div className="mt-4">
              <p className="max-w-xl text-lg text-body">
                Add the bills for electricity, gas, fuel oil, propane and steam. Twelve months give the best result, but you can start with fewer.
              </p>
              <fieldset className="mb-8 mt-6">
                <legend className="font-semibold">How do you want to add them?</legend>
                <div className="mt-2 flex flex-wrap gap-x-8">
                  {billSources.map((source) => (
                    <label key={source.id} className="flex cursor-pointer items-center gap-2.5 py-2.5">
                      <input
                        type="radio"
                        name="bill-source"
                        className="h-5 w-5 accent-[var(--ink)]"
                        checked={billSource === source.id}
                        onChange={() => {
                          setBillSource(source.id);
                          setShowStepError(false);
                          setAnalysisError("");
                        }}
                      />
                      {source.label}
                    </label>
                  ))}
                </div>
              </fieldset>
              {billSource === "files" ? (
                <>
                  <FileUpload
                    files={files}
                    onFilesChange={(changed) => {
                      setFiles(changed);
                      // The message was about the files from before.
                      setAnalysisError("");
                    }}
                    maxFiles={24}
                  />
                  <p className="mt-7 max-w-xl text-body">
                    Architec uses your bills only for this audit. They are not used to train public models.
                  </p>
                </>
              ) : (
                <>
                  <MonthlyNumbers
                    months={typedMonths}
                    values={typedValues}
                    invalidFields={showStepError ? typed.invalidFields : []}
                    onLastMonthChange={setLastBillMonth}
                    onValuesChange={setTypedValues}
                  />
                  <p className="mt-4 max-w-xl text-body">
                    For fuel oil, propane or steam, send the bill files.
                  </p>
                </>
              )}
            </div>
          )}

          {(stepError || analysisError) && (
            <p role="alert" className="mt-8 rounded-md bg-heat-soft px-4 py-3 text-heat-text">
              {stepError || analysisError}
            </p>
          )}

          <div className="mt-10 flex flex-wrap gap-3">
            {activeStep < steps.length - 1 ? (
              <button type="button" onClick={continueToNextStep} className="btn-primary min-w-36">
                Continue
              </button>
            ) : (
              <button type="button" onClick={runFullAnalysis} className="btn-primary min-w-36">
                Run the audit
              </button>
            )}
            {activeStep > 0 && (
              <button type="button" onClick={() => goToStep(activeStep - 1)} className="btn-secondary">
                Back
              </button>
            )}
          </div>
        </div>

        {activeStep > 0 && (
          <aside aria-labelledby="summary" className="hidden lg:block">
            <h2 id="summary" className="font-semibold">
              Your building
            </h2>
            <dl className="mt-4 space-y-4">
              <SummaryItem label="Address" value={buildingInfo.address} />
              <SummaryItem label="Main use" value={labelFor(buildingTypes, buildingInfo.buildingType)} />
              <SummaryItem
                label="Floor area"
                value={buildingInfo.squareFeet ? `${buildingInfo.squareFeet.toLocaleString("en-US")} sq ft` : undefined}
              />
              <SummaryItem label="Year of construction" value={buildingInfo.yearBuilt || undefined} />
              {activeStep > 1 && (
                <>
                  <SummaryItem label="Heating and cooling" value={labelFor(hvacTypes, buildingInfo.hvacType)} />
                  <SummaryItem label="Lighting" value={labelFor(lightingTypes, buildingInfo.lightingType)} />
                </>
              )}
            </dl>
          </aside>
        )}
      </div>
    </main>
  );
}

function FormField({ label, unit, children }: { label: string; unit?: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block font-semibold">
        {label}
        {unit && <span className="font-normal text-muted"> ({unit})</span>}
      </span>
      {children}
    </label>
  );
}

function NumberField({
  label,
  unit,
  name,
  value,
  invalid,
  onChange,
}: {
  label: string;
  unit?: string;
  name: NumberFieldName;
  value: number;
  invalid: boolean;
  onChange: (value: number) => void;
}) {
  return (
    <FormField label={label} unit={unit}>
      <input
        type="number"
        inputMode="numeric"
        min={NUMBER_FIELDS[name].min}
        max={NUMBER_FIELDS[name].max}
        value={value || ""}
        aria-invalid={invalid}
        onChange={(event) => onChange(parseWholeNumber(event.target.value))}
        className="field tabular"
      />
    </FormField>
  );
}

function SummaryItem({ label, value }: { label: string; value: string | number | undefined }) {
  return (
    <div>
      <dt className="text-sm text-muted">{label}</dt>
      <dd>{value ?? "Not given yet"}</dd>
    </div>
  );
}
