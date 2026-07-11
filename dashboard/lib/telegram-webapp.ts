export type TelegramEnvironment = {
  isTelegram: boolean;
  colorScheme: "light" | "dark" | null;
};

export function getTelegramEnvironment(): TelegramEnvironment {
  if (typeof window === "undefined") return { isTelegram: false, colorScheme: null };
  const webApp = (window as Window & { Telegram?: { WebApp?: { colorScheme?: "light" | "dark" } } }).Telegram?.WebApp;
  return { isTelegram: Boolean(webApp), colorScheme: webApp?.colorScheme ?? null };
}
