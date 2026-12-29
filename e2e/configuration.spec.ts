import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";

test("an imported fractional schedule can be edited, exported and replayed", async ({
  page,
}) => {
  await page.addInitScript(() => localStorage.setItem("floorcast-view", "2d"));
  await page.goto("/");
  await expect(page.getByText("Connected", { exact: true })).toBeVisible();
  const scenario = await (
    await page.request.get("/api/presets/hospital")
  ).json();
  Object.assign(scenario.demand, {
    trips_per_person_hour: 0.125,
    staff_share: 0.075,
  });
  scenario.demand.periods[0].multiplier = 1.075;
  Object.assign(scenario.learning, {
    cold_start: "prior",
    prior_strength: 0.375,
  });
  Object.assign(scenario.sensors, {
    enabled: true,
    miss: 0.005,
    average_kg: 72.5,
  });
  Object.assign(scenario.parking, { policy: "fixed", move_cost: 0.125 });
  const open = () =>
    page.getByRole("button", { name: "Building and demand" }).click();
  const dialog = page.getByRole("dialog");
  const load = async (buffer: Buffer) => {
    await open();
    await dialog.getByLabel("Import JSON and restart").setInputFiles({
      name: "scenario.json",
      mimeType: "application/json",
      buffer,
    });
    await expect(dialog).toHaveCount(0);
  };
  await load(Buffer.from(JSON.stringify(scenario)));
  await open();
  const invalid = () =>
    dialog
      .locator("input:invalid")
      .evaluateAll((fields) =>
        fields.map((f) => f.closest("label")?.textContent?.trim()),
      );
  expect(await invalid()).toEqual([]);
  const party = dialog.getByLabel("Maximum party");
  await party.fill("1.5");
  expect(await invalid()).toEqual(["Maximum party"]);
  await dialog.getByRole("button", { name: "Export JSON" }).click();
  await expect(party).toBeFocused();
  const mode = dialog.getByRole("combobox", { name: "Mode", exact: true });
  await mode.selectOption("manual");
  await dialog.getByRole("button", { name: "Export JSON" }).click();
  await expect(dialog.getByRole("alert")).toContainText("demand.max_party");
  await mode.selectOption("hybrid");
  await party.fill(String(scenario.demand.max_party));
  await dialog.getByLabel("Trips per person · hour").fill("0.175");
  scenario.demand.trips_per_person_hour = 0.175;
  scenario.building.name = "Transfer clinic";
  await dialog.getByLabel("Name", { exact: true }).fill(scenario.building.name);
  const pending = page.waitForEvent("download");
  await dialog.getByRole("button", { name: "Export JSON" }).click();
  const file = await readFile(await (await pending).path());
  expect(JSON.parse(file.toString())).toEqual(scenario);
  await dialog.getByRole("button", { name: "Apply and start new run" }).click();
  await expect(dialog).toHaveCount(0);
  await load(file);
  expect((await (await page.request.get("/api/view")).json()).scenario).toEqual(
    scenario,
  );
});
