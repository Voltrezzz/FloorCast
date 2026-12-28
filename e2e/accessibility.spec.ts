import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("keyboard, reduced motion and dashboard accessibility", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.getByText("Connected", { exact: true })).toBeVisible();
  const timing = await page.evaluate(() => ({
    interactive: Math.round(performance.now()),
    scripts: performance
      .getEntriesByType("resource")
      .filter((r) => r.name.endsWith(".js"))
      .reduce(
        (n, r) => n + (r as PerformanceResourceTiming).encodedBodySize,
        0,
      ),
  }));
  console.log("Dashboard timing", timing);
  expect(timing.interactive).toBeLessThan(10000);
  expect(timing.scripts).toBeLessThan(2000000);
  async function audit() {
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(
      result.violations.map((v) => [
        v.id,
        v.nodes.slice(0, 4).map((n) => n.target),
      ]),
    ).toEqual([]);
  }
  await audit();
  const button = page.getByRole("button", { name: "View settings" });
  await button.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Reduce motion")).toBeChecked();
  await audit();
  await page.keyboard.press("Escape");
  await expect(button).toBeFocused();
});
