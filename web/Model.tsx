import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { position, type View } from "./session";

const defaultPitch = 3.6;
function shaftX(index: number, count: number) {
  return (index - (count - 1) / 2) * 2.9;
}
const glass = "#589ec9";
const steel = "#92c9ed";
const accent = "#48f4dc";

type Selection = number | string | null;
export type Props = {
  view: View;
  selected: Selection;
  select: (value: Selection) => void;
  reduced: boolean;
  orbitSpeed: number;
};

// Batch axis-aligned architectural outlines into one line draw per layer.
class Drawing {
  vertices: number[] = [];
  line(x: number, y: number, z: number, a: number, b: number, c: number) {
    this.vertices.push(x, y, z, a, b, c);
  }
  box(
    x: number,
    y: number,
    z: number,
    width: number,
    height: number,
    depth: number,
  ) {
    const left = x - width / 2,
      right = x + width / 2;
    const back = z - depth / 2,
      front = z + depth / 2;
    for (const level of [y, y + height]) {
      for (const side of [left, right])
        this.line(side, level, back, side, level, front);
      for (const side of [back, front])
        this.line(left, level, side, right, level, side);
    }
    for (const a of [left, right]) {
      for (const b of [back, front]) this.line(a, y, b, a, y + height, b);
    }
  }
}

function Lines({
  drawing,
  color,
  opacity = 1,
}: {
  drawing: Drawing;
  color: string;
  opacity?: number;
}) {
  const points = useMemo(() => new Float32Array(drawing.vertices), [drawing]);
  return (
    <lineSegments>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[points, 3]} />
      </bufferGeometry>
      <lineBasicMaterial
        transparent
        opacity={opacity}
        color={color}
        depthWrite={false}
      />
    </lineSegments>
  );
}

function Pane({
  center,
  size,
  color,
  opacity,
}: {
  center: [number, number, number];
  size: [number, number, number];
  color: string;
  opacity: number;
}) {
  return (
    <mesh position={center}>
      <boxGeometry args={size} />
      <meshBasicMaterial
        color={color}
        opacity={opacity}
        transparent
        depthWrite={false}
        side={THREE.FrontSide}
      />
    </mesh>
  );
}

function floorPlan() {
  const structural = new Drawing(),
    details = new Drawing();
  structural.box(0, -0.2, -1, 12, 0.2, 6);
  details.box(0, 0.04, -1, 11.75, 0.025, 5.75);
  for (const sign of [-1, 1]) {
    structural.box(3.7 * sign, -0.2, 3, 4.6, 0.2, 2);
    // Two residential wings flanking the landing.
    structural.box(3.55 * sign, 0, -0.45, 4.3, 3.36, 6.45);
    details.box(3.5 * sign, 0, -0.6, 4.2, 2.9, 0.11);
    details.box(4 * sign, 0, -2.15, 0.12, 2.9, 3);
    details.box(2.2 * sign, 0, 1.2, 1.12, 2.35, 0.08);
    for (const x of [1.4, 5.7]) {
      for (const z of [-3.65, 2.76])
        details.box(x * sign, 0, z, 0.18, 3.38, 0.18);
    }
    for (let i = 1; i < 6; i++) {
      const z = -3.65 + i * 1.07;
      details.line(5.7 * sign, 0, z, 5.7 * sign, 3.36, z);
    }
    for (let i = 1; i < 5; i++) {
      const x = sign * (1.4 + i * 0.86);
      details.line(x, 0, 2.78, x, 3.36, 2.78);
    }
    for (const y of [0.75, 2.75]) {
      details.line(5.7 * sign, y, -3.65, 5.7 * sign, y, 2.78);
      details.line(1.4 * sign, y, 2.78, 5.7 * sign, y, 2.78);
    }
    // Projecting balcony, top rail and balusters.
    structural.box(3.65 * sign, 0, 3.4, 4.45, 1, 1.14);
    for (let i = 0; i <= 14; i++) {
      const x = sign * (1.44 + i * 0.315);
      details.line(x, 0, 3.97, x, 1, 3.97);
    }
  }
  for (let i = 0; i < 11; i++) {
    details.box(0, (i * defaultPitch) / 11, -3.5 + i * 0.31, 1.8, 0.085, 0.3);
  }
  return { structural, details };
}

