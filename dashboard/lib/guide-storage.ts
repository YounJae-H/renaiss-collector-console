export const GUIDE_LOCALE_STORAGE_KEY = "renaiss-guide-locale";

export type GuideLocale = "en" | "ko";

export type GuideStorage = {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
};

export type GuideStorageProvider = () => GuideStorage | null | undefined;

export function readGuideLocale(getStorage: GuideStorageProvider): GuideLocale {
  try {
    return getStorage()?.getItem(GUIDE_LOCALE_STORAGE_KEY) === "ko" ? "ko" : "en";
  } catch {
    return "en";
  }
}

export function writeGuideLocale(getStorage: GuideStorageProvider, locale: GuideLocale): boolean {
  try {
    const storage = getStorage();
    if (!storage) return false;
    storage.setItem(GUIDE_LOCALE_STORAGE_KEY, locale);
    return true;
  } catch {
    return false;
  }
}
