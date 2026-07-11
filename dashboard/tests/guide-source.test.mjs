import assert from "node:assert/strict";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { getDashboardPassword, isPublicDashboardPath, safeNextPath } from "../lib/auth.ts";
import { GUIDE_CARD_FILENAMES } from "../lib/guide-cards.ts";

const ROOT = path.resolve(import.meta.dirname, "..");
const expectedV3Files = [
  "genesis_signal_001_v3.png",
  "vault_prism_007_v3.png",
  "collector_flame_014_v3.png",
  "archive_key_021_v3.png",
  "origin_slab_099_v3.png"
];
const collectorCommands = [
  "renaiss",
  "renaiss credits",
  "renaiss open pack",
  "renaiss collection",
  "renaiss drops",
  "renaiss rank",
  "renaiss rank all",
  "renaiss boosters",
  "renaiss wallet 0x1234567890abcdef1234567890abcdef12345678"
];
const operatorCommands = [
  "renaiss credits 5 grant",
  "renaiss credits 5 deduct",
  "renaiss credit chance 5",
  "renaiss card chances 5 10 20 25 40",
  "renaiss card 1 chance 0.5",
  "renaiss pack booster chance 5",
  "renaiss pack booster duration 7 days",
  "renaiss pack booster grant",
  "renaiss campaign pack booster grant",
  "renaiss settings",
  "renaiss status",
  "renaiss cards"
];
const guideContentPath = path.join(ROOT, "lib", "guide-content.ts");
const guideStoragePath = path.join(ROOT, "lib", "guide-storage.ts");
const telegramWebAppPath = path.join(ROOT, "lib", "telegram-webapp.ts");

function read(relative) {
  return fs.readFileSync(path.join(ROOT, relative), "utf8");
}

function sha256(filename) {
  return crypto.createHash("sha256").update(fs.readFileSync(filename)).digest("hex");
}

function commandFor(copy, command) {
  const item = copy.operator.find((candidate) => candidate.command === command);
  assert.ok(item, `${command} must exist`);
  return item;
}

function collectorCommandFor(copy, command) {
  const item = copy.collector.find((candidate) => candidate.command === command);
  assert.ok(item, `${command} must exist`);
  return item;
}

test("guide paths are public while dashboard and analytics routes stay private", () => {
  assert.equal(isPublicDashboardPath("/guide"), true);
  assert.equal(isPublicDashboardPath(`/guide/cards/${expectedV3Files[0]}`), true);

  for (const pathname of ["/", "/long-term", "/compare", "/seasons", "/chats/example"]) {
    assert.equal(isPublicDashboardPath(pathname), false, `${pathname} must remain private`);
  }
});

test("dashboard stays locked when no password is configured", () => {
  const previousRenaissPassword = process.env.RENAISS_DASHBOARD_PASSWORD;
  const previousDashboardPassword = process.env.DASHBOARD_PASSWORD;

  try {
    delete process.env.RENAISS_DASHBOARD_PASSWORD;
    delete process.env.DASHBOARD_PASSWORD;

    assert.equal(getDashboardPassword(), "");
    assert.equal(isPublicDashboardPath("/"), false);
  } finally {
    if (previousRenaissPassword === undefined) {
      delete process.env.RENAISS_DASHBOARD_PASSWORD;
    } else {
      process.env.RENAISS_DASHBOARD_PASSWORD = previousRenaissPassword;
    }

    if (previousDashboardPassword === undefined) {
      delete process.env.DASHBOARD_PASSWORD;
    } else {
      process.env.DASHBOARD_PASSWORD = previousDashboardPassword;
    }
  }

  const auth = read("lib/auth.ts");
  assert.doesNotMatch(auth, /(?:DEFAULT|DEMO)_DASHBOARD_PASSWORD/);
  assert.doesNotMatch(auth, /DASHBOARD_PASSWORD\s*(?:\|\||\?\?)\s*["'][^"']+["']/);
  assert.match(auth, /DASHBOARD_PASSWORD\s*\|\|\s*""/);
});

test("safeNextPath preserves valid local paths and final URL resolution stays same-origin", () => {
  const dashboardUrl = new URL("https://dashboard.example/current");
  const validPaths = [
    "/",
    "/guide",
    "/compare?range=30d#chart",
    "/chats/example?view=summary#activity",
    "/compare?q=100%25",
    "/guide#rate=100%25"
  ];

  for (const value of validPaths) {
    const safePath = safeNextPath(value);
    assert.equal(safePath, value);
    assert.equal(new URL(safePath, dashboardUrl).origin, dashboardUrl.origin);
  }
});

test("safeNextPath rejects raw and encoded authority forms before final URL resolution", () => {
  const dashboardUrl = new URL("https://dashboard.example/current");
  const unsafePaths = [
    "//evil.example",
    String.raw`\evil.example`,
    String.raw`\\evil.example`,
    String.raw`/\evil.example`,
    String.raw`/\\evil.example`,
    "/%2f%2fevil.example",
    "/%5c%5cevil.example",
    "/%2f%5cevil.example",
    "/%252f%252fevil.example",
    "/%255c%255cevil.example"
  ];

  for (const value of unsafePaths) {
    const safePath = safeNextPath(value);
    assert.equal(safePath, "/", `${value} must be rejected`);
    const resolved = new URL(safePath, dashboardUrl);
    assert.equal(resolved.origin, dashboardUrl.origin);
    assert.equal(resolved.pathname, "/");
  }
});

