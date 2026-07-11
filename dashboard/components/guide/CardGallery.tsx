"use client";

import { useState } from "react";

import { GUIDE_CARDS } from "@/lib/guide-cards";
import type { GuideCopy } from "@/lib/guide-content";

import styles from "./GuideApp.module.css";

type CardGalleryProps = {
  copy: GuideCopy;
};

export function CardGallery({ copy }: CardGalleryProps) {
  const [failedFilenames, setFailedFilenames] = useState<Set<string>>(() => new Set());

  function markFailed(filename: string) {
    setFailedFilenames((current) => new Set(current).add(filename));
  }

  return (
    <section className={styles.gallerySection} id="gallery" aria-labelledby="gallery-title">
      <div className={styles.sectionHeading}>
        <p className={styles.eyebrow}>V3</p>
        <h2 id="gallery-title">{copy.galleryTitle}</h2>
        <p>{copy.galleryDescription}</p>
      </div>
      <div className={styles.cardGrid}>
        {GUIDE_CARDS.map((card) => {
          const isFailed = failedFilenames.has(card.filename);
          const rarity = copy.rarityValues[card.rarity];

          return (
            <figure className={`${styles.galleryCard} ${styles[card.tone]}`} key={card.filename}>
              <div className={styles.cardVisual}>
                {isFailed ? (
                  <div
                    className={styles.cardFallback}
                    role="img"
                    aria-label={`${card.name}: ${copy.imageUnavailableLabel}`}
                  >
                    <span>{card.name}</span>
                    <strong>{copy.gradeLabel} {card.grade}</strong>
                    <small>{copy.imageUnavailableLabel}</small>
                  </div>
                ) : (
                  <img
                    src={`/guide/cards/${card.filename}`}
                    alt={`${card.name}, ${copy.rarityLabel}: ${rarity}, ${copy.gradeLabel}: ${card.grade}`}
                    onError={() => markFailed(card.filename)}
                  />
                )}
              </div>
              <figcaption>
                <span>{copy.rarityLabel}: {rarity}</span>
                <strong>{card.name}</strong>
                <small>{copy.gradeLabel} {card.grade}</small>
              </figcaption>
            </figure>
          );
        })}
      </div>
    </section>
  );
}
