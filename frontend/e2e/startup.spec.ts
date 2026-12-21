import {
  E2E_API_BASE,
  expect,
  fetchActivities,
  test,
} from "./support/fixtures";

test.describe("GADA startup", () => {
  test("application startup and API health", async ({ page, request }) => {
    const healthResponse = await request.get(`${E2E_API_BASE}/health`);
    expect(healthResponse.status()).toBe(200);
    const health = (await healthResponse.json()) as {
      status: string;
      database: string;
    };
    expect(health.status).toBe("ok");
    expect(health.database).toBe("ok");

    const seededActivities = await fetchActivities(request);
    expect(seededActivities).toHaveLength(16);

    const apiRequests: string[] = [];
    const pageErrors: string[] = [];
    page.on("request", (outgoing) => {
      if (outgoing.url().includes("/api/v1/")) {
        apiRequests.push(outgoing.url());
      }
    });
    page.on("pageerror", (error) => pageErrors.push(error.message));

    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Global activity plan" }),
    ).toBeVisible();
    await expect(
      page.getByText("Global Aurvin Drilling Activity").first(),
    ).toBeVisible();
    await expect(page.locator(".toolbar-meta")).toContainText(
      `${seededActivities.length} activity windows`,
    );
    await expect(page.locator(".gantt-row")).toHaveCount(
      seededActivities.length,
    );

    expect(apiRequests.length).toBeGreaterThan(0);
    expect(
      apiRequests.every((url) => url.startsWith(`${E2E_API_BASE}/`)),
    ).toBe(true);
    expect(apiRequests.some((url) => url.endsWith("/bootstrap"))).toBe(true);
    expect(pageErrors).toEqual([]);
  });
});
