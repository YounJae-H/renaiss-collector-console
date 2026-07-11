"use client";

import { useEffect, useMemo, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import { CommandBlock } from "@/components/guide/CommandBlock";
import { CardGallery } from "@/components/guide/CardGallery";
import { GuideHeader } from "@/components/guide/GuideHeader";
import {
  GUIDE_CONTENT,
  normalizeGuideTab,
  type GuideTab,
  type Locale
} from "@/lib/guide-content";
import { readGuideLocale, writeGuideLocale } from "@/lib/guide-storage";

import styles from "./GuideApp.module.css";

export function GuideApp() {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const [locale, setLocale] = useState<Locale>("en");
  const [tab, setTab] = useState<GuideTab>(() => normalizeGuideTab(searchParams.get("tab")));
  const copy = GUIDE_CONTENT[locale];
  const activeCommands = useMemo(() => copy[tab], [copy, tab]);

  useEffect(() => {
    const previousLang = document.documentElement.lang;
    const savedLocale = readGuideLocale(() => window.localStorage);
    setLocale(savedLocale);
    document.documentElement.lang = savedLocale;

    return () => {
      document.documentElement.lang = previousLang;
    };
  }, []);

  useEffect(() => {
    setTab(normalizeGuideTab(searchParams.get("tab")));
  }, [searchParams]);

  function changeLocale(nextLocale: Locale) {
    setLocale(nextLocale);
    document.documentElement.lang = nextLocale;
    writeGuideLocale(() => window.localStorage, nextLocale);
  }

  function changeTab(nextTab: GuideTab) {
    const params = new URLSearchParams(searchParams.toString());
    if (nextTab === "operator") {
      params.set("tab", nextTab);
    } else {
      params.delete("tab");
    }
    const query = params.toString();
    setTab(nextTab);
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  }

  return (
    <main className={styles.guide} id="guide-top">
      <GuideHeader copy={copy} locale={locale} onLocaleChange={changeLocale} />
      <div className={styles.shell}>
        <section className={styles.intro} aria-labelledby="guide-title">
          <p className={styles.eyebrow}>Renaiss Pack Bot</p>
          <h1 id="guide-title">{copy.brand}</h1>
        </section>

        <div className={styles.tabList} role="group" aria-label={copy.brand}>
          {(["collector", "operator"] as const).map((item) => (
            <button
              className={styles.tabButton}
              type="button"
              key={item}
              aria-pressed={tab === item}
              onClick={() => changeTab(item)}
            >
              {copy.tabs[item]}
            </button>
          ))}
        </div>

        <div className={styles.guideLayout}>
          <nav className={styles.sectionNav} aria-label={copy.sectionNavLabel}>
            {tab === "collector" ? <a href="#quick-start">{copy.quickStartTitle}</a> : null}
            {tab === "operator" ? <a href="#operator-setup">{copy.operatorSetup.title}</a> : null}
            {tab === "operator" ? <a href="#operator-panel">{copy.operatorPanel.title}</a> : null}
            {tab === "operator" ? <a href="#operator-probability">{copy.operatorProbability.title}</a> : null}
            <a href="#commands">{copy.tabs[tab]}</a>
            {tab === "operator" ? <a href="#operator-safety">{copy.operatorSafety.title}</a> : null}
            <a href="#gallery">{copy.galleryTitle}</a>
            <a href="#scope">{copy.scopeTitle}</a>
          </nav>

          <div className={styles.content}>
            {tab === "collector" ? (
              <section className={styles.quickStart} id="quick-start" aria-labelledby="quick-start-title">
                <div className={styles.sectionHeading}>
                  <p className={styles.eyebrow}>01</p>
                  <h2 id="quick-start-title">{copy.quickStartTitle}</h2>
                </div>
                <ol className={styles.steps}>
                  {copy.quickStartSteps.map((step) => (
                    <li key={step.title}>
                      <strong>{step.title}</strong>
                      <span>{step.detail}</span>
                    </li>
                  ))}
                </ol>
              </section>
            ) : null}

            {tab === "operator" ? (
              <section className={styles.operatorSetup} id="operator-setup" aria-labelledby="operator-setup-title">
                <div className={styles.sectionHeading}>
                  <p className={styles.eyebrow}>{copy.operatorSetup.eyebrow}</p>
                  <h2 id="operator-setup-title">{copy.operatorSetup.title}</h2>
                </div>
                <ol className={styles.operatorSetupList}>
                  {copy.operatorSetup.items.map((item) => (
                    <li key={item.title}>
                      <strong>{item.title}</strong>
                      <span>{item.detail}</span>
                    </li>
                  ))}
                </ol>
              </section>
            ) : null}

            {tab === "operator" ? (
              <section className={styles.operatorPanel} id="operator-panel" aria-labelledby="operator-panel-title">
                <div className={styles.sectionHeading}>
                  <p className={styles.eyebrow}>{copy.operatorPanel.eyebrow}</p>
                  <h2 id="operator-panel-title">{copy.operatorPanel.title}</h2>
                </div>
                <ol className={styles.operatorPanelList}>
                  {copy.operatorPanel.items.map((item) => (
                    <li key={item.title}>
                      <strong>{item.title}</strong>
                      <span>{item.detail}</span>
                    </li>
                  ))}
                </ol>
              </section>
            ) : null}

            {tab === "operator" ? (
              <section className={styles.operatorProbability} id="operator-probability" aria-labelledby="operator-probability-title">
                <div className={styles.sectionHeading}>
                  <p className={styles.eyebrow}>{copy.operatorProbability.eyebrow}</p>
                  <h2 id="operator-probability-title">{copy.operatorProbability.title}</h2>
                  <p>{copy.operatorProbability.description}</p>
                </div>
                <ol className={styles.operatorProbabilityList}>
                  {copy.operatorProbability.items.map((item) => (
                    <li key={item.title}>
                      <strong>{item.title}</strong>
                      <code>{item.action}</code>
                      <span>{item.detail}</span>
                      <p className={styles.procedureResult}>
                        <strong>{copy.resultLabel}:</strong> {item.result}
                      </p>
                    </li>
                  ))}
                </ol>
              </section>
            ) : null}

            <section className={styles.commandSection} id="commands" aria-labelledby="commands-title">
              <div className={styles.sectionHeading}>
                <p className={styles.eyebrow}>02</p>
                <h2 id="commands-title">{copy.tabs[tab]}</h2>
              </div>
              <div className={styles.commandList}>
                {activeCommands.map((item) => <CommandBlock item={item} copy={copy} key={item.command} />)}
              </div>
            </section>

            {tab === "operator" ? (
              <section className={styles.operatorSafety} id="operator-safety" aria-labelledby="operator-safety-title">
                <div className={styles.sectionHeading}>
                  <p className={styles.eyebrow}>{copy.operatorSafety.eyebrow}</p>
                  <h2 id="operator-safety-title">{copy.operatorSafety.title}</h2>
                </div>
                <ul className={styles.operatorSafetyList}>
                  {copy.operatorSafety.items.map((item) => (
                    <li key={item.title}>
                      <strong>{item.title}</strong>
                      <span>{item.detail}</span>
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}

            <CardGallery copy={copy} />

            <section className={styles.scope} id="scope" aria-labelledby="scope-title">
              <div className={styles.sectionHeading}>
                <p className={styles.eyebrow}>{copy.referenceLabel}</p>
                <h2 id="scope-title">{copy.scopeTitle}</h2>
              </div>
              <ul>
                {copy.scopeItems.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </section>
          </div>
        </div>
      </div>
    </main>
  );
}
