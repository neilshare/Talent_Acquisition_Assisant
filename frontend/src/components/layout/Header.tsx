import { Badge, Group, Stack, Text, ActionIcon, SegmentedControl, Burger, Tooltip, Box } from "@mantine/core";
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
    <Group h="100%" px="md" justify="space-between" wrap="nowrap">
      <Group gap="sm" wrap="nowrap">
        <Burger opened={opened} onClick={toggle} hiddenFrom="sm" size="sm" color="var(--mantine-color-gray-3)" />
        <Box
          style={{
            width: 42,
            height: 42,
            borderRadius: 12,
            display: "grid",
            placeItems: "center",
            background: "#12304a",
            border: "1px solid rgba(148, 163, 184, 0.22)",
          }}
        >
          <IconSearch size={22} stroke={1.9} color="#22d3ee" />
        </Box>
        <Stack gap={0}>
          <Group gap={6}>
            <Text fw={800} visibleFrom="sm" size="lg" c="gray.0">
              {t("app.title")}
            </Text>
            <Badge size="sm" variant="light" color="cyan">
              AI Recruit
            </Badge>
          </Group>
          <Text size="sm" c="gray.5" visibleFrom="sm">
            Talent analysis workspace
          </Text>
          <Text fw={700} hiddenFrom="sm" size="md" c="gray.0">
            Agent_TA
          </Text>
        </Stack>
      </Group>

      <Group gap="sm" wrap="nowrap">
        <SegmentedControl
          size="sm"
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
            color="cyan"
          >
            {colorScheme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}
          </ActionIcon>
        </Tooltip>
      </Group>
    </Group>
  );
}
