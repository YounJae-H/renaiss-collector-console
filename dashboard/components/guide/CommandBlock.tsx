"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import type { GuideCommand, GuideCopy } from "@/lib/guide-content";

import styles from "./GuideApp.module.css";

type CopyStatus = "idle" | "copied" | "failed";

type CommandBlockProps = {
  item: GuideCommand;
  copy: GuideCopy;
};

export function CommandBlock({ item, copy }: CommandBlockProps) {
  const [status, setStatus] = useState<CopyStatus>("idle");
  const resetTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => () => {
    if (resetTimer.current) clearTimeout(resetTimer.current);
  }, []);

  async function copyCommand() {
    try {
      await navigator.clipboard.writeText(item.command);
      setStatus("copied");
    } catch {
      setStatus("failed");
    }

    if (resetTimer.current) clearTimeout(resetTimer.current);
    resetTimer.current = setTimeout(() => setStatus("idle"), 1800);
  }

  const copyLabel = status === "copied" ? copy.copied : copy.copy;
  const statusMessage = status === "copied" ? copy.copied : status === "failed" ? copy.copyFailed : "";

  return (
    <article className={styles.commandBlock}>
      <div className={styles.commandCopy}>
        <h3>{item.title}</h3>
        <p>{item.description}</p>
      </div>
      <div className={styles.commandRow}>
        <code className={styles.command}>{item.command}</code>
        <button
          className={styles.copyButton}
          type="button"
          onClick={copyCommand}
          aria-label={`${copyLabel}: ${item.command}`}
        >
          {status === "copied" ? <Check size={18} aria-hidden="true" /> : <Copy size={18} aria-hidden="true" />}
          <span>{copyLabel}</span>
        </button>
      </div>
      <p className={styles.expected}><strong>{copy.resultLabel}:</strong> {item.expected}</p>
      <span className={styles.copyStatus} aria-live="polite">{statusMessage}</span>
    </article>
  );
}
