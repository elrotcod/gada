import { execFileSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  getE2EPython,
  requireSafeTestDatabaseUrl,
} from "./support/safety";

const BACKEND_DIR = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../../backend",
);

export default async function globalTeardown(): Promise<void> {
  const testDatabaseUrl = requireSafeTestDatabaseUrl();
  const python = getE2EPython();
  try {
    const output = execFileSync(python, ["scripts/e2e_cleanup.py"], {
      cwd: BACKEND_DIR,
      env: {
        ...process.env,
        TEST_DATABASE_URL: testDatabaseUrl,
      },
      encoding: "utf-8",
      timeout: 60_000,
      stdio: ["ignore", "pipe", "pipe"],
    });
    if (output.trim()) console.log(output.trim());
  } catch (error) {
    const details =
      error instanceof Error ? error.message : String(error);
    throw new Error(`E2E global teardown failed: ${details}`);
  }
}
