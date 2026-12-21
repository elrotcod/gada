import {
  expect,
  fetchBootstrap,
  test,
} from "./support/fixtures";

test.describe("Master data", () => {
  test("lists Customers, Rigs, Projects and Rig Owners / Contractors", async ({
    page,
    request,
  }) => {
    const bootstrap = await fetchBootstrap(request);
    expect(bootstrap.customers).toHaveLength(61);
    expect(bootstrap.rigs).toHaveLength(57);
    expect(bootstrap.rig_owners).toHaveLength(30);
    expect(bootstrap.projects).toHaveLength(7);

    await page.goto("/");
    await page.getByRole("button", { name: "Master data" }).click();

    const dialog = page.getByRole("dialog", {
      name: "Customers, rigs, owners & projects",
    });
    await expect(dialog).toBeVisible();

    const sorted = (values: { name: string }[]) =>
      values
        .map((value) => value.name)
        .sort((left, right) => left.localeCompare(right));

    const directories = [
      {
        tab: /Customers \/ operators/,
        panel: "#master-panel-customers",
        count: bootstrap.customers.length,
        names: sorted(bootstrap.customers),
      },
      {
        tab: /^Rigs/,
        panel: "#master-panel-rigs",
        count: bootstrap.rigs.length,
        names: sorted(bootstrap.rigs),
      },
      {
        tab: /Rig owners \/ contractors/,
        panel: "#master-panel-owners",
        count: bootstrap.rig_owners.length,
        names: sorted(bootstrap.rig_owners),
      },
      {
        tab: /^Projects/,
        panel: "#master-panel-projects",
        count: bootstrap.projects.length,
        names: sorted(bootstrap.projects),
      },
    ];

    for (const directory of directories) {
      const tab = dialog.getByRole("tab", { name: directory.tab });
      await tab.click();
      await expect(tab).toHaveAttribute("aria-selected", "true");
      await expect(tab.locator(".directory-tab-count")).toHaveText(
        String(directory.count),
      );

      const panel = dialog.locator(directory.panel);
      await expect(panel).toBeVisible();
      const items = panel.locator(".company-list-item");
      await expect(items).toHaveCount(directory.count);
      await expect(items.first()).toContainText(directory.names[0]);
      await expect(items.last()).toContainText(
        directory.names[directory.names.length - 1],
      );
    }
  });

  test("filters rig owners by search, country and verification status", async ({
    page,
    request,
  }) => {
    const bootstrap = await fetchBootstrap(request);
    const owners = bootstrap.rig_owners;
    const total = owners.length;
    expect(total).toBe(30);

    await page.goto("/");
    await page.getByRole("button", { name: "Master data" }).click();
    const dialog = page.getByRole("dialog", {
      name: "Customers, rigs, owners & projects",
    });
    await dialog.getByRole("tab", { name: /Rig owners \/ contractors/ }).click();

    const panel = dialog.locator("#master-panel-owners");
    const list = panel.locator(".company-list-item");
    const summary = panel.locator(".directory-filter-summary");
    const search = panel.getByLabel("Search rig owners by name or code");
    const countrySelect = panel.getByLabel("Filter rig owners by country");
    const verificationSelect = panel.getByLabel(
      "Filter rig owners by verification status",
    );
    const clearFilters = panel.getByRole("button", { name: "Clear filters" });

    const summaryFor = (count: number) =>
      `Showing ${count} of ${total} rig owners`;
    const matchesSearch = (
      owner: { name: string; code: string },
      term: string,
    ) =>
      owner.name.toLowerCase().includes(term.toLowerCase()) ||
      owner.code.toLowerCase().includes(term.toLowerCase());

    await expect(summary).toHaveText(summaryFor(total));
    await expect(list).toHaveCount(total);

    // Search by name or code.
    const searchTerm = "Noble";
    const expectedSearch = owners.filter((owner) =>
      matchesSearch(owner, searchTerm),
    );
    expect(expectedSearch.length).toBeGreaterThan(0);
    expect(expectedSearch.length).toBeLessThan(total);
    await search.fill(searchTerm);
    await expect(summary).toHaveText(summaryFor(expectedSearch.length));
    await expect(list).toHaveCount(expectedSearch.length);
    for (const visibleName of await list.locator("strong").allTextContents()) {
      expect(
        expectedSearch.some((owner) => owner.name === visibleName),
      ).toBe(true);
    }
    await expect(clearFilters).toBeVisible();
    await clearFilters.click();
    await expect(summary).toHaveText(summaryFor(total));
    await expect(search).toHaveValue("");

    // Country filter.
    const australia = bootstrap.countries.find(
      (country) => country.code === "AU",
    );
    expect(australia).toBeTruthy();
    const expectedAustralia = owners.filter(
      (owner) => owner.country_id === australia!.id,
    );
    expect(expectedAustralia.length).toBeGreaterThan(0);
    expect(expectedAustralia.length).toBeLessThan(total);
    await countrySelect.selectOption({ label: australia!.name });
    await expect(summary).toHaveText(summaryFor(expectedAustralia.length));
    await expect(list).toHaveCount(expectedAustralia.length);
    await clearFilters.click();
    await expect(summary).toHaveText(summaryFor(total));
    await expect(countrySelect).toHaveValue("");

    // Verification filter.
    const partialStatus = "PARTIALLY_VERIFIED";
    const expectedPartial = owners.filter(
      (owner) => owner.verification_status === partialStatus,
    );
    expect(expectedPartial.length).toBeGreaterThan(0);
    expect(expectedPartial.length).toBeLessThan(total);
    await verificationSelect.selectOption(partialStatus);
    await expect(summary).toHaveText(summaryFor(expectedPartial.length));
    await expect(list).toHaveCount(expectedPartial.length);
    await expect(list.locator(".verification-pill")).toHaveText(
      expectedPartial.map(() => "Partially verified"),
    );

    // Combined search + country + verification filter.
    const sample = expectedPartial.find(
      (owner) => owner.country_id != null,
    );
    expect(sample).toBeTruthy();
    const sampleCountry = bootstrap.countries.find(
      (country) => country.id === sample!.country_id,
    );
    expect(sampleCountry).toBeTruthy();
    const combinedTerm = sample!.code;
    const expectedCombined = owners.filter(
      (owner) =>
        owner.country_id === sampleCountry!.id &&
        owner.verification_status === partialStatus &&
        matchesSearch(owner, combinedTerm),
    );
    expect(expectedCombined.length).toBeGreaterThan(0);
    await countrySelect.selectOption({ label: sampleCountry!.name });
    await search.fill(combinedTerm);
    await expect(summary).toHaveText(summaryFor(expectedCombined.length));
    await expect(list).toHaveCount(expectedCombined.length);
    for (const visibleName of await list.locator("strong").allTextContents()) {
      expect(
        expectedCombined.some((owner) => owner.name === visibleName),
      ).toBe(true);
    }

    await clearFilters.click();
    await expect(summary).toHaveText(summaryFor(total));
    await expect(list).toHaveCount(total);
    await expect(search).toHaveValue("");
    await expect(countrySelect).toHaveValue("");
    await expect(verificationSelect).toHaveValue("");
  });
});