function Storey({
  index,
  pitch,
  belowGround,
  active,
  onSelect,
}: {
  index: number;
  pitch: number;
  belowGround: boolean;
  active: boolean;
  onSelect: () => void;
}) {
  const { structural, details } = useMemo(floorPlan, []);
  return (
    <group
      position={[0, index * pitch, 0]}
      scale={[1, pitch / defaultPitch, 1]}
    >
      <Pane
        center={[0, -0.1, -1]}
        size={[12, 0.2, 6]}
        color={active ? accent : glass}
        opacity={active ? 0.35 : belowGround ? 0.08 : 0.18}
      />
      {[-1, 1].map((sign) => (
        <Pane
          key={"slab" + sign}
          center={[sign * 3.7, -0.1, 3]}
          size={[4.6, 0.2, 2]}
          color={active ? accent : glass}
          opacity={active ? 0.35 : belowGround ? 0.08 : 0.18}
        />
      ))}
      {[-1, 1].map((sign) => (
        <Pane
          key={sign}
          center={[3.55 * sign, 1.68, -0.45]}
          size={[4.3, 3.36, 6.45]}
          color={glass}
          opacity={0.08}
        />
      ))}
      <Lines drawing={details} color={active ? accent : glass} opacity={0.54} />
      <Lines
        drawing={structural}
        color={active ? accent : steel}
        opacity={belowGround ? 0.55 : 0.85}
      />
      <mesh
        position={[0, -0.1, 0]}
        onClick={(e) => {
          if (e.delta < 5) {
            e.stopPropagation();
            onSelect();
          }
        }}
      >
        <boxGeometry args={[12, 0.2, 8]} />
        <meshBasicMaterial visible={false} />
      </mesh>
    </group>
  );
}

function Structure({
  height,
  grade,
  count,
  shaftZ,
}: {
  height: number;
  grade: number;
  count: number;
  shaftZ: number;
}) {
  const { frame, roof, guides } = useMemo(() => {
    const frame = new Drawing(),
      roof = new Drawing(),
      guides = new Drawing();

    frame.box(0, grade - 0.55, 0, 12.5, 0.3, 8.5);
    roof.box(0, height - 0.2, 0, 12, 0.2, 8);
    roof.box(0, height, 0, 11.8, 0.33, 7.8);
    for (let i = 0; i < count; i++) {
      const x = shaftX(i, count);
      frame.box(x, -0.35, shaftZ, 2.7, height + 1.5, 2.5);
      roof.box(x, height, shaftZ, 2.72, 1.15, 2.52);
      for (const sign of [-1, 1]) {
        guides.box(x + sign * 1.18, 0, shaftZ, 0.08, height + 0.7, 0.15);
        guides.line(
          x + sign * 1.29,
          0,
          shaftZ + 1.23,
          x + sign * 1.29,
          height + 1,
          shaftZ + 1.23,
        );
      }
    }
    for (const sign of [-1, 1]) {
      roof.box(sign * 3.55, height, -1.4, 2.65, 0.62, 1.5);
      for (let i = 0; i < 12; i++) {
        const x = sign * (2.35 + i * 0.22);
        roof.line(x, height + 0.62, -2, x, height + 0.62, -0.8);
      }
    }
    for (let i = 0; i < 4; i++)
      frame.box(0, grade - 0.55 + i * 0.13, 5.5 - i * 0.33, 3.7, 0.12, 0.34);
    return { frame, roof, guides };
  }, [height, grade, count, shaftZ]);
  return (
    <>
      <gridHelper
        args={[100, 80, "#18344b", "#112639"]}
        position={[0, grade - 0.6, 0]}
      />
      <Pane
        center={[0, height - 0.1, 0]}
        size={[12, 0.2, 8]}
        color={glass}
        opacity={0.14}
      />
      {Array.from({ length: count }, (_, i) => (
        <Pane
          key={i}
          center={[shaftX(i, count), height / 2, shaftZ]}
          size={[2.7, height, 2.5]}
          color={accent}
          opacity={0.055}
        />
      ))}
      <Lines drawing={frame} color={steel} opacity={0.87} />
      <Lines drawing={roof} color={steel} opacity={0.65} />
      <Lines drawing={guides} color={accent} opacity={0.9} />
    </>
  );
}

function Cabin({ select, active }: { select: () => void; active: boolean }) {
  const shape = useMemo(() => {
    const drawing = new Drawing();
    drawing.box(0, 0, 0, 2.14, 2.72, 2);
    drawing.box(0, 0.16, 1.02, 1.8, 2.31, 0.02);
    drawing.line(0, 0.16, 1.04, 0, 2.47, 1.04);
    drawing.box(0, 2.72, 0, 1.5, 0.22, 1.2);
    return drawing;
  }, []);
  return (
    <group
      onClick={(e) => {
        if (e.delta < 5) {
          e.stopPropagation();
          select();
        }
      }}
    >
      <Pane
        center={[0, 1.36, 0]}
        size={[2.14, 2.72, 2]}
        color={accent}
        opacity={active ? 0.87 : 0.65}
      />
      <Lines drawing={shape} color="#aafff2" />
    </group>
  );
}

export type CameraAction = "front" | "iso" | "in" | "out" | "reset";
type SceneProps = Props & {
  orbit: boolean;
  stop: () => void;
  command: React.MutableRefObject<(action: CameraAction) => void>;
  labels: React.MutableRefObject<(HTMLButtonElement | null)[]>;
};

