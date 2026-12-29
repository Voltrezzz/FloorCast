import type { Sensors, View, Cabin } from "./session";
import { Numeric } from "./Numeric";

export function SensorEditor({
  settings,
  change,
}: {
  settings: Sensors;
  change: (patch: Partial<Sensors>) => void;
}) {
  const fields = [
    ["seed", "Sensor seed", 0, 4294967295, 1],
    ["delay_ms", "Latency (ms)", 0, 60000, 1],
    ["miss", "Miss probability", 0, 1, "any"],
    ["reverse", "Direction error", 0, 1, "any"],
    ["false_positive", "False detection", 0, 1, "any"],
    ["outage", "Dropout probability", 0, 1, "any"],
    ["average_kg", "Assumed kg per rider", 20, 200, "any"],
    ["noise_kg", "Load noise SD (kg)", 0, 500, "any"],
    ["cargo_kg", "Cargo per party (kg)", 0, 1000, "any"],
  ] as const;
  return (
    <fieldset>
      <legend>Virtual sensors</legend>
      <div className="checks">
        <label>
          <input
            type="checkbox"
            checked={settings.enabled}
            onChange={(e) => change({ enabled: e.target.checked })}
          />
          Enable virtual sensors
        </label>
      </div>
      {settings.enabled && (
        <>
          <div className="editor-grid checks">
            {(
              [
                ["counter", "Doorway counter"],
                ["depth", "Depth count"],
                ["load", "Load cell"],
                ["lobby", "Floor queues"],
                ["telemetry", "Position, door and heartbeat"],
              ] as const
            ).map(([key, name]) => (
              <label key={key}>
                <input
                  type="checkbox"
                  checked={settings[key]}
                  onChange={(e) => change({ [key]: e.target.checked })}
                />
                {name}
              </label>
            ))}
          </div>
          <div className="editor-grid">
            {fields.map(([key, label, min, max, step]) => (
              <Numeric
                key={key}
                {...{ label, min, max, step }}
                value={settings[key]}
                change={(value) => change({ [key]: value })}
              />
            ))}
          </div>
        </>
      )}
    </fieldset>
  );
}

export function SensorPanel({ view, cabin }: { view: View; cabin: Cabin }) {
  const data = view.sensors?.cabins[cabin.id];
  if (!data) return null;
  const { reading, estimate, telemetry } = data;
  const percent = (fraction: number) => Math.round(fraction * 100) + "%";
  const row = (name: string, value: string | number | null | undefined) => (
    <div className="metric">
      <dt>{name}</dt>
      <dd>{value ?? "—"}</dd>
    </div>
  );
  return (
    <section aria-label="Virtual sensors">
      <h2>Virtual sensors · {cabin.id}</h2>
      <dl>
        {row("Estimated riders", estimate?.riders)}
        {row("Confidence", estimate ? percent(estimate.confidence) : null)}
        {row(
          "Entered / exited",
          reading?.entered != null
            ? reading.entered + " / " + reading.exited
            : null,
        )}
        {row("Depth count", reading?.depth)}
        {row("Measured load", reading?.kg != null ? reading.kg + " kg" : null)}
        {row(
          "Rated mass used",
          reading?.kg != null ? percent(reading.kg / data.rated_kg) : null,
        )}
        {row(
          "Rider space used",
          estimate?.riders != null
            ? percent(estimate.riders / cabin.capacity)
            : null,
        )}
        {row(
          "Position",
          telemetry?.floor != null ? "L" + telemetry.floor : null,
        )}
        {row("Doors", telemetry?.door)}
        {row(
          "Heartbeat",
          data.current
            ? "Current"
            : telemetry?.heartbeat
              ? "Delayed"
              : "Missing",
        )}
      </dl>
      <p className="detail">
        {data.sample_ms != null
          ? "Transfer at " + data.sample_ms / 1000 + " s"
          : "Awaiting transfer"}
        {estimate?.reconciled && " · Empty confirmed"}
      </p>
    </section>
  );
}
