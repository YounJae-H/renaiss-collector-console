export type GuideCard = {
  filename: string;
  name: string;
  rarity: "Common" | "Rare" | "Epic" | "Legendary" | "Black Label";
  grade: string;
  tone: "common" | "rare" | "epic" | "legendary" | "blackLabel";
};

export const GUIDE_CARDS: readonly GuideCard[] = [
  { filename: "genesis_signal_001_v3.png", name: "Genesis Signal #001", rarity: "Common", grade: "8.0", tone: "common" },
  { filename: "vault_prism_007_v3.png", name: "Vault Prism #007", rarity: "Rare", grade: "8.8", tone: "rare" },
  { filename: "collector_flame_014_v3.png", name: "Collector Flame #014", rarity: "Epic", grade: "9.4", tone: "epic" },
  { filename: "archive_key_021_v3.png", name: "Archive Key #021", rarity: "Legendary", grade: "9.8", tone: "legendary" },
  { filename: "origin_slab_099_v3.png", name: "Origin Slab #099", rarity: "Black Label", grade: "10.0", tone: "blackLabel" }
] as const;

export const GUIDE_CARD_FILENAMES = new Set(GUIDE_CARDS.map((card) => card.filename));
