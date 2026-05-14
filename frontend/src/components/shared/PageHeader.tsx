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
        background: "rgba(14, 20, 32, 0.88)",
      }}
    >
      <Box
        style={{
          position: "absolute",
          inset: 0,
          background: "rgba(34, 211, 238, 0.04)",
          pointerEvents: "none",
        }}
      />
      <Group justify="space-between" align="flex-start" style={{ position: "relative" }} wrap="wrap">
        <Stack gap={8} maw={820}>
          <Text size="md" tt="uppercase" fw={700} c="cyan.4" style={{ letterSpacing: "0.12em" }}>
            Recruitment intelligence
          </Text>
          <Title order={1} c="gray.0">
            {title}
          </Title>
          {subtitle && (
            <Text c="gray.4" size="md" lh={1.75}>
              {subtitle}
            </Text>
          )}
        </Stack>
        {actions && <Group>{actions}</Group>}
      </Group>
    </Paper>
  );
}
