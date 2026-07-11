import { safeNextPath } from "@/lib/auth";

export const dynamic = "force-dynamic";

type LoginPageProps = {
  searchParams?: Promise<Record<string, string | string[] | undefined>>;
};

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

export default async function LoginPage({ searchParams }: LoginPageProps) {
  const resolvedSearchParams = await searchParams;
  const nextPath = safeNextPath(firstParam(resolvedSearchParams?.next));
  const hasError = firstParam(resolvedSearchParams?.error) === "1";
  const needsSetup = firstParam(resolvedSearchParams?.setup) === "1";

  return (
    <main className="loginShell">
      <section className="loginCard panel">
        <p className="eyebrow">Renaiss Collector Console</p>
        <h1>Operator Login</h1>
        <p className="heroCopy">
          Access campaign metrics, collector rankings, Campaign Pack opens, and
          Slab Card drop analytics.
        </p>

        {needsSetup ? (
          <div className="loginAlert">
            <strong>Dashboard password is not configured.</strong>
            <span>
              Set RENAISS_DASHBOARD_PASSWORD in dashboard/.env.local, then restart
              the dashboard server.
            </span>
          </div>
        ) : null}

        {hasError ? (
          <div className="loginAlert danger">
            <strong>Password did not match.</strong>
            <span>Please try again.</span>
          </div>
        ) : null}

        <form className="loginForm" action="/api/login" method="post">
          <input type="hidden" name="next" value={nextPath} />
          <label>
            Password
            <input
              type="password"
              name="password"
              autoComplete="current-password"
              disabled={needsSetup}
              required
            />
          </label>
          <button type="submit" disabled={needsSetup}>
            Log in
          </button>
        </form>
      </section>
    </main>
  );
}
