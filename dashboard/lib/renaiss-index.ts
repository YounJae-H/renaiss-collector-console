import "server-only";

export type RenaissFeaturedCard = {
  title: string;
  subtitle: string;
  fmv: string | null;
};

export type RenaissIndexReference = {
  source: string;
  sourceUrl: string;
  cards: RenaissFeaturedCard[];
  error: string | null;
};

const fallbackCards: RenaissFeaturedCard[] = [
  { title: "Featured slab data unavailable", subtitle: "Renaiss OS Index public API", fmv: null }
];

function pickString(value: unknown, fallbacks: string[] = []): string {
  if (typeof value === "string" && value.trim()) {
    return value.trim();
  }
  for (const fallback of fallbacks) {
    if (fallback.trim()) {
      return fallback.trim();
    }
  }
  return "Indexed collector card";
}

function formatFmv(value: unknown): string | null {
  if (value === null || value === undefined) {
    return null;
  }
  if (typeof value === "number" && Number.isFinite(value)) {
    return `$${value.toLocaleString("en-US")}`;
  }
  if (typeof value === "string" && value.trim()) {
    return value.trim().startsWith("$") ? value.trim() : `$${value.trim()}`;
  }
  return null;
}

function normalizeFeaturedCards(payload: unknown): RenaissFeaturedCard[] {
  const rawItems = Array.isArray(payload)
    ? payload
    : Array.isArray((payload as { data?: unknown })?.data)
      ? ((payload as { data: unknown[] }).data)
      : Array.isArray((payload as { cards?: unknown })?.cards)
        ? ((payload as { cards: unknown[] }).cards)
        : [];

  return rawItems.slice(0, 3).map((item) => {
    const row = item as Record<string, unknown>;
    const title = pickString(row.title ?? row.name ?? row.card_name, [
      String(row.set_name ?? ""),
      String(row.item_no ?? "")
    ]);
    const subtitle = pickString(row.subtitle ?? row.set_name ?? row.game, ["Renaiss OS Index"]);
    return {
      title,
      subtitle,
      fmv: formatFmv(row.fmv ?? row.fmv_usd ?? row.floor_price)
    };
  });
}

export async function getRenaissIndexReference(): Promise<RenaissIndexReference> {
  const sourceUrl = "https://index.renaissos.com/api-docs";
  try {
    const response = await fetch("https://api.renaissos.com/v1/cards/featured?limit=3", {
      cache: "no-store",
      signal: AbortSignal.timeout(1800)
    });
    if (!response.ok) {
      return {
        source: "Renaiss OS Index",
        sourceUrl,
        cards: fallbackCards,
        error: `Public API returned ${response.status}`
      };
    }
    const payload = await response.json();
    const cards = normalizeFeaturedCards(payload);
    return {
      source: "Renaiss OS Index",
      sourceUrl,
      cards: cards.length > 0 ? cards : fallbackCards,
      error: cards.length > 0 ? null : "No featured card rows returned"
    };
  } catch (error) {
    return {
      source: "Renaiss OS Index",
      sourceUrl,
      cards: fallbackCards,
      error: error instanceof Error ? error.message : "Renaiss Index request failed"
    };
  }
}
