import { expect, test } from "vitest";
import { position } from "../web/session";

test.each([
  [0, 2, 1],
  [2, 0, 1],
])(
  "travel from %i to %i uses the simulator interval",
  (floor, target, middle) => {
    const movement = {
      time_ms: 5000,
      motion: { start_ms: 3000, end_ms: 7000 },
      car: { floor, target },
    };
    expect(position(movement, 2000)).toBe(floor);
    expect(position(movement)).toBe(middle);
    expect(position(movement, 7100)).toBe(target);
    expect(position({ ...movement, motion: null })).toBe(floor);
  },
);
