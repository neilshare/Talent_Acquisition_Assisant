import { NavLink, Text, Divider, Stack, Paper, Group, ThemeIcon } from "@mantine/core";
import { Link, useLocation } from "react-router-dom";
import {
  IconLayoutDashboard,
  IconFileDescription,
  IconFileText,
  IconSearch,
  IconArrowsLeftRight,
  IconHistory,
  IconSettings,
  IconSparkles,
} from "@tabler/icons-react";
import { useTranslation } from "react-i18next";

interface NavSection {
  label: string;
  items: { to: string; label: string; icon: React.ReactNode }[];
}

export function Sidebar() {
  const { t } = useTranslation();
  const { pathname } = useLocation();

  const sections: NavSection[] = [
    {
      label: t("nav.overview"),
      items: [{ to: "/", label: t("nav.dashboard"), icon: <IconLayoutDashboard size={20} stroke={1.5} /> }],
    },
    {
      label: t("nav.recruitment"),
      items: [
        { to: "/jds", label: t("nav.jds"), icon: <IconFileDescription size={20} stroke={1.5} /> },
        { to: "/resumes", label: t("nav.resumes"), icon: <IconFileText size={20} stroke={1.5} /> },
        { to: "/match", label: t("nav.match"), icon: <IconSearch size={20} stroke={1.5} /> },
      ],
    },
    {
      label: t("nav.tools"),
      items: [
        { to: "/comparison", label: t("nav.comparison"), icon: <IconArrowsLeftRight size={20} stroke={1.5} /> },
        { to: "/history", label: t("nav.history"), icon: <IconHistory size={20} stroke={1.5} /> },
      ],
    },
    {
      label: t("nav.system"),
      items: [{ to: "/settings", label: t("nav.settings"), icon: <IconSettings size={20} stroke={1.5} /> }],
    },
  ];

  return (
    <Stack gap="md" h="100%">
      <Paper radius="lg" p="md" withBorder>
        <Group gap="sm" align="flex-start">
          <ThemeIcon size="lg" radius="md" color="cyan" variant="filled">
            <IconSparkles size={18} />
          </ThemeIcon>
          <Stack gap={2}>
            <Text fw={700} size="md">
              Agent_TA
            </Text>
            <Text size="sm" c="dimmed">
              Pipeline for hiring insights
            </Text>
          </Stack>
        </Group>
      </Paper>

      <Stack gap="xs" style={{ flex: 1 }}>
        {sections.map((section, si) => (
          <div key={section.label}>
            {si > 0 && <Divider my="xs" style={{ borderColor: "var(--agent-border-soft)" }} />}
            <Text size="sm" fw={700} c="dimmed" tt="uppercase" px="sm" py={4} mt={si > 0 ? 4 : 0}>
              {section.label}
            </Text>
            {section.items.map((item) => (
              <NavLink
                key={item.to}
                component={Link}
                to={item.to}
                label={item.label}
                leftSection={item.icon}
                active={item.to === "/" ? pathname === "/" : pathname.startsWith(item.to)}
                variant="light"
                color="cyan"
              />
            ))}
          </div>
        ))}
      </Stack>
    </Stack>
  );
}
