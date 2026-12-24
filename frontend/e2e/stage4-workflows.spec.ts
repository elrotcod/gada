import { randomUUID } from "node:crypto";
import {
  E2E_API_BASE,
  expect,
  fetchActivities,
  fetchBootstrap,
  test,
} from "./support/fixtures";

test.describe("Stage 4 workflows", () => {
  test("switches between all four Gantt modes using the same unique Activity records without mutating data", async ({
    page,
    request,
  }) => {
    const baseline = await fetchActivities(request);
    expect(baseline).toHaveLength(16);
    const expectedIds = baseline
      .map((activity) => activity.id)
      .sort((left, right) => left - right);
    const expectedGads = baseline
      .map((activity) => activity.gad_activity_id)
      .sort();

    const nonGetActivityRequests: string[] = [];
    page.on("request", (requestEvent) => {
      const requestUrl = new URL(requestEvent.url());
      if (
        requestUrl.pathname.endsWith("/activities") &&
        requestEvent.method() !== "GET"
      ) {
        nonGetActivityRequests.push(
          `${requestEvent.method()} ${requestUrl.pathname}`,
        );
      }
    });

    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Global activity plan" }),
    ).toBeVisible();
    const card = page.locator(".gantt-card");
    await expect(card).toHaveAttribute("data-gantt-mode", "service_company");
    await expect(card).toHaveAttribute("data-activity-count", "16");
    await expect(card.locator(".gantt-row").first()).toBeVisible();

    const adiRow = card.locator(
      '.gantt-row[data-gad-activity-id="GAD-ADI0000001"]',
    );
    await expect(adiRow).toContainText("illustrative ADI sample");
    await expect(adiRow.locator(".status-badge")).toHaveText("Proposed");
    await expect(adiRow.locator(".source-chip")).toHaveText("ADI");
    await expect(adiRow.locator(".source-chip svg")).toHaveCount(0);
    await expect(adiRow).not.toContainText("Verified against Santos");
    await expect(
      card
        .locator('.gantt-row[data-gad-activity-id="GAD-AU0001"]')
        .locator(".source-chip"),
    ).toHaveText("SAMPLE");

    const modes = [
      { mode: "clients", button: "By Clients", corner: "Client / operator" },
      { mode: "rigs", button: "By Rigs", corner: "Drilling rig" },
      { mode: "country", button: "By Country", corner: "Country" },
      {
        mode: "service_company",
        button: "By Service Company",
        corner: "Service company",
      },
    ] as const;

    for (const { mode, button, corner } of modes) {
      await page
        .getByRole("group", { name: "Gantt grouping" })
        .getByRole("button", { name: button, exact: true })
        .click();
      await expect(card).toHaveAttribute("data-gantt-mode", mode);
      await expect(card).toHaveAttribute("data-activity-count", "16");
      await expect(card.locator(".gantt-corner-eyebrow")).toHaveText(corner);

      const rows = card.locator(".gantt-row");
      const rowIds = await rows.evaluateAll((elements) =>
        elements.map((element) =>
          Number(element.getAttribute("data-activity-id")),
        ),
      );
      const rowGads = await rows.evaluateAll((elements) =>
        elements.map((element) => element.getAttribute("data-gad-activity-id")),
      );
      expect([...new Set(rowIds)].sort((left, right) => left - right)).toEqual(
        expectedIds,
      );
      expect([...new Set(rowGads)].sort()).toEqual(expectedGads);

      if (mode === "rigs") {
        const groupMetas = await card
          .locator(".gantt-group-row .group-meta")
          .allInnerTexts();
        expect(groupMetas.length).toBeGreaterThan(0);
        expect(
          groupMetas.every((meta) => meta.includes("Well: not recorded")),
        ).toBe(true);
      }
    }

    expect(nonGetActivityRequests).toEqual([]);
  });

  test("rig picker keeps unassigned rigs selectable regardless of customer and syncs hierarchy without inventing a customer", async ({
    page,
    request,
  }) => {
    const bootstrap = await fetchBootstrap(request);
    const australia = bootstrap.countries.find(
      (country) => country.code === "AU",
    );
    const india = bootstrap.countries.find((country) => country.code === "IN");
    expect(australia).toBeTruthy();
    expect(india).toBeTruthy();
    const oceania = bootstrap.regions.find(
      (region) => region.id === australia!.region_id,
    );
    const asia = bootstrap.regions.find(
      (region) => region.id === india!.region_id,
    );
    const ongc = bootstrap.customers.find((customer) =>
      customer.name.includes("ONGC"),
    );
    expect(oceania).toBeTruthy();
    expect(asia).toBeTruthy();
    expect(ongc).toBeTruthy();

    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Global activity plan" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "New activity" }).click();
    const dialog = page.getByRole("dialog", {
      name: "Add to the operational plan",
    });
    await expect(dialog).toBeVisible();

    const region = dialog.getByLabel("Region");
    const country = dialog.getByLabel("Country");
    const customer = dialog.getByRole("combobox", {
      name: "Customer / operator",
    });
    const rig = dialog.getByRole("combobox", { name: "Drilling rig" });
    const project = dialog.getByRole("combobox", { name: "Project" });

    await expect(region).toHaveValue(String(oceania!.id));
    await expect(country).toHaveValue(String(australia!.id));
    await expect(customer).toHaveValue("Beach Energy");
    await expect(rig).toHaveValue("Atlas Predator 2");
    await expect(project).toHaveValue("Perth Basin Exploration 2027");

    // Changing the customer still allows unassigned rigs in the country.
    await customer.click();
    await customer.fill("Woodside Energy");
    await dialog.getByRole("option", { name: /Woodside Energy/ }).click();
    await expect(customer).toHaveValue("Woodside Energy");

    await rig.click();
    await rig.fill("Transocean Equinox");
    await dialog.getByRole("option", { name: /Transocean Equinox/ }).click();
    await expect(rig).toHaveValue("Transocean Equinox");
    await expect(customer).toHaveValue("");
    await expect(project).toHaveValue("");
    await expect(project).toBeDisabled();
    await expect(region).toHaveValue(String(oceania!.id));
    await expect(country).toHaveValue(String(australia!.id));

    // Selecting a customer-linked rig restores its stored customer and project.
    await rig.click();
    await rig.fill("Atlas Predator 2");
    await dialog.getByRole("option", { name: /Atlas Predator 2/ }).click();
    await expect(rig).toHaveValue("Atlas Predator 2");
    await expect(customer).toHaveValue("Beach Energy");
    await expect(project).toHaveValue("Perth Basin Exploration 2027");
    await expect(region).toHaveValue(String(oceania!.id));
    await expect(country).toHaveValue(String(australia!.id));

    // The same unassigned/linked behaviour holds in another country.
    await region.selectOption(String(asia!.id));
    await country.selectOption(String(india!.id));
    await expect(region).toHaveValue(String(asia!.id));
    await expect(country).toHaveValue(String(india!.id));

    await rig.click();
    await rig.fill("Parameswara");
    await dialog.getByRole("option", { name: /Parameswara/ }).click();
    await expect(rig).toHaveValue("Parameswara");
    await expect(customer).toHaveValue("");
    await expect(project).toHaveValue("");
    await expect(project).toBeDisabled();
    await expect(region).toHaveValue(String(asia!.id));
    await expect(country).toHaveValue(String(india!.id));

    await rig.click();
    await rig.fill("C.E. Thornton");
    await dialog.getByRole("option", { name: /C\.E\. Thornton/ }).click();
    await expect(rig).toHaveValue("C.E. Thornton");
    await expect(customer).toHaveValue(ongc!.name);
    await expect(project).toHaveValue("");
    await expect(project).toBeDisabled();
    await expect(region).toHaveValue(String(asia!.id));
    await expect(country).toHaveValue(String(india!.id));

    page.once("dialog", (browserDialog) => void browserDialog.accept());
    await dialog.getByRole("button", { name: "Cancel" }).click();
    await expect(dialog).toHaveCount(0);
  });

  test("switches the primary service company on create and edit while preserving both linked companies", async ({
    page,
    request,
  }) => {
    const bootstrap = await fetchBootstrap(request);
    const ofi = bootstrap.companies.find((company) => company.code === "OFI");
    const slb = bootstrap.companies.find((company) => company.code === "SLB");
    expect(ofi).toBeTruthy();
    expect(slb).toBeTruthy();

    const uniqueSuffix = `${Date.now()}-${randomUUID().slice(0, 8)}`;
    const title = `E2E-${uniqueSuffix}-primary-company`;
    let createdId: number | null = null;

    try {
      await page.goto("/");
      await expect(
        page.getByRole("heading", { name: "Global activity plan" }),
      ).toBeVisible();
      await page.getByRole("button", { name: "New activity" }).click();
      const createDialog = page.getByRole("dialog", {
        name: "Add to the operational plan",
      });
      await expect(createDialog).toBeVisible();

      const ofiChipInitial = createDialog
        .locator(".company-chip")
        .filter({ hasText: "OFI" });
      await expect(ofiChipInitial).toContainText("Primary");
      await expect(
        createDialog.locator(".company-offering"),
      ).toContainText("primary OFI");

      await createDialog.locator(".company-multi-picker input").fill("SLB");
      const slbOption = createDialog
        .locator(".company-multi-menu .search-select-option")
        .filter({ hasText: "SLB" });
      await expect(slbOption).toHaveCount(1);
      await slbOption.click();

      const createChips = createDialog.locator(".company-chip");
      await expect(createChips).toHaveCount(2);
      const slbChip = createChips.filter({ hasText: "SLB" });
      await slbChip.getByRole("button", { name: "Make SLB primary" }).click();
      await expect(createDialog.locator(".company-offering")).toContainText(
        "primary SLB",
      );
      await expect(slbChip).toContainText("Primary");
      await expect(
        createChips
          .filter({ hasText: "OFI" })
          .getByRole("button", { name: "Make OFI primary" }),
      ).toBeVisible();

      await createDialog.getByLabel(/^Title/).fill(title);
      await createDialog.getByLabel("Start date").fill("2027-08-15");
      await createDialog.getByLabel("End date").fill("2027-08-25");
      await expect(
        createDialog.locator('.service-chip[aria-pressed="true"]'),
      ).toHaveCount(1);
      await expect(
        createDialog.locator('.service-chip[aria-pressed="true"]'),
      ).toContainText("ML");
      await createDialog
        .getByRole("button", { name: "Create activity" })
        .click();

      const createdToast = page
        .locator(".toast-message")
        .filter({ hasText: /^Created GAD-/ });
      await expect(createdToast).toBeVisible();
      const toastMatch = (await createdToast.innerText())
        .trim()
        .match(/^Created\s+(GAD-\S+)$/);
      expect(toastMatch).not.toBeNull();
      await expect(createDialog).toHaveCount(0);

      let records = await fetchActivities(
        request,
        `q=${encodeURIComponent(title)}`,
      );
      expect(records).toHaveLength(1);
      createdId = records[0].id;
      expect(records[0].gad_activity_id).toBe(toastMatch![1]);
      expect(records[0].service_company_id).toBe(slb!.id);
      expect(records[0].service_company.code).toBe("SLB");
      expect(
        new Set(records[0].service_companies.map((company) => company.id)),
      ).toEqual(new Set([ofi!.id, slb!.id]));
      expect(records[0].service_types.map((type) => type.code)).toEqual(["ML"]);

      // In By Service Company mode the activity produces one bar per company.
      const createdRows = page.locator(
        `.gantt-row[data-gad-activity-id="${toastMatch![1]}"]`,
      );
      await expect(createdRows).toHaveCount(2);
      const createdRowIds = await createdRows.evaluateAll((elements) =>
        elements.map((element) => element.getAttribute("data-activity-id")),
      );
      expect([...new Set(createdRowIds)]).toEqual([String(createdId)]);

      await page.reload();
      await expect(
        page.getByRole("heading", { name: "Global activity plan" }),
      ).toBeVisible();
      await page.getByLabel("Search activity windows").fill(title);
      await expect(page.locator(".gantt-card")).toHaveAttribute(
        "data-activity-count",
        "1",
      );
      const searchedRows = page.locator(
        `.gantt-row[data-gad-activity-id="${toastMatch![1]}"]`,
      );
      await expect(searchedRows).toHaveCount(2);
      await searchedRows.first().locator(".gantt-row-label").click();

      const editDialog = page.getByRole("dialog", { name: title });
      await expect(editDialog).toBeVisible();
      const editChips = editDialog.locator(".company-chip");
      await expect(editChips).toHaveCount(2);
      await expect(editDialog.locator(".company-offering")).toContainText(
        "primary SLB",
      );
      const editSlbChip = editChips.filter({ hasText: "SLB" });
      await expect(editSlbChip).toContainText("Primary");
      await expect(
        editSlbChip.getByRole("button", { name: "Make SLB primary" }),
      ).toHaveCount(0);

      await editChips
        .filter({ hasText: "OFI" })
        .getByRole("button", { name: "Make OFI primary" })
        .click();
      await expect(editDialog.locator(".company-offering")).toContainText(
        "primary OFI",
      );
      await editDialog.getByRole("button", { name: "Save changes" }).click();
      await expect(
        page
          .locator(".toast-message")
          .filter({ hasText: `Saved ${toastMatch![1]}` }),
      ).toBeVisible();
      await expect(editDialog).toHaveCount(0);

      records = await fetchActivities(
        request,
        `q=${encodeURIComponent(title)}`,
      );
      expect(records).toHaveLength(1);
      expect(records[0].service_company_id).toBe(ofi!.id);
      expect(records[0].service_company.code).toBe("OFI");
      expect(
        new Set(records[0].service_companies.map((company) => company.id)),
      ).toEqual(new Set([ofi!.id, slb!.id]));
      expect(records[0].service_types.map((type) => type.code)).toEqual(["ML"]);

      const deleted = await request.delete(
        `${E2E_API_BASE}/activities/${createdId}`,
      );
      expect(deleted.ok()).toBeTruthy();
      createdId = null;
      expect(
        await fetchActivities(request, `q=${encodeURIComponent(title)}`),
      ).toEqual([]);
      expect(await fetchActivities(request)).toHaveLength(16);
    } finally {
      if (createdId != null) {
        await request.delete(`${E2E_API_BASE}/activities/${createdId}`);
      }
    }
  });

  test("previews the current report scope and exports PDF and Excel using the previewed period", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Global activity plan" }),
    ).toBeVisible();
    const card = page.locator(".gantt-card");
    await expect(card).toHaveAttribute("data-activity-count", "16");
    await page
      .getByRole("group", { name: "Gantt grouping" })
      .getByRole("button", { name: "By Rigs", exact: true })
      .click();
    await expect(card).toHaveAttribute("data-gantt-mode", "rigs");

    await page
      .getByRole("button", { name: "Report", exact: true })
      .click();
    const dialog = page.getByRole("dialog", { name: "Activity report" });
    await expect(dialog).toBeVisible();
    const preview = dialog.locator(".report-preview");
    await expect(preview).toBeVisible();
    await expect(preview).toHaveAttribute("data-report-group-by", "rigs");

    const summaryValue = (label: string) =>
      dialog
        .locator(".report-summary > div")
        .filter({ hasText: label })
        .locator("strong");
    await expect(summaryValue("Grouping")).toHaveText("By Rigs");
    await expect(summaryValue("Unique activities")).toHaveText("16");
    await expect(summaryValue("Grouped bars")).toHaveText("16");

    const note = dialog.locator(".report-note");
    await expect(note).toContainText("Source and verification");
    await expect(note).toContainText("Illustrative sample records");
    await expect(note).toContainText("not confirmed");
    await expect(note).toContainText("Well is not recorded");
    await expect(
      dialog
        .locator(".report-filter-chip")
        .filter({ hasText: "Grouping: By Rigs" }),
    ).toBeVisible();

    const groupMetas = dialog.locator(".report-group-copy span");
    const groupMetaTexts = await groupMetas.allInnerTexts();
    expect(groupMetaTexts.length).toBeGreaterThan(0);
    expect(
      groupMetaTexts.every((meta) => meta.includes("Well: not recorded")),
    ).toBe(true);
    const reportRows = dialog.locator(".report-row");
    await expect(reportRows).toHaveCount(16);
    await expect(
      dialog.locator(".report-row-meta").first(),
    ).toContainText("Well: Not recorded");

    const adiReportRow = reportRows.filter({ hasText: "GAD-ADI0000001" });
    await expect(adiReportRow).toHaveCount(1);
    await expect(adiReportRow).toContainText("Proposed");
    await expect(adiReportRow).toContainText("Not manually verified");
    await expect(adiReportRow).toContainText(
      "Source: Aurvin Drilling Intelligence (ADI)",
    );
    await expect(adiReportRow).toContainText(
      "Source status: Illustrative sample — unverified",
    );
    await expect(adiReportRow).not.toContainText("Verified against Santos");

    const sampleReportRow = reportRows.filter({ hasText: "GAD-AU0001" });
    await expect(sampleReportRow).toHaveCount(1);
    await expect(sampleReportRow).toContainText(
      "Source: Illustrative sample data",
    );
    await expect(sampleReportRow).toContainText("Not manually verified");

    await dialog
      .getByRole("button", { name: "Close", exact: true })
      .click();
    await expect(dialog).toHaveCount(0);

    await page.getByLabel("Search activity windows").fill("GAD-AU0003");
    const targetRow = page.locator(
      '.gantt-row[data-gad-activity-id="GAD-AU0003"]',
    );
    await expect(targetRow).toHaveCount(1);
    await expect(targetRow.locator(".row-title")).toHaveText(
      "Mud logging + cementing support",
    );
    const targetActivityId = await targetRow.getAttribute("data-activity-id");
    expect(targetActivityId).not.toBeNull();

    await page
      .getByRole("button", { name: "Report", exact: true })
      .click();
    const scopedDialog = page.getByRole("dialog", { name: "Activity report" });
    await expect(scopedDialog).toBeVisible();
    const scopedPreview = scopedDialog.locator(".report-preview");
    await expect(scopedPreview).toBeVisible();
    await expect(scopedPreview).toHaveAttribute("data-report-group-by", "rigs");

    const scopedSummaryValue = (label: string) =>
      scopedDialog
        .locator(".report-summary > div")
        .filter({ hasText: label })
        .locator("strong");
    await expect(scopedSummaryValue("Unique activities")).toHaveText("1");
    await expect(scopedSummaryValue("Grouped bars")).toHaveText("1");
    const scopedChips = scopedDialog.locator(".report-filter-chip");
    await expect(
      scopedChips.filter({ hasText: "Grouping: By Rigs" }),
    ).toBeVisible();
    await expect(
      scopedChips.filter({ hasText: 'Search: "GAD-AU0003"' }),
    ).toBeVisible();

    const scopedRows = scopedDialog.locator(".report-row");
    await expect(scopedRows).toHaveCount(1);
    await expect(scopedRows).toHaveAttribute(
      "data-activity-id",
      targetActivityId!,
    );
    await expect(scopedRows).toContainText(
      "Mud logging + cementing support",
    );
    await expect(scopedRows).toContainText("GAD-AU0003");
    await expect(scopedRows.locator(".report-row-meta")).toContainText(
      "Rig: Ensign 970",
    );
    await expect(scopedRows.locator(".report-row-meta")).toContainText(
      "Well: Not recorded",
    );

    const periodStart = scopedDialog.getByLabel("Report period start");
    const periodEnd = scopedDialog.getByLabel("Report period end");
    await periodStart.fill("2027-01-01");
    await periodEnd.fill("2027-12-31");
    await scopedDialog
      .getByRole("button", { name: "Update preview" })
      .click();
    await expect(scopedSummaryValue("Period")).toHaveText(
      "2027-01-01 to 2027-12-31",
    );
    await expect(
      scopedChips.filter({
        hasText: "Period: 2027-01-01 to 2027-12-31",
      }),
    ).toBeVisible();
    await expect(scopedDialog.locator(".report-actions-note")).toHaveText(
      "Exports use the previewed period: 2027-01-01 to 2027-12-31",
    );
    await expect(scopedDialog.locator(".report-row")).toHaveCount(1);

    const pdfResponsePromise = page.waitForResponse(
      (response) =>
        response.url().includes("/reports/activities/export") &&
        response.url().includes("format=pdf") &&
        response.request().method() === "GET",
    );
    const pdfDownloadPromise = page.waitForEvent("download");
    await scopedDialog
      .getByRole("button", { name: "Download PDF" })
      .click();
    const [pdfResponse, pdfDownload] = await Promise.all([
      pdfResponsePromise,
      pdfDownloadPromise,
    ]);
    expect(pdfResponse.status()).toBe(200);
    expect(pdfResponse.headers()["content-disposition"] ?? "").toMatch(
      /filename="GADA-Activity-Plan-\d{4}-\d{2}-\d{2}-rigs-2027-01-01-to-2027-12-31\.pdf"/,
    );
    const pdfBuffer = await pdfResponse.body();
    expect(pdfBuffer.subarray(0, 5).toString("latin1")).toBe("%PDF-");
    expect(pdfBuffer.toString("latin1")).toContain("GAD-AU0003");
    expect(pdfDownload.suggestedFilename()).toMatch(
      /^GADA-Activity-Plan-\d{4}-\d{2}-\d{2}-rigs-2027-01-01-to-2027-12-31\.pdf$/,
    );

    const xlsxResponsePromise = page.waitForResponse(
      (response) =>
        response.url().includes("/reports/activities/export") &&
        response.url().includes("format=xlsx") &&
        response.request().method() === "GET",
    );
    const xlsxDownloadPromise = page.waitForEvent("download");
    await scopedDialog
      .getByRole("button", { name: "Download Excel" })
      .click();
    const [xlsxResponse, xlsxDownload] = await Promise.all([
      xlsxResponsePromise,
      xlsxDownloadPromise,
    ]);
    expect(xlsxResponse.status()).toBe(200);
    expect(xlsxResponse.headers()["content-disposition"] ?? "").toMatch(
      /filename="GADA-Activity-Plan-\d{4}-\d{2}-\d{2}-rigs-2027-01-01-to-2027-12-31\.xlsx"/,
    );
    const xlsxBuffer = await xlsxResponse.body();
    expect(xlsxBuffer.subarray(0, 2).toString("latin1")).toBe("PK");
    expect(xlsxDownload.suggestedFilename()).toMatch(
      /^GADA-Activity-Plan-\d{4}-\d{2}-\d{2}-rigs-2027-01-01-to-2027-12-31\.xlsx$/,
    );

    await periodStart.fill("2027-12-31");
    await periodEnd.fill("2027-01-01");
    await scopedDialog
      .getByRole("button", { name: "Update preview" })
      .click();
    const reportError = scopedDialog.locator(".report-error");
    await expect(reportError).toBeVisible();
    await expect(reportError).toContainText(
      "Report end date must be on or after start date",
    );
    await expect(scopedDialog.locator(".report-preview")).toHaveCount(0);
    await expect(
      scopedDialog.getByRole("button", { name: "Download PDF" }),
    ).toBeDisabled();
    await expect(
      scopedDialog.getByRole("button", { name: "Download Excel" }),
    ).toBeDisabled();
  });
});
