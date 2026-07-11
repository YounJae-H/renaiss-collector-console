import { NextRequest, NextResponse } from "next/server";

import {
  AUTH_COOKIE_NAME,
  createAuthToken,
  getDashboardPassword,
  isPublicDashboardPath
} from "./lib/auth";

export async function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  if (isPublicDashboardPath(pathname)) {
    return NextResponse.next();
  }

  const password = getDashboardPassword();
  const loginUrl = new URL("/login", request.url);
  loginUrl.searchParams.set("next", `${pathname}${search}`);

  if (!password) {
    loginUrl.searchParams.set("setup", "1");
    return NextResponse.redirect(loginUrl);
  }

  const expectedToken = await createAuthToken(password);
  const currentToken = request.cookies.get(AUTH_COOKIE_NAME)?.value;

  if (currentToken === expectedToken) {
    return NextResponse.next();
  }

  return NextResponse.redirect(loginUrl);
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"]
};
