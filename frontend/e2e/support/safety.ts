const LIVE_PORTS = new Set(["8000", "5173", "55156"]);
const LOOPBACK_HOSTS = new Set(["127.0.0.1", "localhost", "::1"]);
const TEST_DATABASE_PATTERN = /^[a-z][a-z0-9_]*_test(?:_[a-z0-9]+)?$/;
const ALLOWED_SCHEME = "postgresql+psycopg:";

export const E2E_API_PORT = 8010;
export const E2E_WEB_PORT = 4173;
export const E2E_API_BASE_URL = `http://127.0.0.1:${E2E_API_PORT}/api/v1`;
export const E2E_WEB_BASE_URL = `http://127.0.0.1:${E2E_WEB_PORT}`;

function assertDedicatedPort(port: number, label: string): void {
  if (!Number.isInteger(port) || port < 1024 || port > 65535) {
    throw new Error(`Invalid ${label} port for E2E: ${port}`);
  }
  if (LIVE_PORTS.has(String(port))) {
    throw new Error(`Refusing live-service port ${port} for E2E ${label}.`);
  }
}

assertDedicatedPort(E2E_API_PORT, "API");
assertDedicatedPort(E2E_WEB_PORT, "web");

export function isForbiddenPort(port: string): boolean {
  return LIVE_PORTS.has(port);
}

export function isLoopbackHost(hostname: string): boolean {
  return LOOPBACK_HOSTS.has(hostname.toLowerCase());
}

export function requireSafeTestDatabaseUrl(
  env: NodeJS.ProcessEnv = process.env,
): string {
  const raw = (env.TEST_DATABASE_URL ?? "").trim();
  if (!raw) {
    throw new Error(
      "E2E requires TEST_DATABASE_URL to point at a disposable *_test " +
        "database. Refusing to fall back to DATABASE_URL or the Founder " +
        "live database.",
    );
  }

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error("TEST_DATABASE_URL is not a valid database URL.");
  }
  if (parsed.protocol !== ALLOWED_SCHEME) {
    throw new Error(
      `Refusing TEST_DATABASE_URL scheme ${parsed.protocol}; use ${ALLOWED_SCHEME}.`,
    );
  }
  if (parsed.search || parsed.hash) {
    throw new Error(
      "Refusing TEST_DATABASE_URL with query parameters or a fragment.",
    );
  }
  if (!isLoopbackHost(parsed.hostname)) {
    throw new Error(
      `Refusing non-loopback TEST_DATABASE_URL host: ${parsed.hostname}`,
    );
  }
  if (!parsed.port) {
    throw new Error("TEST_DATABASE_URL must specify an explicit port.");
  }
  if (LIVE_PORTS.has(parsed.port)) {
    throw new Error(
      `Refusing live-service port ${parsed.port} in TEST_DATABASE_URL.`,
    );
  }
  const database = parsed.pathname.replace(/^\//, "");
  if (!database || database.includes("/")) {
    throw new Error("TEST_DATABASE_URL has an invalid database path.");
  }
  if (!TEST_DATABASE_PATTERN.test(database)) {
    throw new Error(
      `Refusing database ${database}: E2E databases must end in _test or _test_<suffix>.`,
    );
  }
  return raw;
}

export function resolveViteApiBaseUrl(
  env: NodeJS.ProcessEnv = process.env,
): string {
  const provided = (env.VITE_API_BASE_URL ?? "").trim();
  if (provided && provided !== E2E_API_BASE_URL) {
    throw new Error(
      `Refusing VITE_API_BASE_URL=${provided}; E2E must target the dedicated ` +
        `test API ${E2E_API_BASE_URL}.`,
    );
  }
  return E2E_API_BASE_URL;
}

export function getE2EPython(env: NodeJS.ProcessEnv = process.env): string {
  return (env.GADA_E2E_PYTHON ?? "").trim() || "python";
}

export function buildServerEnv(
  overrides: Record<string, string>,
  unsetKeys: string[] = [],
): Record<string, string> {
  const env: Record<string, string> = {};
  for (const [key, value] of Object.entries(process.env)) {
    if (value === undefined || unsetKeys.includes(key)) continue;
    env[key] = value;
  }
  return { ...env, ...overrides };
}
