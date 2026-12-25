import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

import { LANGUAGE_OPTIONS } from "./contexts/settingsSchema.ts";
import en from './locales/en.json';

type Translation = { [key: string]: string | Translation };

const localeFiles = import.meta.glob<Translation>("./locales/*.json", {
  eager: true,
  import: "default",
});

export const availableTranslationLocales = new Set(
  Object.keys(localeFiles).map((path) => path.slice("./locales/".length, -".json".length)),
);

export function hasTranslationLocale(locale: string): boolean {
  return availableTranslationLocales.has(locale);
}

const resources = Object.fromEntries(
  LANGUAGE_OPTIONS.map(({ code }) => [
    code,
    {
      translation: localeFiles[`./locales/${code}.json`] ?? en,
    },
  ]),
);

i18n.use(initReactI18next).init({
  resources,
  lng: 'en',
  fallbackLng: 'en',
  supportedLngs: LANGUAGE_OPTIONS.map(({ code }) => code),
  interpolation: {
    escapeValue: false,
  },
});

export default i18n;