test("safeNextPath rejects reserved, non-string, and malformed encoded inputs without throwing", () => {
  const dashboardUrl = new URL("https://dashboard.example/current");
  const unsafeValues = [
    "/api/login",
    "/api/logout?next=/guide",
    "/login",
    "/login?next=/guide",
    "/%61pi/login",
    "/%6cogin",
    "/%E0%A4%A",
    "https://evil.example",
    null,
    undefined,
    42,
    {}
  ];

  for (const value of unsafeValues) {
    assert.doesNotThrow(() => safeNextPath(value));
    const safePath = safeNextPath(value);
    assert.equal(safePath, "/", `${String(value)} must be rejected`);
    assert.equal(new URL(safePath, dashboardUrl).origin, dashboardUrl.origin);
  }
});

test("safeNextPath rejects reserved routes after canonical dot-segment normalization", () => {
  const dashboardUrl = new URL("https://dashboard.example/current");
  const reservedPaths = [
    "/./login",
    "/foo/../login",
    "/foo/../api/login",
    "/%2e/login",
    "/foo/%2e%2e/login",
    "/foo/%2e%2e/api/login",
    "/foo/.%2e/login",
    "/foo/%2e./api/login",
    "/foo/%252e%252e/login",
    "/foo/%252e%252e/api/login"
  ];

  for (const value of reservedPaths) {
    const safePath = safeNextPath(value);
    assert.equal(safePath, "/", `${value} must not resolve to a reserved route`);
    const resolved = new URL(safePath, dashboardUrl);
    assert.equal(resolved.origin, dashboardUrl.origin);
    assert.equal(resolved.pathname, "/");
  }
});

test("guide card allowlist contains exactly the five canonical v3 files", () => {
  assert.equal(GUIDE_CARD_FILENAMES.size, 5);
  assert.deepEqual([...GUIDE_CARD_FILENAMES], expectedV3Files);
});

test("public card copies match every canonical v3 card byte for byte", () => {
  const canonicalRoot = path.resolve(ROOT, "..", "assets", "cards");
  const publicRoot = path.resolve(ROOT, "public", "cards");

  assert.deepEqual(
    fs.readdirSync(publicRoot).filter((name) => name.endsWith(".png")).sort(),
    [...expectedV3Files].sort()
  );

  for (const filename of expectedV3Files) {
    assert.equal(
      sha256(path.join(publicRoot, filename)),
      sha256(path.join(canonicalRoot, filename)),
      `${filename} must match the canonical Telegram card asset`
    );
  }
});

test("static guide card assets stay public while analytics routes stay private", () => {
  assert.equal(isPublicDashboardPath(`/cards/${expectedV3Files[0]}`), true);
  assert.equal(isPublicDashboardPath(`/guide/cards/${expectedV3Files[0]}`), true);
  assert.equal(isPublicDashboardPath("/"), false);
});

