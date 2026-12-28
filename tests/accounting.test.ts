import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { Inspect, type Run } from "../web/RunDetails";

function render(reason?: string) {
  const run: Run = {
    seed: 1,
    policy: "collective",
    events: "",
    metrics: {},
    cars: {},
    peak_queue: {},
    minutes: [],
    parking: [],
    calls: [
      {
        id: "split",
        time_ms: 0,
        origin: 0,
        destination: 3,
        count: 3,
        car: null,
        group: null,
        role: "staff",
        urgent: false,
        wait_ms: 1000,
        reason: "No eligible elevator",
        unserved_people: 1,
        portions: [
          { car: "E1", group: "passenger", count: 2, wait_ms: 1000, reason },
        ],
      },
    ],
  };
  return renderToStaticMarkup(
    createElement(Inspect, { run, start: "2026-01-01T00:00:00" }),
  );
}

test("one split call counts each person once", () => {
  const html = render("On the current sweep");
  expect(html).toContain(
    "1 test call · 3 people · 1 served portion · 1 unserved",
  );
  expect(html).toContain("On the current sweep");
  expect(html.match(/<option>Unserved<\/option>/g)).toHaveLength(2);
  expect(html.match(/No eligible elevator/g)).toHaveLength(1);
});

test("older portions never inherit rejection explanations", () => {
  const html = render();
  expect(html).toContain("Assignment detail unavailable");
  expect(html.match(/No eligible elevator/g)).toHaveLength(1);
});
