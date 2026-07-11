"use client";

import { usePathname } from "next/navigation";

export function AuthBar() {
  const pathname = usePathname();

  if (pathname === "/login" || pathname === "/guide" || pathname.startsWith("/guide/")) {
    return null;
  }

  return (
    <div className="authBar">
      <span>Renaiss Collector Console</span>
      <form action="/api/logout" method="post">
        <button type="submit" className="authLogout">
          Log out
        </button>
      </form>
    </div>
  );
}
