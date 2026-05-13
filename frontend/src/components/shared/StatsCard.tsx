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

const gradientMap: Record<string, [string, string]> = {
  indigo: ["#4263EB", "#7048E8"],
  grape: ["#7950F2", "#9775FA"],
  teal: ["#0CA678", "#20C997"],
  blue: ["#1971C2", "#339AF0"],
};

export function StatsCard({ icon, value, label, trend, trendValue, color }: StatsCardProps) {
  const gradient = gradientMap[color] || gradientMap.indigo;

  const TrendIcon = trend === "up" ? IconTrendingUp : trend === "down" ? IconTrendingDown : IconMinus;
  const trendColor = trend === "up" ? "teal" : trend === "down" ? "red" : "gray";

  return (
    <Paper
      withBorder
      p="lg"
      radius="md"
      style={{
        position: "relative",
        overflow: "hidden",
      }}
    >
      <Box
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          bottom: 0,
          width: 4,
          background: `linear-gradient(180deg, ${gradient[0]}, ${gradient[1]})`,
        }}
      />
      <Group justify="space-between" align="flex-start" pl={4}>
        <Stack gap={4}>
          <Text size="xs" c="dimmed" tt="uppercase" fw={600}>
            {label}
          </Text>
          <Text size="28px" fw={700} lh={1.1}>
            {value}
          </Text>
          {trend && trendValue && (
            <Group gap={4}>
              <TrendIcon size={14} color={`var(--mantine-color-${trendColor}-6)`} />
              <Text size="xs" c={`${trendColor}.6`} fw={500}>
                {trendValue}
              </Text>
            </Group>
          )}
        </Stack>
        <ThemeIcon variant="light" size="lg" color={color} radius="md">
          {icon}
        </ThemeIcon>
      </Group>
    </Paper>
  );
}
