import { Card, Stack, Text, SegmentedControl, Badge, Group } from "@mantine/core";
import { useMantineColorScheme } from "@mantine/core";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { useQuery } from "../../hooks/useApi";

async function checkHealth(): Promise<{ status: string; service: string }> {
  const resp = await fetch("/api/health");
  if (!resp.ok) throw new Error("Health check failed");
  return resp.json();
}

export function SettingsPage() {
  const { t } = useTranslation();
  const { colorScheme, setColorScheme } = useMantineColorScheme();
  const { data: health, loading, error } = useQuery(checkHealth, []);

  return (
    <>
      <PageHeader title={t("settings.title")} subtitle={t("settings.subtitle")} />

      <Stack gap="lg">
        <Card withBorder shadow="sm" radius="md" padding="lg">
          <Text fw={600} mb="md">{t("settings.theme_settings")}</Text>
          <SegmentedControl
            value={colorScheme}
            onChange={(v) => setColorScheme(v as "light" | "dark" | "auto")}
            data={[
              { value: "light", label: t("settings.theme_light") },
              { value: "dark", label: t("settings.theme_dark") },
              { value: "auto", label: t("settings.theme_auto") },
            ]}
          />
        </Card>

        <Card withBorder shadow="sm" radius="md" padding="lg">
          <Text fw={600} mb="md">系统状态</Text>
          <Group>
            <Text size="sm" c="dimmed">API 服务:</Text>
            {loading ? (
              <Badge variant="light" color="gray">检测中...</Badge>
            ) : error ? (
              <Badge variant="light" color="red">离线</Badge>
            ) : (
              <Badge variant="light" color="green">在线</Badge>
            )}
          </Group>
          {health && (
            <Text size="xs" c="dimmed" mt="xs">
              服务: {health.service} — 状态: {health.status}
            </Text>
          )}
        </Card>
      </Stack>
    </>
  );
}
