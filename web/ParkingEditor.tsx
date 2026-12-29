import { Numeric } from "./Numeric";
import type { Parking } from "./session";

export function ParkingEditor({
  settings,
  change,
}: {
  settings: Parking;
  change: (patch: Partial<Parking>) => void;
}) {
  const { policy } = settings;
  const predictive = policy !== "last" && policy !== "lobby";
  const number = (
    key: Exclude<keyof Parking, "policy" | "horizon_version">,
    label: string,
    min = 1,
    max = 3600,
    step: number | "any" = 1,
  ) => (
    <Numeric
      label={label}
      value={settings[key]}
      change={(value) => change({ [key]: value })}
      min={min}
      max={max}
      step={step}
    />
  );
  return (
    <fieldset>
      <legend>Idle parking</legend>
      <div className="editor-grid">
        <label>
          Parking policy
          <select
            value={policy}
            onChange={(e) =>
              change({ policy: e.target.value as Parking["policy"] })
            }
          >
            <option value="last">Stay at last landing</option>
            <option value="lobby">Return to lobby</option>
            <option value="fixed">Predictive · fixed delay</option>
            <option value="horizon">Predictive · 1/5/15 minutes</option>
            <option value="adaptive">Predictive · adaptive delay</option>
            <option value="immediate">Predictive · immediate experiment</option>
          </select>
        </label>
        {policy === "horizon" && (
          <label>
            Arrival probability
            <select
              value={settings.horizon_version ?? "horizon-v1"}
              onChange={(e) =>
                change({ horizon_version: e.target.value as Parking["horizon_version"] })
              }
            >
              <option value="horizon-v1">Original · subtract one SD</option>
              <option value="horizon-v2">Gamma–Poisson</option>
            </select>
          </label>
        )}
        {policy !== "last" &&
          policy !== "immediate" &&
          number("idle_seconds", "Idle delay (s)")}
        {policy === "adaptive" && (
          <>
            {number("min_seconds", "Minimum delay (s)")}
            {number("max_seconds", "Maximum delay (s)")}
          </>
        )}
        {policy !== "last" && number("cooldown_seconds", "Cooldown (s)", 0)}
        {predictive && (
          <>
            {number("move_cost", "Travel cost multiplier", 0, 5, "any")}
            {number("min_benefit_ms", "Minimum saving (ms)", 0, 60000)}
            {number("hysteresis_ms", "Reversal penalty (ms)", 0, 60000)}
          </>
        )}
      </div>
      {policy !== "last" && (
        <p className="detail">
          Delays use simulated seconds. Passenger calls take priority.
          {predictive &&
            " Predictive moves require a ready forecast from automatic or hybrid demand. Travel cost scales empty travel time."}
        </p>
      )}
    </fieldset>
  );
}
