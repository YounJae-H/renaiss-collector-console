export const AUTH_COOKIE_NAME = "renaiss_collector_session";
export const AUTH_MAX_AGE_SECONDS = 60 * 60 * 12;

export function getDashboardPassword(): string {
  return process.env.RENAISS_DASHBOARD_PASSWORD || process.env.DASHBOARD_PASSWORD || "";
}

export function getSessionSecret(): string {
  return (
    process.env.RENAISS_DASHBOARD_SESSION_SECRET ||
    process.env.DASHBOARD_SESSION_SECRET ||
    getDashboardPassword()
  );
}

export function isPublicDashboardPath(pathname: string): boolean {
  return (
    pathname === "/login" ||
    pathname === "/guide" ||
    pathname.startsWith("/guide/") ||
    pathname.startsWith("/cards/") ||
    pathname.startsWith("/api/login") ||
    pathname.startsWith("/api/logout") ||
    pathname.startsWith("/_next") ||
    pathname === "/favicon.ico"
  );
}

function isReservedDashboardPath(pathname: string): boolean {
  return pathname === "/api" || pathname.startsWith("/api/") || pathname.startsWith("/login");
}

export function safeNextPath(value: FormDataEntryValue | string | null | undefined): string {
  if (typeof value !== "string") {
    return "/";
  }

  const rawPathEnd = value.search(/[?#]/);
  const rawPath = rawPathEnd === -1 ? value : value.slice(0, rawPathEnd);
  if (
    !rawPath.startsWith("/") ||
    rawPath.startsWith("//") ||
    rawPath.includes("\\") ||
    /%(?:25)*(?:2f|5c)/i.test(rawPath)
  ) {
    return "/";
  }

  let decodedPath = rawPath;
  try {
    while (decodedPath.includes("%")) {
      decodedPath = decodeURIComponent(decodedPath);
    }
  } catch {
    return "/";
  }

  if (
    !decodedPath.startsWith("/") ||
    decodedPath.startsWith("//") ||
    decodedPath.includes("\\")
  ) {
    return "/";
  }

  try {
    const baseUrl = new URL("https://dashboard.invalid/");
    const candidateUrl = new URL(value, baseUrl);
    const inspectedPathUrl = new URL(decodedPath, baseUrl);
    if (
      candidateUrl.origin !== baseUrl.origin ||
      inspectedPathUrl.origin !== baseUrl.origin ||
      isReservedDashboardPath(candidateUrl.pathname) ||
      isReservedDashboardPath(inspectedPathUrl.pathname)
    ) {
      return "/";
    }
  } catch {
    return "/";
  }

  return value;
}

export function shouldUseSecureCookie(request: Request): boolean {
  const forwardedProto = request.headers.get("x-forwarded-proto");
  return request.url.startsWith("https://") || forwardedProto === "https";
}

export async function createAuthToken(password: string): Promise<string> {
  const secret = getSessionSecret();
  const payload = `${password}:${secret}`;
  const bytes = new TextEncoder().encode(payload);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}
