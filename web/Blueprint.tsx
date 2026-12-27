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

function Elevation({ view, select, selected }: Props) {
  return (
    <div className="elevation-scroll">
      <div className="elevation" style={{ minHeight: 38 * view.floors.length }}>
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
        <div className="shaft">
          <button
            onClick={() => select("car")}
            aria-label="Select elevator"
            style={{
              bottom:
                ((position(view) - view.floors[0].number) * 100) /
                  view.floors.length +
                "%",
              height: 86 / view.floors.length + "%",
            }}
          >
            E1
          </button>
        </div>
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
  const [flat, setFlat] = useState(!supported);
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
          <Suspense fallback={<p className="loading">Loading building…</p>}>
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
          {[...view.floors.map((f) => f.number), "car" as const].map(
            (value, index) => (
              <button
                className={"annotation " + (value === "car" ? "cab" : "")}
                key={value}
                ref={(el) => {
                  labels.current[index] = el;
                }}
                onClick={() => select(value)}
                aria-pressed={selected === value}
              >
                {value === "car" ? "E1" : "L" + value}
              </button>
            ),
          )}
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
          onClick={() => setFlat(false)}
        >
          3D
        </button>
        <button aria-pressed={flat} onClick={() => setFlat(true)}>
          2D
        </button>
      </div>
    </section>
  );
}
