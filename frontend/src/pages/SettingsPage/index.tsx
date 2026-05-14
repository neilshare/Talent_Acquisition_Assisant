import { Card, Stack, Text, SegmentedControl, Badge, Group, Paper } from "@mantine/core";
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
      <PageHeader
        title={t("settings.title")}
        subtitle={t("settings.subtitle")}
      />

      <Stack gap="lg">
        <Paper withBorder radius="lg" p="lg">
          <Text fw={800} size="md" mb="md" c="gray.0">
            {t("settings.theme_settings")}
          </Text>
          <SegmentedControl
            value={colorScheme}
            onChange={(v) => setColorScheme(v as "light" | "dark" | "auto")}
            data={[
              { value: "light", label: t("settings.theme_light") },
              { value: "dark", label: t("settings.theme_dark") },
              { value: "auto", label: t("settings.theme_auto") },
            ]}
            size="md"
          />
        </Paper>

        <Card withBorder shadow="sm" radius="lg" padding="lg">
          <Text fw={800} size="md" mb="md" c="gray.0">
            System status
          </Text>
          <Group align="center" mb="sm">
            <Text size="md" c="gray.4">
              API service:
            </Text>
            {loading ? (
              <Badge variant="filled" color="gray" size="md">
                Checking...
              </Badge>
            ) : error ? (
              <Badge variant="filled" color="red" size="md">
                Offline
              </Badge>
            ) : (
              <Badge variant="filled" color="cyan" size="md">
                Online
              </Badge>
            )}
          </Group>
          {health && (
            <Text size="md" c="gray.4">
              Service: {health.service} · Status: {health.status}
            </Text>
          )}
        </Card>
      </Stack>
    </>
  );
}
