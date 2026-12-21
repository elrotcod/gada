import { randomUUID } from "node:crypto";
import {
  activityRow,
  expect,
  fetchActivities,
  test,
} from "./support/fixtures";

test.describe("Activity lifecycle", () => {
  test("creates, edits, persists across reload and deletes a unique test activity", async ({
    page,
    request,
  }) => {
    const uniqueSuffix = `${Date.now()}-${randomUUID().slice(0, 8)}`;
    const createdTitle = `E2E-${uniqueSuffix}-create`;
    const updatedTitle = `E2E-${uniqueSuffix}-updated`;
    const createdNotes = `E2E activity notes ${uniqueSuffix}`;
    const updatedNotes = `E2E updated notes ${uniqueSuffix}`;

    const initialActivities = await fetchActivities(request);
    expect(initialActivities).toHaveLength(16);

    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Global activity plan" }),
    ).toBeVisible();

    await page.getByRole("button", { name: "New activity" }).click();
    const createDialog = page.getByRole("dialog", {
      name: "Add to the operational plan",
    });
    await expect(createDialog).toBeVisible();

    // The default hierarchy, customer, rig, project and company are seeded
    // master records; no master data is modified by this journey.
    await expect(
      createDialog.getByRole("combobox", { name: "Customer / operator" }),
    ).toHaveValue("Beach Energy");
    await expect(
      createDialog.getByRole("combobox", { name: "Drilling rig" }),
    ).toHaveValue("Atlas Predator 2");
    await expect(
      createDialog.getByRole("combobox", { name: "Project" }),
    ).toHaveValue("Perth Basin Exploration 2027");
    await expect(createDialog.locator(".company-chip")).toContainText("OFI");
    await expect(
      createDialog.locator('.service-chip[aria-pressed="true"]'),
    ).toContainText("ML");

    await createDialog.getByLabel(/^Title/).fill(createdTitle);
    await createDialog
      .getByLabel("GADA review status")
      .selectOption("PLANNED");
    await createDialog.getByLabel("Start date").fill("2027-01-10");
    await createDialog.getByLabel("End date").fill("2027-01-24");
    await createDialog.getByLabel(/^Notes/).fill(createdNotes);
    await createDialog
      .getByRole("button", { name: "Create activity" })
      .click();

    const createdToast = page
      .locator(".toast-message")
      .filter({ hasText: /^Created GAD-/ });
    await expect(createdToast).toBeVisible();
    const createdToastText = (await createdToast.innerText()).trim();
    const gadMatch = createdToastText.match(/^Created\s+(GAD-\S+)$/);
    expect(gadMatch).not.toBeNull();
    const gadActivityId = gadMatch![1];
    await expect(createDialog).toHaveCount(0);

    const createdRow = activityRow(page, createdTitle);
    await expect(createdRow).toHaveCount(1);
    await expect(createdRow.locator(".row-title")).toHaveText(createdTitle);
    await expect(createdRow.locator(".status-badge")).toHaveText("Planned");
    await expect(createdRow.locator(".gantt-bar-note")).toHaveText(
      createdNotes,
    );

    const createdRecords = await fetchActivities(
      request,
      `q=${encodeURIComponent(createdTitle)}`,
    );
    expect(createdRecords).toHaveLength(1);
    const activityId = createdRecords[0].id;
    expect(createdRecords[0]).toMatchObject({
      gad_activity_id: gadActivityId,
      title: createdTitle,
      status: "PLANNED",
      notes: createdNotes,
      start_date: "2027-01-10",
      end_date: "2027-01-24",
      customer: { name: "Beach Energy" },
      rig: { name: "Atlas Predator 2" },
      project: { name: "Perth Basin Exploration 2027" },
      service_company: { code: "OFI" },
    });
    expect(createdRecords[0].service_types.map((type) => type.code)).toEqual([
      "ML",
    ]);

    // Edit and verify the updated values in the UI and API.
    await createdRow.locator(".gantt-row-label").click();
    const editDialog = page.getByRole("dialog", { name: createdTitle });
    await expect(editDialog).toBeVisible();
    await expect(editDialog.getByLabel(/^Title/)).toHaveValue(createdTitle);
    await expect(editDialog.getByLabel(/^Notes/)).toHaveValue(createdNotes);
    await expect(editDialog.getByLabel("Start date")).toHaveValue(
      "2027-01-10",
    );
    await expect(editDialog.getByLabel("End date")).toHaveValue("2027-01-24");

    await editDialog.getByLabel(/^Title/).fill(updatedTitle);
    await editDialog
      .getByLabel("GADA review status")
      .selectOption("CONFIRMED");
    await editDialog.getByLabel("End date").fill("2027-02-05");
    await editDialog.getByLabel(/^Notes/).fill(updatedNotes);
    await editDialog.getByRole("button", { name: "Save changes" }).click();

    const savedToast = page
      .locator(".toast-message")
      .filter({ hasText: `Saved ${gadActivityId}` });
    await expect(savedToast).toBeVisible();
    await expect(editDialog).toHaveCount(0);

    const updatedRow = activityRow(page, updatedTitle);
    await expect(updatedRow).toHaveCount(1);
    await expect(updatedRow.locator(".row-title")).toHaveText(updatedTitle);
    await expect(updatedRow.locator(".status-badge")).toHaveText("Confirmed");
    await expect(updatedRow.locator(".gantt-bar-note")).toHaveText(
      updatedNotes,
    );
    await expect(activityRow(page, createdTitle)).toHaveCount(0);

    const updatedRecords = await fetchActivities(
      request,
      `q=${encodeURIComponent(updatedTitle)}`,
    );
    expect(updatedRecords).toHaveLength(1);
    expect(updatedRecords[0]).toMatchObject({
      id: activityId,
      gad_activity_id: gadActivityId,
      title: updatedTitle,
      status: "CONFIRMED",
      notes: updatedNotes,
      start_date: "2027-01-10",
      end_date: "2027-02-05",
    });

    // Reload the browser and verify the updated activity persisted.
    await page.reload();
    await expect(
      page.getByRole("heading", { name: "Global activity plan" }),
    ).toBeVisible();
    await page.getByLabel("Search activity windows").fill(updatedTitle);
    await expect(page.locator(".gantt-row")).toHaveCount(1);
    const persistedRow = activityRow(page, updatedTitle);
    await expect(persistedRow).toBeVisible();
    await expect(persistedRow.locator(".status-badge")).toHaveText(
      "Confirmed",
    );
    await expect(persistedRow.locator(".gantt-bar-note")).toHaveText(
      updatedNotes,
    );
    await expect(page.locator(".toolbar-meta")).toContainText(
      "1 activity window",
    );

    // Delete the test activity and verify UI + API cleanup.
    await persistedRow.locator(".gantt-row-label").click();
    const deleteDialog = page.getByRole("dialog", { name: updatedTitle });
    await expect(deleteDialog).toBeVisible();

    const confirmationMessage = new Promise<string>((resolve) => {
      page.once("dialog", async (browserDialog) => {
        const message = browserDialog.message();
        await browserDialog.accept();
        resolve(message);
      });
    });
    await deleteDialog
      .getByRole("button", { name: "Delete activity" })
      .click();
    expect(await confirmationMessage).toContain(gadActivityId);

    const deletedToast = page
      .locator(".toast-message")
      .filter({ hasText: `Deleted ${gadActivityId}` });
    await expect(deletedToast).toBeVisible();
    await expect(deleteDialog).toHaveCount(0);
    await expect(page.locator(".gantt-row")).toHaveCount(0);
    await expect(
      page.getByText("No activity windows match this view"),
    ).toBeVisible();

    expect(
      await fetchActivities(request, `q=${encodeURIComponent(updatedTitle)}`),
    ).toEqual([]);
    const finalActivities = await fetchActivities(request);
    expect(finalActivities).toHaveLength(initialActivities.length);
    expect(finalActivities.map((activity) => activity.id)).not.toContain(
      activityId,
    );
  });
});
