import { Paper, Group, Text, Stack, ThemeIcon, Box } from "@mantine/core";
import { IconTrendingUp, IconTrendingDown, IconMinus } from "@tabler/icons-react";

interface StatsCardProps {
  icon: React.ReactNode;
  value: string | number;
  label: string;
  trend?: "up" | "down" | "neutral";
  trendValue?: string;
  color: string;
}

const accentMap: Record<string, string> = {
  indigo: "#3b82f6",
  grape: "#8b5cf6",
  teal: "#14b8a6",
  blue: "#22d3ee",
};

export function StatsCard({ icon, value, label, trend, trendValue, color }: StatsCardProps) {
  const accent = accentMap[color] || accentMap.blue;

  const TrendIcon = trend === "up" ? IconTrendingUp : trend === "down" ? IconTrendingDown : IconMinus;
  const trendColor = trend === "up" ? "teal" : trend === "down" ? "red" : "gray";

  return (
    <Paper
      withBorder
      radius="lg"
      p="lg"
      style={{
        position: "relative",
        overflow: "hidden",
        background: "rgba(14, 20, 32, 0.88)",
      }}
    >
      <Box
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          bottom: 0,
          width: 4,
          background: accent,
        }}
      />
      <Group justify="space-between" align="flex-start" pl={4} style={{ position: "relative" }}>
        <Stack gap={8}>
          <Text size="sm" c="gray.5" tt="uppercase" fw={700} style={{ letterSpacing: "0.08em" }}>
            {label}
          </Text>
          <Text size="36px" fw={800} lh={1.05} c="gray.0">
            {value}
          </Text>
          {trend && trendValue && (
            <Group gap={6}>
              <TrendIcon size={14} color={`var(--mantine-color-${trendColor}-6)`} />
              <Text size="sm" c={`${trendColor}.4`} fw={600}>
                {trendValue}
              </Text>
            </Group>
          )}
        </Stack>
        <ThemeIcon variant="filled" color={color} size="lg" radius="md">
          {icon}
        </ThemeIcon>
      </Group>
    </Paper>
  );
}
