import { lazy, Suspense, useCallback, useRef, useState } from "react";
import {
  Box,
  Focus,
  Minus,
  Plus,
  Rotate3D,
  Square,
  View as ViewIcon,
} from "lucide-react";
import { position } from "./session";
import type { Props, CameraAction } from "./Model";

const Model = lazy(() => import("./Model"));

const cabinHeight = 0.86; // Fraction of one floor in the elevation.

function Elevation({ view, select, selected }: Props) {
  return (
    <div className="elevation-scroll">
      <div
        className="elevation"
        style={{
          minHeight: 38 * view.floors.length,
          minWidth: 160 + view.cars.length * 38,
        }}
      >
        {view.floors.toReversed().map((floor) => (
          <button
            key={floor.number}
            aria-pressed={selected === floor.number}
            onClick={() => select(floor.number)}
          >
            L{floor.number}
            <span>{floor.purpose}</span>
          </button>
        ))}
        {view.cars.map((unit, i) => (
          <div
            className="shaft"
            key={unit.id}
            style={{
              width: "min(18%, 58px)",
              right:
                "calc(2% + " +
                (view.cars.length - 1 - i) +
                " * min(18%, 58px))",
            }}
          >
            <button
              onClick={() => select(unit.id)}
              aria-pressed={selected === unit.id}
              aria-label={"Select elevator " + unit.id}
              style={{
                bottom:
                  ((position({ ...unit, time_ms: view.time_ms }) -
                    view.floors[0].number +
                    (1 - cabinHeight) / 2) *
                    100) /
                    view.floors.length +
                  "%",
                height: (100 * cabinHeight) / view.floors.length + "%",
              }}
            >
              {unit.id}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function Blueprint(props: Props) {
  const [supported, setSupported] = useState(() => {
    const ctx = document.createElement("canvas").getContext("webgl2");
    ctx?.getExtension("WEBGL_lose_context")?.loseContext();
    return !!ctx;
  });
  const [flat, setFlat] = useState(
    () => !supported || localStorage.getItem("floorcast-view") === "2d",
  );
  const selectView = (useElevation: boolean) => {
    localStorage.setItem("floorcast-view", useElevation ? "2d" : "3d");
    setFlat(useElevation);
  };
  const [orbit, setOrbit] = useState(true);
  const labels = useRef<(HTMLButtonElement | null)[]>([]);
  const command = useRef<(action: CameraAction) => void>(() => {});
  const stop = useCallback(() => setOrbit(false), []);
  const { view, select, selected } = props;
  const commands = [
    ["in", "Zoom in", Plus],
    ["out", "Zoom out", Minus],
    ["front", "Front elevation", Square],
    ["iso", "Isometric view", Box],
    ["reset", "Reset camera", Focus],
  ] as const;
  return (
    <section className="viewport" aria-label="Building view">
      {flat ? (
        <Elevation {...props} />
      ) : (
        <>
          <Suspense fallback={<Elevation {...props} />}>
            <Model
              {...props}
              orbit={orbit}
              stop={stop}
              labels={labels}
              command={command}
              onLost={() => {
                setSupported(false);
                setFlat(true);
              }}
            />
          </Suspense>
          {[
            ...view.floors.map((f) => f.number),
            ...view.cars.map((c) => c.id),
          ].map((value, index) => (
            <button
              className={
                "annotation " + (typeof value === "string" ? "cab" : "")
              }
              key={value}
              ref={(el) => {
                labels.current[index] = el;
              }}
              onClick={() => select(value)}
              aria-pressed={selected === value}
            >
              {typeof value === "string" ? value : "L" + value}
            </button>
          ))}
          <div className="camera toolbar">
            <button
              title="Auto orbit"
              aria-label="Auto orbit"
              aria-pressed={orbit && !props.reduced}
              disabled={props.reduced}
              onClick={() => setOrbit(!orbit)}
            >
              <Rotate3D />
            </button>
            {commands.map(([key, name, Icon]) => (
              <button
                title={name}
                aria-label={name}
                key={key}
                onClick={() => {
                  if (key === "front" || key === "iso") stop();
                  command.current(key);
                }}
              >
                <Icon />
              </button>
            ))}
          </div>
        </>
      )}
      <div className="view-heading">
        <ViewIcon />
        <span>{view.scenario.building.name}</span>
      </div>
      <div className="modes toolbar">
        <button
          disabled={!supported}
          aria-pressed={!flat}
          onClick={() => selectView(false)}
        >
          3D
        </button>
        <button aria-pressed={flat} onClick={() => selectView(true)}>
          2D
        </button>
      </div>
    </section>
  );
}
