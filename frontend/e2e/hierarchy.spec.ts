import { expect, test } from "./support/fixtures";

const UNASSIGNED_LABEL = "Unassigned / Unknown Customer";

test.describe("Global hierarchy", () => {
  test("shows all 57 rigs with 19 assigned and 38 unassigned, without duplicates", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Global activity plan" }),
    ).toBeVisible();

    await page.getByRole("button", { name: "Expand all" }).click();
    await expect(page.locator(".tree-level-rig")).toHaveCount(57);

    const hierarchy = await page.evaluate((unassignedLabel) => {
      const rows = Array.from(
        document.querySelectorAll<HTMLElement>(".tree-level-rig"),
      );
      const rigs = rows.map((row) => {
        const name =
          row.querySelector(".tree-label")?.textContent?.trim() ?? "";
        const rigBranch = row.closest(".tree-branch");
        const parentBranch = rigBranch?.parentElement?.closest(".tree-branch");
        const parentRow = parentBranch?.querySelector(
          ":scope > .tree-row.tree-level-customer",
        );
        const parentLabel =
          parentRow?.querySelector(".tree-label")?.textContent?.trim() ?? "";
        return { name, unassigned: parentLabel === unassignedLabel };
      });
      return {
        names: rigs.map((rig) => rig.name),
        assigned: rigs.filter((rig) => !rig.unassigned).length,
        unassigned: rigs.filter((rig) => rig.unassigned).length,
      };
    }, UNASSIGNED_LABEL);

    expect(hierarchy.names).toHaveLength(57);
    expect(hierarchy.names.every((name) => name.length > 0)).toBe(true);
    expect(new Set(hierarchy.names).size).toBe(57);
    expect(hierarchy.assigned).toBe(19);
    expect(hierarchy.unassigned).toBe(38);
    expect(
      await page.locator(".tree-level-rig").evaluateAll((rows) =>
        rows.every((row) => row.querySelector(".tree-label")?.textContent),
      ),
    ).toBe(true);
  });
});
