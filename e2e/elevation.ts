import { expect, type Page } from "@playwright/test";

// Compare rendered cabin centers to the actual floor rows, including on mobile.
export async function expectElevation(page: Page, positions: number[]) {
  await expect
    .poll(() =>
      page.locator(".shaft button").evaluateAll((nodes) => {
        const rows = document.querySelectorAll(".elevation > button");
        const bottom = rows[rows.length - 1].getBoundingClientRect();
        const pitch =
          bottom.y - rows[rows.length - 2].getBoundingClientRect().y;
        return nodes.map((el) => {
          const car = el.getBoundingClientRect();
          return (
            (bottom.y + bottom.height / 2 - car.y - car.height / 2) / pitch
          );
        });
      }),
    )
    .toEqual(positions.map((floor) => expect.closeTo(floor, 2)));
}
