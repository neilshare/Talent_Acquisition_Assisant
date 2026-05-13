import { Group, Title, ActionIcon, SegmentedControl, Burger, Tooltip } from "@mantine/core";
import { IconSun, IconMoon, IconSearch } from "@tabler/icons-react";
import { useTranslation } from "react-i18next";

import type { MantineColorScheme } from "@mantine/core";

interface HeaderProps {
  opened: boolean;
  toggle: () => void;
  colorScheme: MantineColorScheme;
  onColorSchemeChange: (value: MantineColorScheme) => void;
  language: string;
  onLanguageChange: (value: string) => void;
}

export function Header({
  opened,
  toggle,
  colorScheme,
  onColorSchemeChange,
  language,
  onLanguageChange,
}: HeaderProps) {
  const { t } = useTranslation();

  return (
    <Group h="100%" px="md" justify="space-between">
      <Group>
        <Burger opened={opened} onClick={toggle} hiddenFrom="sm" size="sm" />
        <IconSearch size={26} stroke={1.8} color="var(--mantine-color-indigo-6)" />
        <Title order={4} visibleFrom="sm">
          {t("app.title")}
        </Title>
        <Title order={5} hiddenFrom="sm">
          Agent_TA
        </Title>
      </Group>

      <Group gap="sm">
        <SegmentedControl
          size="xs"
          value={language}
          onChange={(val) => onLanguageChange(val)}
          data={[
            { value: "zh", label: "中文" },
            { value: "en", label: "EN" },
          ]}
        />
        <Tooltip label={colorScheme === "dark" ? t("settings.theme_light") : t("settings.theme_dark")}>
          <ActionIcon
            variant="subtle"
            size="md"
            onClick={() => onColorSchemeChange(colorScheme === "dark" ? "light" : "dark")}
          >
            {colorScheme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}
          </ActionIcon>
        </Tooltip>
      </Group>
    </Group>
  );
}
