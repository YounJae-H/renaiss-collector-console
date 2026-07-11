"use client";

import Script from "next/script";
import { useCallback, useEffect, useRef } from "react";

import { initializeTelegramWebApp } from "@/lib/telegram-webapp";

export function TelegramGuideBridge() {
  const initialized = useRef(false);

  const initialize = useCallback(() => {
    if (initialized.current) return;

    const environment = initializeTelegramWebApp();
    if (!environment.isTelegram) return;

    initialized.current = true;
    document.documentElement.dataset.telegramMiniApp = "true";
    if (environment.colorScheme) {
      document.documentElement.dataset.telegramTheme = environment.colorScheme;
    }
  }, []);

  useEffect(() => {
    initialize();
    return () => {
      delete document.documentElement.dataset.telegramMiniApp;
      delete document.documentElement.dataset.telegramTheme;
    };
  }, [initialize]);

  return (
    <Script
      id="telegram-web-app-sdk"
      src="https://telegram.org/js/telegram-web-app.js"
      strategy="afterInteractive"
      onReady={initialize}
    />
  );
}
