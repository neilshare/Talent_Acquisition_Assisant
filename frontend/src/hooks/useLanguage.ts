import { useCallback } from "react";
import { useLocalStorage } from "@mantine/hooks";
import { persistLanguage } from "../i18n";
import { useTranslation } from "react-i18next";

const STORAGE_KEY = "agent-ta-language";

export function useAppLanguage() {
  const [language, setLanguage] = useLocalStorage<string>({
    key: STORAGE_KEY,
    defaultValue: "zh",
  });
  const { i18n } = useTranslation();

  const switchLanguage = useCallback(
    (lang: string) => {
      setLanguage(lang);
      persistLanguage(lang);
    },
    [setLanguage]
  );

  return { language: language || "zh", switchLanguage };
}
