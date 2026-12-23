import {
  expect,
  test as base,
  type APIRequestContext,
  type Page,
} from "@playwright/test";
import {
  E2E_API_BASE_URL,
  isForbiddenPort,
  isLoopbackHost,
} from "./safety";

export const E2E_API_BASE = E2E_API_BASE_URL;

/**
 * Every E2E page is guarded twice: requests to live-service ports or
 * non-loopback hosts are aborted, and any attempt fails the test during
 * teardown. This makes a misconfigured VITE_API_BASE_URL fail loudly instead
 * of touching the Founder workspace.
 */
export const test = base.extend({
  page: async ({ page }, provide) => {
    const blocked: string[] = [];
    await page.route("**/*", async (route) => {
      const requestUrl = new URL(route.request().url());
      if (
        !isLoopbackHost(requestUrl.hostname) ||
        isForbiddenPort(requestUrl.port)
      ) {
        blocked.push(requestUrl.toString());
        await route.abort("blockedbyclient");
        return;
      }
      await route.continue();
    });
    await provide(page);
    expect(
      blocked,
      `E2E must never call live services: ${blocked.join(", ")}`,
    ).toEqual([]);
  },
});

export { expect };

export interface BootstrapData {
  regions: {
    id: number;
    code: string;
    name: string;
  }[];
  countries: {
    id: number;
    code: string;
    name: string;
    region_id: number;
  }[];
  customers: {
    id: number;
    code: string;
    name: string;
    country_id: number;
    verification_status: string;
    is_active?: boolean;
  }[];
  rigs: {
    id: number;
    code: string;
    name: string;
    country_id: number;
    customer_id: number | null;
    verification_status: string;
    is_active?: boolean;
  }[];
  rig_owners: {
    id: number;
    code: string;
    name: string;
    country_id: number | null;
    verification_status: string;
    is_active?: boolean;
  }[];
  projects: {
    id: number;
    code: string;
    name: string;
    rig_id: number;
    customer_id: number;
  }[];
  companies: {
    id: number;
    code: string;
    name: string;
    service_types: { id: number; code: string }[];
  }[];
}

export interface ActivityRecord {
  id: number;
  gad_activity_id: string;
  title: string;
  status: string;
  notes: string | null;
  start_date: string;
  end_date: string;
  customer_id: number | null;
  rig_id: number;
  project_id: number | null;
  service_company_id: number;
  service_company: { id: number; code: string; name: string };
  service_companies: { id: number; code: string; name: string }[];
  rig: { name: string };
  project: { name: string } | null;
  customer: { name: string } | null;
  service_types: { code: string }[];
}

export async function fetchBootstrap(
  request: APIRequestContext,
): Promise<BootstrapData> {
  const response = await request.get(`${E2E_API_BASE}/bootstrap`);
  expect(response.ok(), "GET /bootstrap should succeed").toBeTruthy();
  return (await response.json()) as BootstrapData;
}

export async function fetchActivities(
  request: APIRequestContext,
  query = "",
): Promise<ActivityRecord[]> {
  const suffix = query ? `?${query}` : "";
  const response = await request.get(`${E2E_API_BASE}/activities${suffix}`);
  expect(response.ok(), "GET /activities should succeed").toBeTruthy();
  return (await response.json()) as ActivityRecord[];
}

export function activityRow(page: Page, title: string) {
  return page
    .locator(".gantt-row")
    .filter({ has: page.locator(".row-title", { hasText: title }) });
}
