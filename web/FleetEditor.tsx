import { groups, type Elevator, type Scenario } from "./session";
import { Numeric } from "./Numeric";
type Building = Scenario["building"];

export function FleetEditor({
  building,
  update,
}: {
  building: Building;
  update: (changes: Partial<Building>) => void;
}) {
  const { cars, floors } = building;
  function resize(size: number) {
    const fleet = Array.from(
      { length: size },
      (_, i): Elevator =>
        cars[i] ?? {
          capacity: building.capacity,
          floor_ms: building.floor_ms,
          start: 0,
          group: "passenger",
          rated_kg: Math.max(1000, building.capacity * 75),
          roles: ["passenger", "staff"],
          available: true,
          floors: null,
        },
    );
    update(
      size
        ? { cars: fleet }
        : {
            cars: [],
            policy: "group",
            floors: floors.map((f) => ({ ...f, staff_only: false })),
          },
    );
  }
  function edit(index: number, patch: Partial<Elevator>) {
    update({
      cars: cars.map((c, i) => (i === index ? { ...c, ...patch } : c)),
    });
  }
  return (
    <fieldset>
      <legend>Elevator fleet</legend>
      <div className="editor-grid">
        <label>
          Elevators
          <select
            value={cars.length}
            onChange={(e) => resize(Number(e.target.value))}
          >
            <option value={0}>Single · default car</option>
            {[1, 2, 3, 4].map((n) => (
              <option key={n} value={n}>
                {n} · Configurable
              </option>
            ))}
          </select>
        </label>
        <label>
          Cabin sharing
          <select
            value={building.engine ?? "legacy"}
            onChange={(e) =>
              update({
                engine:
                  e.target.value === "collective" ? "collective" : "legacy",
              })
            }
          >
            <option value="legacy">One party per trip</option>
            <option value="collective">Shared-car collective</option>
          </select>
        </label>
        {cars.length > 0 && (
          <label>
            Dispatch policy
            <select
              value={building.policy}
              onChange={(e) =>
                update({ policy: e.target.value as Building["policy"] })
              }
            >
              <option value="group">Group assignment</option>
              <option value="fcfs">FIFO eligible</option>
              <option value="nearest">Nearest eligible</option>
              <option value="directional">Directional sweep</option>
            </select>
          </label>
        )}
      </div>
      {cars.length > 0 && (
        <>
          <p>Staff-only floors · applies to pickup and drop-off</p>
          <div className="editor-row checks">
            {floors.map((f) => (
              <label key={f.number}>
                <input
                  type="checkbox"
                  aria-label={"Staff only L" + f.number}
                  checked={!!f.staff_only}
                  onChange={() =>
                    update({
                      floors: floors.map((item) =>
                        item === f ? { ...f, staff_only: !f.staff_only } : item,
                      ),
                    })
                  }
                />
                L{f.number}
              </label>
            ))}
          </div>
          <p>
            Removing the fleet clears car restrictions and staff and medical
            traffic shares.
          </p>
        </>
      )}
      {cars.map((car, index) => {
        const id = "E" + (index + 1);
        return (
          <fieldset key={id}>
            <legend>{id}</legend>
            <div className="editor-grid">
              <Numeric
                label={id + " capacity"}
                min={1}
                max={24}
                value={car.capacity}
                change={(capacity) => edit(index, { capacity })}
              />
              <Numeric
                label={id + " rated load (kg)"}
                min={1}
                max={10000}
                value={car.rated_kg}
                change={(rated_kg) => edit(index, { rated_kg })}
              />
              <Numeric
                label={id + " travel per floor (ms)"}
                min={500}
                max={15000}
                value={car.floor_ms}
                change={(floor_ms) => edit(index, { floor_ms })}
              />
              <label>
                Start floor
                <select
                  value={car.start}
                  onChange={(e) =>
                    edit(index, { start: Number(e.target.value) })
                  }
                >
                  {floors.map((f) => (
                    <option key={f.number} value={f.number}>
                      L{f.number}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Service group
                <select
                  value={car.group}
                  onChange={(e) =>
                    edit(index, { group: e.target.value as Elevator["group"] })
                  }
                >
                  {groups.map((g) => (
                    <option key={g}>{g}</option>
                  ))}
                </select>
              </label>
              <label>
                Allowed riders
                <select
                  value={car.roles.length === 2 ? "both" : car.roles[0]}
                  onChange={(e) =>
                    edit(index, {
                      roles:
                        e.target.value === "both"
                          ? ["passenger", "staff"]
                          : [e.target.value as Elevator["roles"][number]],
                    })
                  }
                >
                  <option value="both">Everyone</option>
                  <option value="staff">Staff only</option>
                  <option value="passenger">Passengers only</option>
                </select>
              </label>
            </div>
            <div className="editor-row checks">
              <label>
                <input
                  type="checkbox"
                  checked={car.available}
                  onChange={() => edit(index, { available: !car.available })}
                />
                Available
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={car.floors === null}
                  onChange={() =>
                    edit(index, {
                      floors: car.floors ? null : floors.map((f) => f.number),
                    })
                  }
                />
                All stops
              </label>
            </div>
            {car.floors && (
              <div className="editor-row checks">
                {floors.map((f) => (
                  <label key={f.number}>
                    <input
                      type="checkbox"
                      aria-label={id + " stops at L" + f.number}
                      checked={car.floors!.includes(f.number)}
                      onChange={(e) =>
                        edit(index, {
                          floors: e.target.checked
                            ? [...car.floors!, f.number]
                            : car.floors!.filter((n) => n !== f.number),
                        })
                      }
                    />
                    L{f.number}
                  </label>
                ))}
              </div>
            )}
          </fieldset>
        );
      })}
    </fieldset>
  );
}
