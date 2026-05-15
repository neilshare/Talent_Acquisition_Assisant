import { Group, Title, Text, Stack, Paper, Box } from "@mantine/core";

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}

export function PageHeader({ title, subtitle, actions }: PageHeaderProps) {
  return (
    <Paper
      withBorder
      radius="lg"
      p="xl"
      mb="lg"
      style={{
        position: "relative",
        overflow: "hidden",
        background: "var(--agent-page-glass)",
        borderColor: "var(--agent-border)",
        boxShadow: "0 16px 36px rgba(15, 23, 42, 0.08)",
      }}
    >
      <Box
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(135deg, rgba(34, 211, 238, 0.08), rgba(96, 165, 250, 0.06))",
          pointerEvents: "none",
        }}
      />
      <Group justify="space-between" align="flex-start" style={{ position: "relative" }} wrap="wrap">
        <Stack gap={8} maw={820}>
          <Text size="md" tt="uppercase" fw={700} c="cyan.7" style={{ letterSpacing: "0.12em" }}>
            Recruitment intelligence
          </Text>
          <Title order={1}>
            {title}
          </Title>
          {subtitle && (
            <Text c="dimmed" size="md" lh={1.75}>
              {subtitle}
            </Text>
          )}
        </Stack>
        {actions && <Group>{actions}</Group>}
      </Group>
    </Paper>
  );
}
