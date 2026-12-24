import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import {
  activityRow,
  expect,
  fetchActivities,
  fetchBootstrap,
  test,
} from "./support/fixtures";

const CREATE_DIALOG = "Add to the operational plan";
const CONFLICT_TITLE = "MWD + LWD — Perth Basin exploration";

async function openCreateDialog(page: Page) {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Global activity plan" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "New activity" }).click();
  const dialog = page.getByRole("dialog", { name: CREATE_DIALOG });
  await expect(dialog).toBeVisible();
  return dialog;
}

async function handleConfirm(
  page: Page,
  action: () => Promise<void>,
  accept: boolean,
): Promise<string> {
  let message = "";
  await Promise.all([
    page.waitForEvent("dialog").then(async (browserDialog) => {
      message = browserDialog.message();
      if (accept) await browserDialog.accept();
      else await browserDialog.dismiss();
    }),
    action(),
  ]);
  return message;
}

test.describe("Stage 4 Slice 1 consistency", () => {
  test("cascades customer, rig and project and blocks clearing a linked customer", async ({
    page,
  }) => {
    const dialog = await openCreateDialog(page);
    const customer = dialog.getByRole("combobox", {
      name: "Customer / operator",
    });
    const rig = dialog.getByRole("combobox", { name: "Drilling rig" });
    const project = dialog.getByRole("combobox", { name: "Project" });

    await expect(customer).toHaveValue("Beach Energy");
    await expect(rig).toHaveValue("Atlas Predator 2");
    await expect(project).toHaveValue("Perth Basin Exploration 2027");

    await dialog.getByRole("button", { name: "Clear Drilling rig" }).click();
    await expect(rig).toHaveValue("");
    await expect(customer).toHaveValue("Beach Energy");
    await expect(project).toHaveValue("");

    await rig.fill("Atlas Predator 2");
    await dialog
      .getByRole("option")
      .filter({ hasText: "Atlas Predator 2" })
      .click();
    await expect(rig).toHaveValue("Atlas Predator 2");
    await expect(customer).toHaveValue("Beach Energy");
    await expect(project).toHaveValue("Perth Basin Exploration 2027");

    await dialog
      .getByRole("button", { name: "Clear Customer / operator" })
      .click();
    await expect(dialog.getByRole("alert")).toContainText(
      "Customer cannot be cleared while rig 'Atlas Predator 2' belongs to Beach Energy.",
    );
    await expect(customer).toHaveValue("Beach Energy");
    await expect(rig).toHaveValue("Atlas Predator 2");

    await dialog.getByRole("button", { name: "Clear Drilling rig" }).click();
    await dialog
      .getByRole("button", { name: "Clear Customer / operator" })
      .click();
    await expect(customer).toHaveValue("");
    await expect(rig).toHaveValue("");
    await expect(dialog.getByRole("alert")).toHaveCount(0);

    await customer.fill("Santos");
    await dialog.getByRole("option").filter({ hasText: "Santos" }).click();
    await expect(customer).toHaveValue("Santos");
    await expect(rig).toHaveValue("Ensign 970");
    await expect(project).toHaveValue("Moomba Infill Campaign");
  });

  test("reconciles quick-add customer and rig and preserves service types on company quick-add", async ({
    page,
    request,
  }) => {
    const suffix = randomUUID().slice(0, 8);
    const customerName = `E2E-Cust-${suffix}`;
    const customerCode = `E2E-CUST-${suffix}`;
    const rigName = `E2E-Rig-${suffix}`;
    const rigCode = `E2E-RIG-${suffix}`;
    const companyName = `E2E-Co-${suffix}`;
    const companyCode = `E2E-CO-${suffix}`;

    const dialog = await openCreateDialog(page);
    const customer = dialog.getByRole("combobox", {
      name: "Customer / operator",
    });
    const rig = dialog.getByRole("combobox", { name: "Drilling rig" });
    const project = dialog.getByRole("combobox", { name: "Project" });
    await expect(rig).toHaveValue("Atlas Predator 2");
    await expect(project).toHaveValue("Perth Basin Exploration 2027");

    // Escape closes the child quick-add panel without closing the modal.
    await customer.click();
    await dialog
      .getByRole("button", { name: /^Add customer \/ operator/ })
      .click();
    const cancelledGroup = dialog.getByRole("group", {
      name: "Add customer / operator",
    });
    await expect(cancelledGroup).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(cancelledGroup).toHaveCount(0);
    await expect(dialog).toBeVisible();

    // Quick-adding a customer clears the unrelated rig and project.
    await customer.click();
    await dialog
      .getByRole("button", { name: /^Add customer \/ operator/ })
      .click();
    const customerGroup = dialog.getByRole("group", {
      name: "Add customer / operator",
    });
    await expect(customerGroup).toBeVisible();
    await customerGroup.getByLabel("Name", { exact: true }).fill(customerName);
    await customerGroup.getByLabel(/^Code/).fill(customerCode);
    await customerGroup.getByRole("button", { name: "Add record" }).click();
    await expect(
      page
        .locator(".toast-message")
        .filter({
          hasText: `Added ${customerName} as an UNVERIFIED customer`,
        }),
    ).toBeVisible();
    await expect(customer).toHaveValue(customerName);
    await expect(rig).toHaveValue("");
    await expect(project).toHaveValue("");

    // Quick-adding a rig links it to the selected customer and clears project.
    await rig.click();
    await dialog
      .getByRole("button", { name: /^Add drilling rig/ })
      .click();
    const rigGroup = dialog.getByRole("group", { name: "Add drilling rig" });
    await expect(rigGroup).toContainText(`Customer: ${customerName}`);
    await rigGroup.getByLabel("Name", { exact: true }).fill(rigName);
    await rigGroup.getByLabel(/^Code/).fill(rigCode);
    await rigGroup.getByRole("button", { name: "Add record" }).click();
    await expect(
      page
        .locator(".toast-message")
        .filter({ hasText: `Added ${rigName} as an UNVERIFIED rig` }),
    ).toBeVisible();
    await expect(rig).toHaveValue(rigName);
    await expect(customer).toHaveValue(customerName);
    await expect(project).toHaveValue("");

    const bootstrapAfterRig = await fetchBootstrap(request);
    const createdCustomer = bootstrapAfterRig.customers.find(
      (item) => item.name === customerName,
    );
    const createdRig = bootstrapAfterRig.rigs.find(
      (item) => item.name === rigName,
    );
    expect(createdCustomer).toBeTruthy();
    expect(createdRig).toBeTruthy();
    expect(createdRig!.customer_id).toBe(createdCustomer!.id);

    // Select a second company and an extra service type before quick-adding
    // a third company; existing service selections must survive the union.
    const companyPicker = dialog.getByPlaceholder("Search service companies…");
    await companyPicker.fill("SLB");
    await dialog
      .locator(".company-multi-menu")
      .getByRole("button")
      .filter({ hasText: "SLB" })
      .click();
    await dialog
      .getByRole("button", { name: "DD Directional Drilling" })
      .click();
    const selectedChips = dialog.locator('.service-chip[aria-pressed="true"]');
    await expect(selectedChips.filter({ hasText: /^ML/ })).toHaveCount(1);
    await expect(selectedChips.filter({ hasText: /^DD/ })).toHaveCount(1);

    await dialog.getByRole("button", { name: "New company" }).click();
    const companyGroup = dialog.getByRole("group", {
      name: "Add service company",
    });
    await expect(companyGroup).toBeVisible();
    await companyGroup.getByLabel("Name", { exact: true }).fill(companyName);
    await companyGroup.getByLabel(/^Code/).fill(companyCode);
    await companyGroup.getByRole("button", { name: /^GYRO/ }).click();
    await companyGroup.getByRole("button", { name: "Add record" }).click();
    await expect(
      page
        .locator(".toast-message")
        .filter({
          hasText: `Added ${companyName} as an UNVERIFIED company`,
        }),
    ).toBeVisible();
    await expect(
      dialog.locator(".company-chip").filter({ hasText: companyName }),
    ).toHaveCount(1);
    await expect(selectedChips.filter({ hasText: /^ML/ })).toHaveCount(1);
    await expect(selectedChips.filter({ hasText: /^DD/ })).toHaveCount(1);
    await expect(selectedChips.filter({ hasText: /^GYRO/ })).toHaveCount(0);
  });

  test("SearchSelect Escape closes its dropdown before the activity modal", async ({
    page,
  }) => {
    const dialog = await openCreateDialog(page);
    const customer = dialog.getByRole("combobox", {
      name: "Customer / operator",
    });
    await customer.click();
    await expect(customer).toHaveAttribute("aria-expanded", "true");
    await expect(dialog.locator(".search-select-menu")).toBeVisible();

    await page.keyboard.press("Escape");
    await expect(customer).toHaveAttribute("aria-expanded", "false");
    await expect(dialog.locator(".search-select-menu")).toHaveCount(0);
    await expect(dialog).toBeVisible();

    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);
  });

  test("confirms before closing a dirty activity form via Escape, close button and backdrop", async ({
    page,
  }) => {
    let dialog = await openCreateDialog(page);
    await dialog.getByLabel(/^Title/).fill("E2E-unsaved-escape");

    const escapeMessage = await handleConfirm(
      page,
      () => page.keyboard.press("Escape"),
      false,
    );
    expect(escapeMessage).toContain("Discard unsaved changes");
    await expect(dialog).toBeVisible();

    await handleConfirm(page, () => page.keyboard.press("Escape"), true);
    await expect(dialog).toHaveCount(0);

    dialog = await openCreateDialog(page);
    await dialog.getByLabel(/^Title/).fill("E2E-unsaved-close");
    await handleConfirm(
      page,
      () => dialog.getByRole("button", { name: "Close dialog" }).click(),
      false,
    );
    await expect(dialog).toBeVisible();
    await handleConfirm(
      page,
      () => dialog.getByRole("button", { name: "Close dialog" }).click(),
      true,
    );
    await expect(dialog).toHaveCount(0);

    dialog = await openCreateDialog(page);
    await dialog.getByLabel(/^Title/).fill("E2E-unsaved-backdrop");
    const backdrop = page.locator(".modal-backdrop");
    await handleConfirm(
      page,
      () => backdrop.click({ position: { x: 5, y: 5 } }),
      false,
    );
    await expect(dialog).toBeVisible();
    await handleConfirm(
      page,
      () => backdrop.click({ position: { x: 5, y: 5 } }),
      true,
    );
    await expect(dialog).toHaveCount(0);
  });

  test("shows structured same-rig overlap conflicts in the activity form", async ({
    page,
    request,
  }) => {
    const suffix = randomUUID().slice(0, 8);
    const title = `E2E-conflict-${suffix}`;
    const dialog = await openCreateDialog(page);
    await dialog.getByLabel(/^Title/).fill(title);
    await dialog.getByLabel("Start date").fill("2027-01-20");
    await dialog.getByLabel("End date").fill("2027-01-25");
    await dialog.getByRole("button", { name: "Create activity" }).click();

    const alert = dialog.getByRole("alert");
    await expect(alert).toBeVisible();
    await expect(alert).toContainText("Atlas Predator 2");
    await expect(alert).toContainText("already has a scheduled activity");
    await expect(alert).toContainText(CONFLICT_TITLE);
    await expect(alert).toContainText("2027-01-20 to 2027-03-01");
    const conflictRows = alert.locator(".conflict-list li");
    await expect(conflictRows).toHaveCount(1);
    await expect(conflictRows.first()).toContainText(/GAD-/);
    await expect(conflictRows.first()).toContainText(CONFLICT_TITLE);
    await expect(conflictRows.first()).toContainText("20 Jan 2027");
    await expect(conflictRows.first()).toContainText("1 Mar 2027");
    await expect(dialog).toBeVisible();
    expect(
      await fetchActivities(request, `q=${encodeURIComponent(title)}`),
    ).toEqual([]);
  });

  test("rolls back a conflicting Gantt drag and surfaces the conflict details", async ({
    page,
    request,
  }) => {
    // Smooth scrolling can move the bar between measuring its handle and
    // checking the hit target; use the reduced-motion preference so the drag
    // assertion is deterministic without weakening the hit-target check.
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Global activity plan" }),
    ).toBeVisible();
    await page.getByLabel("Search activity windows").fill(CONFLICT_TITLE);
    // Wait for the debounced server filter to settle; otherwise the row list
    // and timeline range can re-layout while the drag geometry is measured.
    await expect(page.locator(".gantt-card")).toHaveAttribute(
      "data-activity-count",
      "1",
    );

    const row = activityRow(page, CONFLICT_TITLE);
    await expect(row).toHaveCount(1);
    const bar = row.locator(".gantt-bar");
    const initialLabel = await bar.getAttribute("aria-label");
    expect(initialLabel).toContain(CONFLICT_TITLE);

    let patchSeen = false;
    await page.route(/\/api\/v1\/activities\/\d+$/, async (route) => {
      if (route.request().method() === "PATCH") {
        patchSeen = true;
        await new Promise((resolve) => setTimeout(resolve, 800));
      }
      await route.continue();
    });

    await bar.scrollIntoViewIfNeeded();
    const endHandle = bar.locator(".gantt-bar-handle.handle-end");
    const box = await endHandle.boundingBox();
    expect(box).not.toBeNull();
    const labelBox = await row.locator(".gantt-row-label").boundingBox();
    expect(labelBox).not.toBeNull();
    // The sticky label must not cover the handle being dragged.
    expect(box!.x).toBeGreaterThan(labelBox!.x + labelBox!.width);
    const x = box!.x + box!.width / 2;
    const y = box!.y + box!.height / 2;
    expect(
      await page.evaluate(
        ([pointX, pointY]) =>
          Boolean(
            document
              .elementFromPoint(pointX, pointY)
              ?.closest(".gantt-bar-handle.handle-end"),
          ),
        [x, y] as const,
      ),
    ).toBe(true);
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + 30, y, { steps: 6 });
    await page.mouse.up();

    // The optimistic move is visible while the delayed PATCH is in flight.
    await expect(bar).not.toHaveAttribute("aria-label", initialLabel!);
    const optimisticLabel = await bar.getAttribute("aria-label");
    expect(optimisticLabel).toContain("4 Mar 2027");

    const errorToast = page
      .locator(".toast-error")
      .filter({ hasText: "Could not reschedule" });
    await expect(errorToast).toBeVisible();
    await expect(errorToast).toContainText("Atlas Predator 2");
    await expect(errorToast).toContainText("Directional drilling + cementing");
    await expect(errorToast).toContainText("2027-03-01 to 2027-04-10");
    expect(patchSeen).toBe(true);

    // The conflict response rolls the optimistic bar back to its saved dates.
    await expect(bar).toHaveAttribute("aria-label", initialLabel!);
    const persisted = await fetchActivities(
      request,
      `q=${encodeURIComponent(CONFLICT_TITLE)}`,
    );
    expect(persisted).toHaveLength(1);
    expect(persisted[0]).toMatchObject({
      start_date: "2027-01-20",
      end_date: "2027-03-01",
    });
  });
});
