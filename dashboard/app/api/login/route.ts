import { NextRequest, NextResponse } from "next/server";

import {
  AUTH_COOKIE_NAME,
  AUTH_MAX_AGE_SECONDS,
  createAuthToken,
  getDashboardPassword,
  safeNextPath,
  shouldUseSecureCookie
} from "@/lib/auth";

export async function POST(request: NextRequest) {
  const formData = await request.formData();
  const password = getDashboardPassword();
  const inputPassword = formData.get("password");
  const nextPath = safeNextPath(formData.get("next"));

  if (!password) {
    const url = new URL("/login", request.url);
    url.searchParams.set("setup", "1");
    url.searchParams.set("next", nextPath);
    return NextResponse.redirect(url, { status: 303 });
  }

  if (typeof inputPassword !== "string" || inputPassword !== password) {
    const url = new URL("/login", request.url);
    url.searchParams.set("error", "1");
    url.searchParams.set("next", nextPath);
    return NextResponse.redirect(url, { status: 303 });
  }

  const response = NextResponse.redirect(new URL(nextPath, request.url), {
    status: 303
  });
  response.cookies.set(AUTH_COOKIE_NAME, await createAuthToken(password), {
    httpOnly: true,
    sameSite: "lax",
    secure: shouldUseSecureCookie(request),
    path: "/",
    maxAge: AUTH_MAX_AGE_SECONDS
  });

  return response;
}
