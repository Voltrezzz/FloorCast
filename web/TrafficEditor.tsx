import { Numeric } from "./Numeric";
import type { Scenario, TrafficPeriod } from "./session";

type Demand = Scenario["demand"];

export function TrafficEditor({
  scenario,
  change,
}: {
  scenario: Scenario;
  change: (patch: Partial<Demand>) => void;
}) {
  const { building, demand } = scenario;
  const { periods } = demand;
  const purposes = [...new Set(building.floors.map((f) => f.purpose))];
  const update = (index: number, patch: Partial<TrafficPeriod>) =>
    change({
      periods: periods.map((p, i) => (i === index ? { ...p, ...patch } : p)),
    });
  return (
    <fieldset>
      <legend>Traffic schedule</legend>
      <div className="editor-grid">
        {(periods.length > 0 || building.category !== "residential") && (
          <Numeric
            label="Outside hours multiplier"
            min={0}
            max={10}
            step={0.01}
            value={demand.off_peak}
            change={(off_peak) => change({ off_peak })}
          />
        )}
        {building.cars.length > 0 && (
          <>
            <Numeric
              label="Staff share of regular trips"
              min={0}
              max={1}
              step={0.01}
              value={demand.staff_share}
              change={(staff_share) => change({ staff_share })}
            />
            <Numeric
              label="Medical trip share"
              min={0}
              max={1}
              step={0.01}
              value={demand.medical_share}
              change={(medical_share) => change({ medical_share })}
            />
            {demand.medical_share > 0 && (
              <Numeric
                label="Urgent share of medical trips"
                min={0}
                max={1}
                step={0.01}
                value={demand.urgent_share}
                change={(urgent_share) => change({ urgent_share })}
              />
            )}
          </>
        )}
      </div>
      {building.category === "residential" && !periods.length && (
        <p className="detail">
          Residential morning and evening peaks apply until you add a custom
          schedule.
        </p>
      )}
      {periods.map((period, index) => (
        <fieldset key={index} className="period">
          <legend>Period {index + 1}</legend>
          <div className="editor-grid">
            <label>
              Days
              <select
                value={period.days}
                onChange={(e) =>
                  update(index, {
                    days: e.target.value as TrafficPeriod["days"],
                  })
                }
              >
                <option value="daily">Every day</option>
                <option value="weekdays">Weekdays</option>
                <option value="weekends">Weekends</option>
              </select>
            </label>
            <Numeric
              label="From hour"
              min={0}
              max={23}
              value={period.start_hour}
              change={(start_hour) => update(index, { start_hour })}
            />
            <Numeric
              label="Until hour"
              min={1}
              max={24}
              value={period.end_hour}
              change={(end_hour) => update(index, { end_hour })}
            />
            <Numeric
              label="Trip rate multiplier"
              min={0}
              max={10}
              step={0.01}
              value={period.multiplier}
              change={(multiplier) => update(index, { multiplier })}
            />
            {(["origin", "destination"] as const).map((field) => (
              <label key={field}>
                Preferred {field}
                <select
                  value={period[field] ?? ""}
                  onChange={(e) =>
                    update(index, { [field]: e.target.value || null })
                  }
                >
                  <option value="">Any purpose</option>
                  {period[field] && !purposes.includes(period[field]) && (
                    <option value={period[field]}>
                      {period[field]} (absent)
                    </option>
                  )}
                  {purposes.map((p) => (
                    <option key={p}>{p}</option>
                  ))}
                </select>
              </label>
            ))}
            <Numeric
              label="Preference multiplier"
              min={1}
              max={100}
              step={0.01}
              value={period.preference}
              change={(preference) => update(index, { preference })}
            />
            <button
              type="button"
              onClick={() =>
                change({ periods: periods.filter((_, i) => i !== index) })
              }
            >
              Remove period
            </button>
          </div>
        </fieldset>
      ))}
      <button
        type="button"
        disabled={periods.length >= 24}
        onClick={() =>
          change({
            periods: [
              ...periods,
              {
                days: "daily",
                start_hour: 8,
                end_hour: 9,
                multiplier: 1,
                origin: null,
                destination: null,
                preference: 6,
              },
            ],
          })
        }
      >
        Add traffic period
      </button>
    </fieldset>
  );
}
