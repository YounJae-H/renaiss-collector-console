import type { Metadata } from "next";
import { Suspense } from "react";

import { GuideApp } from "@/components/guide/GuideApp";
import styles from "@/components/guide/GuideApp.module.css";
import { TelegramGuideBridge } from "@/components/guide/TelegramGuideBridge";

export const metadata: Metadata = {
  title: "Renaiss Collector Guide",
  description: "Public collector and operator guide for Renaiss Pack Bot"
};

function GuideLoadingFallback() {
  return (
    <main
      className={styles.guideLoading}
      role="status"
      aria-live="polite"
      aria-label="Loading Renaiss guide"
    >
      <span className={styles.loadingMark} aria-hidden="true">R</span>
    </main>
  );
}

export default function GuidePage() {
  return (
    <>
      <TelegramGuideBridge />
      <Suspense fallback={<GuideLoadingFallback />}>
        <GuideApp />
      </Suspense>
    </>
  );
}
