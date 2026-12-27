import { Ajv } from "ajv";
import { expect, test } from "vitest";
import fixtures from "../contracts/cases.json" with { type: "json" };
import schema from "../contracts/hall-call.schema.json" with { type: "json" };

const validate = new Ajv().compile(schema);

test.each(fixtures.cases)("$name", ({ patch, valid }) => {
  expect(validate({ ...fixtures.base, ...patch })).toBe(valid);
});

test("each base field is required", () => {
  for (const key of Object.keys(fixtures.base)) {
    const event: Record<string, unknown> = { ...fixtures.base };
    delete event[key];
    expect(validate(event), key).toBe(false);
  }
});
