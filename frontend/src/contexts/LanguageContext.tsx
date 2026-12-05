import React, { createContext, useContext, useState } from "react";
import { type LanguageCode, SUPPORTED_LANGUAGES, translate } from "../i18n/translations";

interface LanguageContextValue {
  language: LanguageCode;
  setLanguage: (lang: LanguageCode) => void;
  t: (key: string) => string;
  languageName: string;
}

const LanguageContext = createContext<LanguageContextValue | undefined>(undefined);

const LANG_KEY = "weaveid_lang";

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [language, setLangState] = useState<LanguageCode>(() => {
    const saved = localStorage.getItem(LANG_KEY) as LanguageCode | null;
    if (saved && SUPPORTED_LANGUAGES.some((l) => l.code === saved)) return saved;
    return "en";
  });

  const setLanguage = (lang: LanguageCode) => {
    localStorage.setItem(LANG_KEY, lang);
    setLangState(lang);
  };

  const languageName = SUPPORTED_LANGUAGES.find((l) => l.code === language)?.label ?? "English";

  return (
    <LanguageContext.Provider
      value={{
        language,
        setLanguage,
        t: (key: string) => translate(language, key),
        languageName,
      }}
    >
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error("useLanguage must be used within LanguageProvider");
  return ctx;
}