test("card gallery uses deployable static card URLs", () => {
  const gallery = read("components/guide/CardGallery.tsx");
  assert.match(gallery, /src=\{`\/cards\/\$\{card\.filename\}`\}/);
  assert.doesNotMatch(gallery, /\/guide\/cards\//);
  assert.equal(fs.existsSync(path.join(ROOT, "app", "guide", "cards", "[filename]", "route.ts")), false);
  assert.equal(fs.existsSync(path.join(ROOT, "lib", "guide-card-response.ts")), false);
});

test("guide chrome is hidden and the document defaults to English", () => {
  const authBar = read("components/AuthBar.tsx");
  assert.match(authBar, /pathname === "\/guide"/);
  assert.match(authBar, /pathname\.startsWith\("\/guide\/"\)/);

  const layout = read("app/layout.tsx");
  assert.match(layout, /<html lang="en">/);
});

test("typed bilingual guide content has complete English-first command coverage", async () => {
  assert.ok(fs.existsSync(guideContentPath), "guide content module must exist");

  const source = fs.readFileSync(guideContentPath, "utf8");
  assert.match(source, /export type Locale = "en" \| "ko";/);
  assert.match(source, /export type GuideTab = "collector" \| "operator";/);
  assert.match(source, /export type GuideCommand = \{/);
  assert.match(source, /export type GuideInfoSection = \{/);
  assert.match(source, /export type GuideCopy = \{/);
  assert.match(source, /export const GUIDE_CONTENT: Record<Locale, GuideCopy>/);

  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");
  assert.deepEqual(Object.keys(GUIDE_CONTENT), ["en", "ko"]);

  for (const locale of ["en", "ko"]) {
    const copy = GUIDE_CONTENT[locale];
    assert.deepEqual(copy.collector.map((item) => item.command), collectorCommands);
    assert.deepEqual(copy.operator.map((item) => item.command), operatorCommands);
    assert.deepEqual(Object.keys(copy).sort(), [
      "brand",
      "collector",
      "copied",
      "copy",
      "copyFailed",
      "galleryDescription",
      "galleryTitle",
      "gradeLabel",
      "imageUnavailableLabel",
      "languageLabel",
      "languageOptions",
      "openBot",
      "operator",
      "operatorPanel",
      "operatorProbability",
      "operatorSafety",
      "operatorSetup",
      "quickStartSteps",
      "quickStartTitle",
      "rarityLabel",
      "rarityValues",
      "referenceLabel",
      "resultLabel",
      "scopeItems",
      "scopeTitle",
      "sectionNavLabel",
      "tabs"
    ]);
  }
});

test("Korean guide copy is natural UTF-8 and keeps commands in English", async () => {
  assert.ok(fs.existsSync(guideContentPath), "guide content module must exist");

  const source = fs.readFileSync(guideContentPath, "utf8");
  assert.doesNotMatch(source, /\uFFFD/);

  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");
  const korean = GUIDE_CONTENT.ko;
  for (const item of [...korean.collector, ...korean.operator]) {
    assert.match(item.title, /\p{Script=Hangul}/u);
    assert.match(item.description, /\p{Script=Hangul}/u);
    assert.match(item.expected, /\p{Script=Hangul}/u);
  }
  for (const scopeItem of korean.scopeItems) {
    assert.match(scopeItem, /\p{Script=Hangul}/u);
  }
  for (const section of [korean.operatorSetup, korean.operatorSafety]) {
    assert.match(section.eyebrow, /\p{Script=Hangul}/u);
    assert.match(section.title, /\p{Script=Hangul}/u);
    for (const item of section.items) {
      assert.match(item.title, /\p{Script=Hangul}/u);
      assert.match(item.detail, /\p{Script=Hangul}/u);
    }
  }
  assert.deepEqual(korean.collector.map((item) => item.command), collectorCommands);
  assert.deepEqual(korean.operator.map((item) => item.command), operatorCommands);
});

test("guide content preserves the complete public scope limitations in both locales", async () => {
  assert.ok(fs.existsSync(guideContentPath), "guide content module must exist");

  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");
  assert.equal(GUIDE_CONTENT.en.scopeItems.length, 4);
  assert.equal(GUIDE_CONTENT.ko.scopeItems.length, 4);
  assert.deepEqual(GUIDE_CONTENT.en.scopeItems, [
    "Fictional off-chain cards only.",
    "No NFT minting or wallet signing.",
    "No physical card custody or marketplace listing.",
    "The Renaiss OS Index is beta reference data, not proof of value."
  ]);
  assert.deepEqual(GUIDE_CONTENT.ko.scopeItems, [
    "가상의 오프체인 카드만 제공합니다.",
    "NFT 민팅이나 지갑 서명은 하지 않습니다.",
    "실물 카드 보관이나 마켓플레이스 등록은 제공하지 않습니다.",
    "Renaiss OS Index는 베타 참고 데이터이며 가치의 증거가 아닙니다."
  ]);
});

test("quick start and collector rankings cover collection review and all-time results", async () => {
  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");

  for (const locale of ["en", "ko"]) {
    const copy = GUIDE_CONTENT[locale];
    assert.equal(copy.quickStartSteps.length, 4);
    assert.match(copy.quickStartSteps[3].detail, /Grouped Album Collection/);
    assert.deepEqual(copy.collector.map((item) => item.command), collectorCommands);
  }

  assert.deepEqual(collectorCommandFor(GUIDE_CONTENT.en, "renaiss rank all"), {
    command: "renaiss rank all",
    title: "View the all-time ranking",
    description: "Review the all-time collector ranking for the current community.",
    expected: "Collectors are ranked by their all-time score in the community."
  });
  assert.deepEqual(collectorCommandFor(GUIDE_CONTENT.ko, "renaiss rank all"), {
    command: "renaiss rank all",
    title: "전체 기간 랭킹 확인",
    description: "현재 커뮤니티 컬렉터의 전체 기간 랭킹을 확인한다.",
    expected: "커뮤니티의 전체 기간 점수 기준으로 컬렉터 순위가 표시된다."
  });

  assert.match(collectorCommandFor(GUIDE_CONTENT.en, "renaiss rank").description, /current Campaign/);
  assert.match(collectorCommandFor(GUIDE_CONTENT.ko, "renaiss rank").description, /현재 Campaign/);
});

test("operator setup and safety are typed bilingual non-command guidance", async () => {
  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");

  for (const locale of ["en", "ko"]) {
    const copy = GUIDE_CONTENT[locale];
    assert.equal(copy.operatorSetup.items.length, 4);
    assert.equal(copy.operatorSafety.items.length, 4);
    for (const item of [...copy.operatorSetup.items, ...copy.operatorSafety.items]) {
      assert.equal("command" in item, false);
    }
  }

  const setup = GUIDE_CONTENT.en.operatorSetup.items.map((item) => `${item.title} ${item.detail}`).join(" ");
  assert.match(setup, /BotFather/i);
  assert.match(setup, /ignored local environment file.*never paste.*guide.*chat.*repository/is);
  assert.match(setup, /privacy mode.*only when group activity counting is required/is);
  assert.match(setup, /isolated or test community.*only the permissions required/is);
  assert.match(setup, /password-protected route.*password and session secret.*locally.*public guide/is);

  const safety = GUIDE_CONTENT.en.operatorSafety.items.map((item) => `${item.title} ${item.detail}`).join(" ");
  assert.match(safety, /bot token.*database or Supabase URL\/password.*private chat and user data/is);
  assert.match(safety, /display-only wallet.*private keys or signatures/is);
  assert.match(safety, /original card IP.*real TCG or third-party IP assets/is);
  assert.match(safety, /beta Renaiss Index.*production value claim/is);
});

test("operator panel guide explains self-service Telegram admin setup and every DM control", async () => {
  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");

  for (const locale of ["en", "ko"]) {
    const panel = GUIDE_CONTENT[locale].operatorPanel;
    assert.equal(panel.items.length, 10);
    for (const item of panel.items) {
      assert.equal("command" in item, false);
    }
  }

  const english = GUIDE_CONTENT.en.operatorPanel.items.map((item) => `${item.title} ${item.detail}`).join(" ");
  assert.match(english, /Telegram (group|community) admin/i);
  assert.match(english, /\/allowchat/);
  assert.match(english, /renaiss settings.*private chat \(DM\)/is);
  assert.match(english, /Cards.*drop chances.*stock/is);
  assert.match(english, /Ranking.*Campaign.*all-time/is);
  assert.match(english, /Winners.*Collect Winners/is);
  assert.match(english, /Item Holders.*Item Log/is);
  assert.match(english, /Add Tier.*Remove Tier.*Quick Add Tier/is);
  assert.match(english, /Card Setup Guide/is);
  assert.match(english, /Operator Help.*Refresh Settings/is);
  assert.match(english, /selected community.*renaiss settings.*switch/is);

  const korean = GUIDE_CONTENT.ko.operatorPanel.items.map((item) => `${item.title} ${item.detail}`).join(" ");
  assert.match(korean, /Telegram.*관리자/u);
  assert.match(korean, /\/allowchat/);
  assert.match(korean, /개인 채팅\(DM\)/u);
  assert.match(korean, /선택한 커뮤니티/u);
});

test("operator probability guide documents exact DM commands, button paths, ranges, and scope", async () => {
  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");

  for (const locale of ["en", "ko"]) {
    const section = GUIDE_CONTENT[locale].operatorProbability;
    assert.equal(section.items.length, 9);
    for (const item of section.items) {
      assert.equal(typeof item.action, "string");
      assert.ok(item.action.length > 0);
      assert.equal(typeof item.result, "string");
      assert.ok(item.result.length > 0);
    }
  }

  const english = JSON.stringify(GUIDE_CONTENT.en.operatorProbability);
  assert.match(english, /\/allowchat.*renaiss settings.*choose community/is);
  assert.match(english, /renaiss credit chance 5.*0.*100.*eligible message/is);
  assert.match(english, /renaiss card chances 5 10 20 25 40.*tier order.*100/is);
  assert.match(english, /Cards.*Tier.*Edit Chance.*renaiss card 1 chance 0\.5.*rebalanc/is);
  assert.match(english, /Edit Card Name.*Edit Total Stock.*Add Stock.*Remove Stock.*Reset Stock/is);
  assert.match(english, /does not upload or replace card artwork/i);
  assert.match(english, /renaiss pack booster chance 5.*Credit Drop Chance.*not.*card/is);
  assert.match(english, /renaiss pack booster duration 7 days.*1 minute.*365 days/is);
  assert.match(english, /renaiss cooldown 30.*renaiss minimum length 3.*eligible/is);
  assert.match(english, /Refresh Settings.*renaiss cards.*selected community.*switch/is);

  const korean = JSON.stringify(GUIDE_CONTENT.ko.operatorProbability);
  assert.match(korean, /선택한 커뮤니티/u);
  assert.match(korean, /Credit.*확률/u);
  assert.match(korean, /카드.*확률/u);
  assert.match(korean, /자동.*재분배/u);
  assert.match(korean, /카드 이미지.*교체/u);
});

test("operator reply metadata distinguishes mandatory replies from alternate booster targets", async () => {
  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");
  const boosterCommands = [
    "renaiss pack booster grant",
    "renaiss campaign pack booster grant"
  ];

  for (const locale of ["en", "ko"]) {
    const operator = GUIDE_CONTENT[locale].operator;
    assert.deepEqual(
      operator.filter((item) => item.replyRequired === true).map((item) => item.command),
      ["renaiss credits 5 grant", "renaiss credits 5 deduct"]
    );
    for (const command of boosterCommands) {
      assert.equal(commandFor(GUIDE_CONTENT[locale], command).replyRequired, undefined);
    }
  }
});

test("booster grants explain reply or username targeting and the DM username requirement", async () => {
  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");
  const boosterCommands = [
    "renaiss pack booster grant",
    "renaiss campaign pack booster grant"
  ];

  for (const command of boosterCommands) {
    const english = commandFor(GUIDE_CONTENT.en, command);
    assert.match(english.description, /replying in a community/i);
    assert.match(english.description, /optional @username argument/i);
    assert.match(english.description, /in DM, @username is required/i);
    assert.match(english.expected, /target/i);
    assert.match(english.expected, /expir/i);

    const korean = commandFor(GUIDE_CONTENT.ko, command);
    assert.match(korean.description, /커뮤니티에서는.*답장/u);
    assert.match(korean.description, /선택 사항인 @username 인수/u);
    assert.match(korean.description, /DM에서는 @username이 필수/u);
    assert.match(korean.expected, /대상/u);
    assert.match(korean.expected, /만료/u);
  }
});

test("settings copy follows group-to-DM and manageable-community selection behavior", async () => {
  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");
  const english = commandFor(GUIDE_CONTENT.en, "renaiss settings");
  assert.match(english.description, /in a group/i);
  assert.match(english.description, /private chat \(DM\)/i);
  assert.match(english.description, /manageable communities/i);
  assert.match(english.expected, /after a community is selected/i);
  assert.match(english.expected, /operator controls and current settings/i);

  const korean = commandFor(GUIDE_CONTENT.ko, "renaiss settings");
  assert.match(korean.description, /그룹에서는/u);
  assert.match(korean.description, /개인 채팅\(DM\)/u);
  assert.match(korean.description, /관리할 수 있는 커뮤니티/u);
  assert.match(korean.expected, /커뮤니티를 선택하면/u);
  assert.match(korean.expected, /운영자 제어와 현재 설정/u);
});

test("key collector outcomes remain behaviorally specific in both locales", async () => {
  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");
  const englishOpenPack = GUIDE_CONTENT.en.collector.find((item) => item.command === "renaiss open pack");
  const englishCollection = GUIDE_CONTENT.en.collector.find((item) => item.command === "renaiss collection");
  const englishWallet = GUIDE_CONTENT.en.collector.find((item) => item.command.startsWith("renaiss wallet "));
  assert.match(englishOpenPack?.expected ?? "", /sealed-slot board.*reveal frames.*v3 Slab Card image/i);
  assert.match(englishCollection?.expected ?? "", /summary.*single-photo or media-group gallery/i);
  assert.match(englishWallet?.expected ?? "", /display-only collector context/i);

  const koreanOpenPack = GUIDE_CONTENT.ko.collector.find((item) => item.command === "renaiss open pack");
  const koreanCollection = GUIDE_CONTENT.ko.collector.find((item) => item.command === "renaiss collection");
  const koreanWallet = GUIDE_CONTENT.ko.collector.find((item) => item.command.startsWith("renaiss wallet "));
  assert.match(koreanOpenPack?.expected ?? "", /봉인된 슬롯 보드.*리빌 프레임.*v3 Slab Card 이미지/u);
  assert.match(koreanCollection?.expected ?? "", /요약.*단일 사진 또는 미디어 그룹 갤러리/u);
  assert.match(koreanWallet?.expected ?? "", /표시 전용 컬렉터 정보/u);
});

test("guide locale and tab normalizers always return public defaults", async () => {
  assert.ok(fs.existsSync(guideContentPath), "guide content module must exist");

  const { normalizeGuideTab, normalizeLocale } = await import("../lib/guide-content.ts");
  assert.equal(normalizeLocale("ko"), "ko");
  assert.equal(normalizeLocale("en"), "en");
  assert.equal(normalizeLocale("KO"), "en");
  assert.equal(normalizeLocale(null), "en");
  assert.equal(normalizeLocale(undefined), "en");
  assert.equal(normalizeGuideTab("operator"), "operator");
  assert.equal(normalizeGuideTab("collector"), "collector");
  assert.equal(normalizeGuideTab("admin"), "collector");
  assert.equal(normalizeGuideTab(null), "collector");
  assert.equal(normalizeGuideTab(undefined), "collector");
});

test("guide-only sources do not import database or environment dependencies", () => {
  for (const file of [guideContentPath, guideStoragePath, telegramWebAppPath]) {
    assert.ok(fs.existsSync(file), `${path.basename(file)} must exist`);
    const source = fs.readFileSync(file, "utf8");
    assert.doesNotMatch(source, /RENAISS_DATABASE_URL|process\.env/);
    assert.doesNotMatch(source, /from\s+["'](?:pg|@supabase\/supabase-js)["']/);
  }
});

test("Telegram adapter initializes presentation without identity data", async () => {
  assert.ok(fs.existsSync(telegramWebAppPath), "Telegram adapter module must exist");

  const source = fs.readFileSync(telegramWebAppPath, "utf8");
  assert.doesNotMatch(source, /initData|initDataUnsafe|fetch\(|localStorage|sessionStorage/i);

  const { initializeTelegramWebApp } = await import("../lib/telegram-webapp.ts");
  const calls = [];
  const environment = initializeTelegramWebApp({
    Telegram: {
      WebApp: {
        colorScheme: "dark",
        platform: "android",
        ready: () => calls.push("ready"),
        expand: () => calls.push("expand")
      }
    }
  });

  assert.deepEqual(environment, { isTelegram: true, colorScheme: "dark" });
  assert.deepEqual(calls, ["ready", "expand"]);
  assert.deepEqual(initializeTelegramWebApp({}), { isTelegram: false, colorScheme: null });
  assert.deepEqual(
    initializeTelegramWebApp({ Telegram: { WebApp: { platform: "unknown" } } }),
    { isTelegram: false, colorScheme: null }
  );
  assert.doesNotThrow(() => initializeTelegramWebApp({
    Telegram: { WebApp: { platform: "ios", ready: () => { throw new Error("old client"); } } }
  }));
});

test("guide mounts the official Telegram SDK bridge without identity handling", () => {
  const page = read("app/guide/page.tsx");
  const bridge = read("components/guide/TelegramGuideBridge.tsx");
  const styles = read("components/guide/GuideApp.module.css");

  assert.match(page, /<TelegramGuideBridge\s*\/>/);
  assert.match(bridge, /https:\/\/telegram\.org\/js\/telegram-web-app\.js/);
  assert.match(bridge, /initializeTelegramWebApp/);
  assert.match(bridge, /data-telegram-mini-app|dataset\.telegramMiniApp/);
  assert.doesNotMatch(bridge, /initData|initDataUnsafe|fetch\(/i);
  assert.match(styles, /--tg-viewport-stable-height/);
  assert.match(styles, /--tg-theme-bg-color/);
  assert.match(styles, /safe-area-inset-bottom/);
});

test("public docs expose the Mini App deployment and preserve its security boundary", () => {
  const rootReadme = fs.readFileSync(path.resolve(ROOT, "..", "README.md"), "utf8");
  const deployment = fs.readFileSync(
    path.resolve(ROOT, "..", "docs", "MINI_APP_DEPLOYMENT.md"),
    "utf8"
  );

  assert.match(rootReadme, /MINI_APP_DEPLOYMENT\.md/);
  assert.match(deployment, /Root Directory.*`dashboard`/is);
  assert.match(deployment, /Collector Guide/);
  assert.match(deployment, /\/guide/);
  assert.match(deployment, /read-only/i);
  assert.match(deployment, /initData/i);
  assert.match(deployment, /server/i);
  assert.match(deployment, /validat/i);
  assert.doesNotMatch(deployment, /RENAISS_BOT_TOKEN\s*=|postgres(?:ql)?:\/\//i);
});

test("public guide route is isolated from dashboard data dependencies", () => {
  const pagePath = path.join(ROOT, "app", "guide", "page.tsx");
  assert.ok(fs.existsSync(pagePath), "guide page must exist");

  const page = fs.readFileSync(pagePath, "utf8");
  assert.match(page, /import \{ GuideApp \} from "@\/components\/guide\/GuideApp"/);
  assert.match(page, /<GuideApp \/>/);
  assert.doesNotMatch(page, /@\/lib\/(?:kpi|db)/);
});

test("public guide route wraps search-param client state in an accessible Suspense fallback", () => {
  const page = read("app/guide/page.tsx");
  assert.match(page, /import \{ Suspense \} from "react"/);
  assert.match(page, /<Suspense fallback=\{<GuideLoadingFallback \/>\}>/);
  assert.match(page, /<GuideApp \/>/);
  assert.match(page, /role="status"/);
  assert.match(page, /aria-live="polite"/);
  assert.match(page, /aria-label="Loading Renaiss guide"/);
});

test("guide app persists locale, updates document language, and shares tab state", () => {
  const guideAppPath = path.join(ROOT, "components", "guide", "GuideApp.tsx");
  assert.ok(fs.existsSync(guideAppPath), "GuideApp must exist");

  const guideApp = fs.readFileSync(guideAppPath, "utf8");
  assert.match(guideApp, /useSearchParams/);
  assert.match(guideApp, /readGuideLocale/);
  assert.match(guideApp, /writeGuideLocale/);
  assert.match(guideApp, /document\.documentElement\.lang/);
  assert.match(guideApp, /new URLSearchParams/);
  assert.match(guideApp, /router\.replace/);
  assert.match(guideApp, /scroll: false/);
  assert.doesNotMatch(guideApp, /window\.localStorage\.(?:getItem|setItem)/);
  assert.doesNotMatch(guideApp, /@\/lib\/(?:kpi|db)/);
});

test("guide locale storage helpers survive unavailable and throwing storage", async () => {
  assert.ok(fs.existsSync(guideStoragePath), "guide storage helper must exist");
  const {
    GUIDE_LOCALE_STORAGE_KEY,
    readGuideLocale,
    writeGuideLocale
  } = await import("../lib/guide-storage.ts");

  assert.equal(GUIDE_LOCALE_STORAGE_KEY, "renaiss-guide-locale");
  assert.equal(readGuideLocale(() => null), "en");
  assert.equal(readGuideLocale(() => { throw new Error("storage blocked"); }), "en");
  assert.equal(readGuideLocale(() => ({
    getItem() { throw new Error("read blocked"); },
    setItem() {}
  })), "en");
  assert.equal(readGuideLocale(() => ({
    getItem() { return "ko"; },
    setItem() {}
  })), "ko");
  assert.equal(readGuideLocale(() => ({
    getItem() { return "unexpected"; },
    setItem() {}
  })), "en");

  let persisted = null;
  assert.equal(writeGuideLocale(() => ({
    getItem() { return null; },
    setItem(key, value) { persisted = [key, value]; }
  }), "ko"), true);
  assert.deepEqual(persisted, [GUIDE_LOCALE_STORAGE_KEY, "ko"]);
  assert.equal(writeGuideLocale(() => null, "ko"), false);
  assert.equal(writeGuideLocale(() => { throw new Error("storage blocked"); }, "ko"), false);
  assert.equal(writeGuideLocale(() => ({
    getItem() { return null; },
    setItem() { throw new Error("write blocked"); }
  }), "ko"), false);
});

test("guide app updates locale before persistence and renders operator guidance in order", () => {
  const guideApp = read("components/guide/GuideApp.tsx");
  const styles = read("components/guide/GuideApp.module.css");

  assert.match(guideApp, /readGuideLocale\(\(\) => window\.localStorage\)/);
  assert.match(
    guideApp,
    /setLocale\(nextLocale\);\s*document\.documentElement\.lang = nextLocale;\s*writeGuideLocale\(\(\) => window\.localStorage, nextLocale\)/s
  );
  assert.match(guideApp, /href="#operator-setup"/);
  assert.match(guideApp, /href="#operator-panel"/);
  assert.match(guideApp, /href="#operator-probability"/);
  assert.match(guideApp, /href="#operator-safety"/);
  const setupIndex = guideApp.indexOf('id="operator-setup"');
  const panelIndex = guideApp.indexOf('id="operator-panel"');
  const probabilityIndex = guideApp.indexOf('id="operator-probability"');
  const commandsIndex = guideApp.indexOf('id="commands"');
  const safetyIndex = guideApp.indexOf('id="operator-safety"');
  assert.ok(setupIndex >= 0 && setupIndex < panelIndex, "operator setup must render before the DM panel guide");
  assert.ok(panelIndex < probabilityIndex, "DM panel guide must render before probability operations");
  assert.ok(probabilityIndex < commandsIndex, "probability operations must render before commands");
  assert.ok(safetyIndex > commandsIndex, "operator safety must render after commands");
  assert.match(guideApp, /<ol className=\{styles\.operatorSetupList\}>/);
  assert.match(guideApp, /className=\{styles\.operatorPanel\}/);
  assert.match(guideApp, /className=\{styles\.operatorPanelList\}/);
  assert.match(guideApp, /className=\{styles\.operatorProbability\}/);
  assert.match(guideApp, /className=\{styles\.operatorProbabilityList\}/);
  assert.match(guideApp, /<code>\{item\.action\}<\/code>/);
  assert.match(guideApp, /\{item\.result\}/);
  assert.match(guideApp, /className=\{styles\.operatorSafety\}/);
  assert.match(styles, /\.operatorSetupList\s*\{/);
  assert.match(styles, /\.operatorPanelList\s*\{/);
  assert.match(styles, /\.operatorProbabilityList\s*\{/);
  assert.match(styles, /\.operatorSafety\s*\{/);
  assert.doesNotMatch(styles, /\.operator(?:SetupList|PanelList|Safety)[^{]*\{[^}]*border-radius/s);
});

test("guide restores the previous document language and avoids competing locale effects", () => {
  const guideApp = read("components/guide/GuideApp.tsx");
  assert.match(guideApp, /const previousLang = document\.documentElement\.lang/);
  assert.match(guideApp, /return \(\) => \{/);
  assert.match(guideApp, /document\.documentElement\.lang = previousLang/);
  assert.doesNotMatch(
    guideApp,
    /useEffect\(\(\) => \{\s*document\.documentElement\.lang = locale;\s*\}, \[locale\]\)/s
  );
});

test("collector and operator mode uses ordinary pressed buttons instead of incomplete tabs", () => {
  const guideApp = read("components/guide/GuideApp.tsx");
  const styles = read("components/guide/GuideApp.module.css");
  assert.match(guideApp, /aria-pressed=\{tab === item\}/);
  assert.doesNotMatch(guideApp, /role="tablist"|role="tab"|aria-selected/);
  assert.match(styles, /\.tabButton\[aria-pressed="true"\]\s*\{/);
  assert.doesNotMatch(styles, /\.tabButton\[aria-selected=/);
});

test("all reusable guide labels and rarity display values are localized", async () => {
  const { GUIDE_CONTENT } = await import("../lib/guide-content.ts");
  const english = GUIDE_CONTENT.en;
  const korean = GUIDE_CONTENT.ko;

  assert.equal(english.resultLabel, "Result");
  assert.equal(english.referenceLabel, "Reference");
  assert.equal(english.sectionNavLabel, "Guide sections");
  assert.equal(english.gradeLabel, "Grade");
  assert.equal(english.rarityLabel, "Rarity");
  assert.equal(english.imageUnavailableLabel, "Image unavailable");
  assert.deepEqual(english.languageOptions, { en: "English", ko: "Korean" });
  assert.deepEqual(english.rarityValues, {
    Common: "Common",
    Rare: "Rare",
    Epic: "Epic",
    Legendary: "Legendary",
    "Black Label": "Black Label"
  });
  assert.doesNotMatch(JSON.stringify(english), /\p{Script=Hangul}/u);

  for (const value of [
    korean.resultLabel,
    korean.referenceLabel,
    korean.sectionNavLabel,
    korean.gradeLabel,
    korean.rarityLabel,
    korean.imageUnavailableLabel,
    ...Object.values(korean.languageOptions),
    ...Object.values(korean.rarityValues)
  ]) {
    assert.match(value, /\p{Script=Hangul}/u);
  }
  assert.deepEqual(korean.rarityValues, {
    Common: "일반",
    Rare: "레어",
    Epic: "에픽",
    Legendary: "전설",
    "Black Label": "블랙 라벨"
  });
});

test("guide components render localized labels instead of hard-coded metadata", () => {
  const guideApp = read("components/guide/GuideApp.tsx");
  const header = read("components/guide/GuideHeader.tsx");
  const commandBlock = read("components/guide/CommandBlock.tsx");
  const cardGallery = read("components/guide/CardGallery.tsx");

  assert.match(guideApp, /aria-label=\{copy\.sectionNavLabel\}/);
  assert.match(guideApp, /\{copy\.referenceLabel\}/);
  assert.match(header, /copy\.languageOptions\.en/);
  assert.match(header, /copy\.languageOptions\.ko/);
  assert.match(commandBlock, /\{copy\.resultLabel\}/);
  assert.doesNotMatch(commandBlock, />Result:</);
  assert.match(cardGallery, /copy\.rarityValues\[card\.rarity\]/);
  assert.match(cardGallery, /copy\.rarityLabel/);
  assert.match(cardGallery, /copy\.gradeLabel/);
  assert.match(cardGallery, /copy\.imageUnavailableLabel/);
  assert.doesNotMatch(cardGallery, />Grade |image unavailable/);
});

test("guide header and command controls are touch-safe, accessible, and icon-backed", () => {
  const headerPath = path.join(ROOT, "components", "guide", "GuideHeader.tsx");
  const commandBlockPath = path.join(ROOT, "components", "guide", "CommandBlock.tsx");
  assert.ok(fs.existsSync(headerPath), "GuideHeader must exist");
  assert.ok(fs.existsSync(commandBlockPath), "CommandBlock must exist");

  const header = fs.readFileSync(headerPath, "utf8");
  assert.match(header, /ExternalLink/);
  assert.match(header, /EN/);
  assert.match(header, /KO/);
  assert.match(header, /https:\/\/t\.me\/RenaissPackBot/);
  assert.match(header, /target="_blank"/);
  assert.match(header, /rel="noreferrer"/);

  const commandBlock = fs.readFileSync(commandBlockPath, "utf8");
  assert.match(commandBlock, /Copy/);
  assert.match(commandBlock, /Check/);
  assert.match(commandBlock, /navigator\.clipboard\.writeText/);
  assert.match(commandBlock, /1800/);
  assert.match(commandBlock, /aria-live/);
  assert.match(commandBlock, /aria-label/);
});

test("gallery uses canonical cards with fallback and scoped CSS protects mobile layout", () => {
  const galleryPath = path.join(ROOT, "components", "guide", "CardGallery.tsx");
  const stylesPath = path.join(ROOT, "components", "guide", "GuideApp.module.css");
  assert.ok(fs.existsSync(galleryPath), "CardGallery must exist");
  assert.ok(fs.existsSync(stylesPath), "guide CSS module must exist");

  const gallery = fs.readFileSync(galleryPath, "utf8");
  assert.match(gallery, /GUIDE_CARDS/);
  assert.match(gallery, /\/cards\//);
  assert.match(gallery, /onError/);
  assert.match(gallery, /failedFilenames/);
  assert.doesNotMatch(gallery, /@\/lib\/(?:kpi|db)/);

  const styles = fs.readFileSync(stylesPath, "utf8");
  assert.match(styles, /min-height:\s*44px/);
  assert.match(styles, /aspect-ratio:\s*2\s*\/\s*3/);
  assert.match(styles, /prefers-reduced-motion/);
  assert.match(styles, /overflow-wrap:\s*anywhere/);
  assert.match(styles, /letter-spacing:\s*0/);
  assert.doesNotMatch(styles, /linear-gradient|radial-gradient/);
});

test("mobile section navigation keeps horizontal access while hiding native scrollbars", () => {
  const styles = read("components/guide/GuideApp.module.css");
  assert.match(
    styles,
    /\.sectionNav\s*\{[^}]*overflow-x:\s*auto;[^}]*scrollbar-width:\s*none;/s
  );
  assert.match(
    styles,
    /\.sectionNav::\-webkit-scrollbar\s*\{[^}]*display:\s*none;[^}]*\}/s
  );
});
