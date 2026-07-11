"use client";

import { ExternalLink } from "lucide-react";

import type { GuideCopy, Locale } from "@/lib/guide-content";

import styles from "./GuideApp.module.css";

type GuideHeaderProps = {
  copy: GuideCopy;
  locale: Locale;
  onLocaleChange: (locale: Locale) => void;
};

export function GuideHeader({ copy, locale, onLocaleChange }: GuideHeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.headerInner}>
        <a className={styles.brand} href="#guide-top" aria-label={copy.brand}>
          <span className={styles.brandMark} aria-hidden="true">R</span>
          <span>{copy.brand}</span>
        </a>
        <div className={styles.headerActions}>
          <a
            className={styles.botLink}
            href="https://t.me/RenaissPackBot"
            target="_blank"
            rel="noreferrer"
          >
            <span>{copy.openBot}</span>
            <ExternalLink size={17} strokeWidth={2} aria-hidden="true" />
          </a>
          <div className={styles.localeControl} aria-label={copy.languageLabel}>
            <button
              className={styles.localeButton}
              type="button"
              aria-label={copy.languageOptions.en}
              aria-pressed={locale === "en"}
              onClick={() => onLocaleChange("en")}
            >
              EN
            </button>
            <span className={styles.localeDivider} aria-hidden="true">|</span>
            <button
              className={styles.localeButton}
              type="button"
              aria-label={copy.languageOptions.ko}
              aria-pressed={locale === "ko"}
              onClick={() => onLocaleChange("ko")}
            >
              KO
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