function Scene({
  view,
  select,
  selected,
  orbit,
  stop,
  orbitSpeed,
  reduced,
  labels,
  command,
}: SceneProps) {
  const { camera, gl, size } = useThree();
  const cabins = useRef<(THREE.Group | null)[]>([]);
  const count = view.cars.length;
  const shaftZ = count === 1 ? 3.4 : 5.3;
  const controls = useRef<OrbitControls | null>(null);
  const pitch = view.scenario.building.floor_height_cm / 100;
  const height = view.floors.length * pitch;
  const start = view.floors[0].number;
  const received = useRef(0);
  useLayoutEffect(() => {
    received.current = performance.now();
  }, [view]);
  useEffect(() => {
    const controller = new OrbitControls(camera, gl.domElement);
    controls.current = controller;
    controller.maxPolarAngle = Math.PI / 2;
    controller.minPolarAngle = Math.PI / 6;
    controller.addEventListener("start", stop);
    return () => {
      controller.dispose();
      controller.removeEventListener("start", stop);
    };
  }, [camera, gl, stop]);
  useEffect(() => {
    const controller = controls.current!;
    const zoom = Math.min(size.width / 21, size.height / (height + 11));
    controller.minZoom = zoom * 0.55;
    controller.maxZoom = zoom * 3.5;
    command.current = (action) => {
      if (action === "in" || action === "out") {
        camera.zoom = THREE.MathUtils.clamp(
          camera.zoom * (action === "in" ? 1.2 : 1 / 1.2),
          controller.minZoom,
          controller.maxZoom,
        );
      } else {
        controller.target.set(0, height / 2, 0);
        if (action === "front") camera.position.set(0, 0, 28);
        else if (action === "iso") camera.position.set(18, 18, 18);
        else camera.position.set(15, 12, 26);
        // Keep the entire building in front of the camera at tall settings.
        camera.position
          .multiplyScalar(Math.max(1, height / 24))
          .add(controller.target);
        camera.zoom = zoom;
      }
      camera.updateProjectionMatrix();
      controller.update();
    };
    command.current("reset");
  }, [camera, size, height, command]);

  const point = useMemo(() => new THREE.Vector3(), []);
  useFrame((_, delta) => {
    const controller = controls.current!;
    controller.autoRotate = orbit && !reduced;
    controller.autoRotateSpeed = orbitSpeed;
    controller.update(Math.min(delta, 0.1));
    const offset =
      view.running && !reduced
        ? Math.min(100, performance.now() - received.current) * view.speed
        : 0;
    view.cars.forEach((unit, i) => {
      cabins.current[i]!.position.y =
        (position({ ...unit, time_ms: view.time_ms }, view.time_ms + offset) -
          start) *
        pitch;
    });
    const badges: { x: number; y: number }[] = [];
    camera.updateMatrixWorld();
    labels.current.forEach((label, index) => {
      if (!label) return;
      const cabin = cabins.current[index - view.floors.length];
      const isCar = !!cabin;
      // Screen-space annotations stay horizontal at every azimuth.
      point
        .set(
          cabin?.position.x ?? 0,
          isCar ? cabin.position.y + 1.36 : index * pitch + 0.05,
          isCar ? shaftZ : 0,
        )
        .project(camera);
      label.style.visibility = Math.abs(point.z) <= 1 ? "visible" : "hidden";
      const x = isCar
        ? ((point.x + 1) * size.width) / 2 - 68
        : ((point.x + 1) * size.width) / 2 + 7.7 * camera.zoom;
      let y = ((1 - point.y) * size.height) / 2;
      if (isCar) {
        while (
          badges.some((b) => Math.abs(b.x - x) < 38 && Math.abs(b.y - y) < 26)
        )
          y -= 27;
        badges.push({ x, y });
      }
      label.style.transform =
        "translate(" +
        Math.round(Math.min(size.width - 46, Math.max(8, x))) +
        "px," +
        Math.round(y - 12) +
        "px)";
    });
  });
  return (
    <>
      <Structure
        height={height}
        grade={-start * pitch}
        count={count}
        shaftZ={shaftZ}
      />
      {view.floors.map((floor, index) => (
        <Storey
          key={floor.number}
          index={index}
          pitch={pitch}
          belowGround={floor.number < 0}
          active={selected === floor.number}
          onSelect={() => select(floor.number)}
        />
      ))}
      {view.cars.map((unit, i) => (
        <group
          key={unit.id}
          ref={(el) => {
            cabins.current[i] = el;
          }}
          position={[shaftX(i, count), 0, shaftZ]}
        >
          <Cabin active={selected === unit.id} select={() => select(unit.id)} />
        </group>
      ))}
    </>
  );
}

export default function Model({
  onLost,
  ...props
}: SceneProps & { onLost: () => void }) {
  return (
    <Canvas
      flat
      orthographic
      dpr={[1, 1.6]}
      camera={{ position: [15, 17, 26], near: 0.1, far: 500 }}
      gl={{ antialias: true, alpha: true }}
      onCreated={({ gl }) =>
        gl.domElement.addEventListener("webglcontextlost", () => {
          // R3F also releases the context when the user switches to 2D.
          if (gl.domElement.isConnected) onLost();
        })
      }
    >
      <Scene {...props} />
    </Canvas>
  );
}
