export type TelegramEnvironment = {
  isTelegram: boolean;
  colorScheme: "light" | "dark" | null;
};

type TelegramWebAppLike = {
  colorScheme?: "light" | "dark";
  platform?: string;
  ready?: () => void;
  expand?: () => void;
};

export type TelegramWindowLike = {
  Telegram?: { WebApp?: TelegramWebAppLike };
};

function callIfAvailable(callback: (() => void) | undefined) {
  try {
    callback?.();
  } catch {
    // Older Telegram clients must not prevent the public guide from rendering.
  }
}

export function initializeTelegramWebApp(
  scope: TelegramWindowLike | undefined =
    typeof window === "undefined" ? undefined : (window as TelegramWindowLike)
): TelegramEnvironment {
  const webApp = scope?.Telegram?.WebApp;
  if (!webApp?.platform || webApp.platform === "unknown") {
    return { isTelegram: false, colorScheme: null };
  }

  callIfAvailable(webApp.ready);
  callIfAvailable(webApp.expand);
  return { isTelegram: true, colorScheme: webApp.colorScheme ?? null };
}
