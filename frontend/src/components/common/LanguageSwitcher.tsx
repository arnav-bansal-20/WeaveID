import { Languages } from "lucide-react";
import { type LanguageCode, SUPPORTED_LANGUAGES } from "../../i18n/translations";
import { useLanguage } from "../../contexts/LanguageContext";

export function LanguageSwitcher({ compact = false }: { compact?: boolean }) {
  const { language, setLanguage } = useLanguage();

  return (
    <label className="inline-flex items-center gap-2 rounded-lg border border-[#B68B45]/40 bg-[#FFFCF6] px-2.5 py-1.5 text-sm text-[#26231F] shadow-xs">
      <Languages className="h-4 w-4 text-[#722F37]" aria-hidden="true" />
      {!compact && <span className="sr-only sm:not-sr-only font-medium text-xs text-[#722F37]">Language</span>}
      <select
        aria-label="Select interface and AI language"
        value={language}
        onChange={(e) => setLanguage(e.target.value as LanguageCode)}
        className={`bg-transparent font-medium text-[#26231F] focus:outline-none cursor-pointer min-w-0 truncate ${compact ? "max-w-[84px] sm:max-w-none" : ""}`}
      >
        {SUPPORTED_LANGUAGES.map((l) => (
          <option key={l.code} value={l.code}>
            {l.nativeLabel} ({l.label})
          </option>
        ))}
      </select>
    </label>
  );
}
