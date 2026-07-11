"use client";

export default function Error({
  error,
  reset
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="shell">
      <section className="panel errorPanel">
        <p className="eyebrow">Renaiss Collector Console</p>
        <h1>Dashboard could not load.</h1>
        <p className="muted">{error.message}</p>
        <button className="primaryButton" onClick={reset}>
          Try again
        </button>
      </section>
    </main>
  );
}
