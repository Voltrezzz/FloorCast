import { TrafficEditor } from "./TrafficEditor";
import { SensorEditor } from "./Sensors";
import { useState } from "react";
import { LearningEditor } from "./Forecast";
import { FleetEditor } from "./FleetEditor";
import { ParkingEditor } from "./ParkingEditor";
import { Numeric } from "./Numeric";
import {
  categories,
  type FloorConfig,
  type Scenario,
  type View,
} from "./session";

const maxScenarioBytes = 32_768;

const purposes = [
  "Lobby",
  "Residential",
  "Parking",
  "Reception",
  "Workspace",
  "Retail",
  "Canteen",
  "Cafeteria",
  "Conference hall",
  "Hospital ward",
  "Diagnostics",
  "Operating theatre",
  "Emergency department",
  "Staff-only floor",
  "Cinema",
  "Gym",
  "Hotel rooms",
  "Classroom",
  "Custom",
];

export function ScenarioEditor({
  view,
  disabled,
  error,
  apply,
}: {
  view: View;
  disabled: boolean;
  error: string;
  apply: (revision: number, scenario: unknown) => Promise<void>;
}) {
  const [loading, setLoading] = useState(false);
  const [preset, setPreset] = useState(view.scenario.building.category);
  async function loadPreset() {
    setLoading(true);
    setFileError("");
    try {
      const response = await fetch("/api/presets/" + preset);
      if (!response.ok) throw new Error();
      setDraft(await response.json());
    } catch {
      setFileError("Could not load this preset. Try again.");
    } finally {
      setLoading(false);
    }
  }
  const [draft, setDraft] = useState(view.scenario);
  const [revision] = useState(view.revision);
  const [fileError, setFileError] = useState("");
  const { building, demand } = draft;
  function updateBuilding(changes: Partial<Scenario["building"]>) {
    setDraft((current) => ({
      ...current,
      ...(changes.cars?.length === 0 && {
        demand: {
          ...current.demand,
          medical_share: 0,
          staff_share: 0,
          urgent_share: 0,
        },
      }),
      building: {
        ...current.building,
        ...changes,
        ...(changes.floors && {
          cars: (changes.cars ?? current.building.cars).map((c) => ({
            ...c,
            floors:
              c.floors?.filter((n) =>
                changes.floors!.some((f) => f.number === n),
              ) ?? null,
            start: changes.floors!.some((f) => f.number === c.start)
              ? c.start
              : 0,
          })),
        }),
      },
    }));
  }
  function updateDemand(changes: Partial<Scenario["demand"]>) {
    setDraft((current) => ({
      ...current,
      demand: { ...current.demand, ...changes },
    }));
  }
  function editFloor(number: number, changes: Partial<FloorConfig>) {
    updateBuilding({
      floors: building.floors.map((floor) =>
        floor.number === number ? { ...floor, ...changes } : floor,
      ),
    });
  }
  const lowest = building.floors[0].number;
  const highest = building.floors.at(-1)!.number;
  return (
    <form
      className="scenario-editor"
      inert={loading}
      onSubmit={(event) => {
        event.preventDefault();
        setFileError("");
        void apply(revision, draft);
      }}
    >
      <div className="editor-row">
        <button
          type="button"
          onClick={async (event) => {
            if (!event.currentTarget.form?.reportValidity()) return;
            setLoading(true);
            setFileError("");
            try {
              const response = await fetch("/api/config/validate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(draft),
              });
              const data = await response.json();
              if (!response.ok) {
                const issue = data.detail?.[0];
                const field = issue?.loc?.slice(1).join(".");
                setFileError(
                  issue?.msg
                    ? [field, issue.msg].filter(Boolean).join(" · ")
                    : "Could not validate the configuration.",
                );
                return;
              }
              const file = new Blob([JSON.stringify(data)], {
                type: "application/json",
              });
              if (file.size > maxScenarioBytes) {
                setFileError("Configuration files must be 32 KB or smaller.");
                return;
              }
              const url = URL.createObjectURL(file);
              const link = document.createElement("a");
              link.href = url;
              link.download = "floorcast-scenario.json";
              link.click();
              window.setTimeout(() => URL.revokeObjectURL(url), 1000);
            } catch {
              setFileError(
                "Could not validate the configuration. Check the connection and try again.",
              );
            } finally {
              setLoading(false);
            }
          }}
        >
          Export JSON
        </button>
        <label className="import">
          Import JSON and restart
          <input
            aria-label="Import JSON and restart"
            type="file"
            accept=".json,application/json"
            disabled={disabled}
            onChange={async (event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (!file) return;
              setFileError("");
              try {
                if (file.size > maxScenarioBytes)
                  throw new Error(
                    "Configuration files must be 32 KB or smaller.",
                  );
                await apply(revision, JSON.parse(await file.text()));
              } catch (error) {
                setFileError(
                  error instanceof Error
                    ? error.message
                    : "Could not read configuration.",
                );
              }
            }}
          />
        </label>
        <span>Revision {revision}</span>
      </div>
      <fieldset>
        <legend>Building</legend>
        <div className="editor-row">
          <label>
            Building preset
            <select
              value={preset}
              disabled={loading}
              onChange={(e) => setPreset(e.target.value as typeof preset)}
            >
              {Object.entries(categories).map(([key, name]) => (
                <option key={key} value={key}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            disabled={disabled || loading}
            onClick={loadPreset}
          >
            {loading ? "Loading…" : "Load preset"}
          </button>
        </div>
        <p className="detail">
          Loading replaces the editor draft. Apply to start the run.
        </p>
        <label>
          Category
          <select
            value={building.category}
            onChange={(e) =>
              updateBuilding({ category: e.target.value as typeof preset })
            }
          >
            {Object.entries(categories).map(([key, name]) => (
              <option key={key} value={key}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Name
          <input
            required
            maxLength={48}
            value={building.name}
            onChange={(event) => updateBuilding({ name: event.target.value })}
          />
        </label>
        <div className="editor-grid">
          <Numeric
            label="Floor height (cm)"
            min={300}
            max={600}
            value={building.floor_height_cm}
            change={(floor_height_cm) => updateBuilding({ floor_height_cm })}
          />
          {!building.cars.length && (
            <>
              {" "}
              <Numeric
                label="Cabin capacity"
                min={1}
                max={24}
                value={building.capacity}
                change={(capacity) => updateBuilding({ capacity })}
              />
              <Numeric
                label="Travel per floor (ms)"
                min={500}
                max={15000}
                value={building.floor_ms}
                change={(floor_ms) => updateBuilding({ floor_ms })}
              />
            </>
          )}
          {(
            [
              ["open_ms", "Door open (ms)"],
              ["dwell_ms", "Door dwell (ms)"],
              ["close_ms", "Door close (ms)"],
            ] as const
          ).map(([key, label]) => (
            <Numeric
              key={key}
              label={label}
              min={200}
              max={10000}
              value={building[key]}
              change={(value) => updateBuilding({ [key]: value })}
            />
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend>Floors</legend>
        <div className="editor-row">
          <button
            type="button"
            disabled={building.floors.length >= 20 || lowest <= -5}
            onClick={() =>
              updateBuilding({
                floors: [
                  { number: lowest - 1, purpose: "Parking", occupants: 0 },
                  ...building.floors,
                ],
              })
            }
          >
            Add basement
          </button>
          <button
            type="button"
            disabled={building.floors.length >= 20 || highest >= 24}
            onClick={() =>
              updateBuilding({
                floors: [
                  ...building.floors,
                  {
                    number: highest + 1,
                    purpose: "Residential",
                    occupants: 24,
                  },
                ],
              })
            }
          >
            Add upper floor
          </button>
        </div>
        <datalist id="floor-purposes">
          {purposes.map((purpose) => (
            <option key={purpose} value={purpose} />
          ))}
        </datalist>
        {building.floors.toReversed().map((floor) => (
          <div key={floor.number} className="floor-editor">
            <strong>L{floor.number}</strong>
            <label>
              Purpose
              <input
                aria-label={"L" + floor.number + " purpose"}
                required
                list="floor-purposes"
                maxLength={48}
                value={floor.purpose}
                onChange={(event) =>
                  editFloor(floor.number, { purpose: event.target.value })
                }
              />
            </label>
            <Numeric
              label="Estimated occupants"
              min={0}
              max={500}
              value={floor.occupants}
              change={(occupants) => editFloor(floor.number, { occupants })}
            />
            {(floor.number === lowest || floor.number === highest) &&
              floor.number !== 0 &&
              building.floors.length > 2 && (
                <button
                  type="button"
                  aria-label={"Remove L" + floor.number}
                  onClick={() =>
                    updateBuilding({
                      floors: building.floors.filter(
                        (item) => item.number !== floor.number,
                      ),
                    })
                  }
                >
                  Remove
                </button>
              )}
          </div>
        ))}
      </fieldset>
      <FleetEditor building={building} update={updateBuilding} />
      <fieldset>
        <legend>Demand</legend>
        <label>
          Mode
          <select
            value={demand.mode}
            onChange={(event) =>
              updateDemand({
                mode: event.target.value as Scenario["demand"]["mode"],
              })
            }
          >
            <option value="manual">Manual</option>
            <option value="automatic">Automatic</option>
            <option value="hybrid">Hybrid</option>
          </select>
        </label>
        <div className="editor-grid">
          <label>
            Start (building time)
            <input
              required
              type="datetime-local"
              value={demand.starts_at}
              onChange={(event) =>
                updateDemand({ starts_at: event.target.value })
              }
            />
          </label>
          {demand.mode !== "manual" && (
            <>
              <Numeric
                label="Seed"
                min={0}
                max={4294967295}
                value={demand.seed}
                change={(seed) => updateDemand({ seed })}
              />
              <Numeric
                label="Demand window (min)"
                min={1}
                max={1440}
                value={demand.minutes}
                change={(minutes) => updateDemand({ minutes })}
              />
              <Numeric
                label="Trips per person · hour"
                min={0}
                max={2}
                step="any"
                value={demand.trips_per_person_hour}
                change={(trips_per_person_hour) =>
                  updateDemand({ trips_per_person_hour })
                }
              />
              <Numeric
                label="Maximum party"
                min={1}
                max={
                  building.cars.length
                    ? Math.max(...building.cars.map((c) => c.capacity))
                    : Number.isFinite(building.capacity)
                      ? building.capacity
                      : 24
                }
                value={demand.max_party}
                change={(max_party) => updateDemand({ max_party })}
              />
            </>
          )}
        </div>
      </fieldset>
      {demand.mode !== "manual" && (
        <TrafficEditor scenario={draft} change={updateDemand} />
      )}
      <LearningEditor
        settings={draft.learning}
        change={(patch) =>
          setDraft((current) => ({
            ...current,
            learning: { ...current.learning, ...patch },
          }))
        }
      />
      <SensorEditor
        settings={draft.sensors}
        change={(patch) =>
          setDraft((current) => ({
            ...current,
            sensors: { ...current.sensors, ...patch },
          }))
        }
      />
      <ParkingEditor
        settings={draft.parking}
        change={(patch) =>
          setDraft((current) => ({
            ...current,
            parking: { ...current.parking, ...patch },
          }))
        }
      />
      {(fileError || error) && <p role="alert">{fileError || error}</p>}
      <button className="primary" disabled={disabled || loading}>
        Apply and start new run
      </button>
    </form>
  );
}
