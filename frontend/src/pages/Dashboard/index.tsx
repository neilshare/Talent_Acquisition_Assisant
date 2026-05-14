import { SimpleGrid, Card, Stack, Text, Timeline, Group } from "@mantine/core";
import {
  IconFileDescription,
  IconFileText,
  IconSearch,
  IconPercentage,
  IconClock,
} from "@tabler/icons-react";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { StatsCard } from "../../components/shared/StatsCard";
import { useQuery } from "../../hooks/useApi";
import { getStats } from "../../api/stats";
import { EmptyState } from "../../components/shared/EmptyState";

const ACTIVITY_ICONS: Record<string, React.ReactNode> = {
  jd_created: <IconFileDescription size={16} />,
  resume_uploaded: <IconFileText size={16} />,
  match_completed: <IconSearch size={16} />,
  candidate_hired: <IconPercentage size={16} />,
};

function formatTimeAgo(timestamp: string): string {
  const diff = Date.now() - new Date(timestamp).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

export function Dashboard() {
  const { t } = useTranslation();
  const { data: stats, loading } = useQuery(() => getStats());

  return (
    <>
      <PageHeader title={t("dashboard.title")} subtitle={t("dashboard.subtitle")} />

      <SimpleGrid cols={{ base: 1, sm: 2, lg: 4 }} spacing="md" mb="xl">
        <StatsCard
          icon={<IconFileDescription size={20} />}
          value={stats?.total_jds ?? "-"}
          label={t("dashboard.total_jds")}
          color="indigo"
        />
        <StatsCard
          icon={<IconFileText size={20} />}
          value={stats?.total_resumes ?? "-"}
          label={t("dashboard.total_resumes")}
          color="blue"
        />
        <StatsCard
          icon={<IconSearch size={20} />}
          value={stats?.total_matches ?? "-"}
          label={t("dashboard.total_matches")}
          color="grape"
        />
        <StatsCard
          icon={<IconPercentage size={20} />}
          value={stats?.match_success_rate != null ? `${(stats.match_success_rate * 100).toFixed(0)}%` : "-"}
          label={t("dashboard.hire_rate")}
          trend={stats?.match_success_rate != null && stats.match_success_rate > 0.2 ? "up" : "neutral"}
          trendValue={stats?.hired_count != null ? `${stats.hired_count} ${t("dashboard.total_jds")}` : undefined}
          color="teal"
        />
      </SimpleGrid>

      <Card withBorder shadow="sm" radius="md" padding="lg">
        <Group mb="md">
          <IconClock size={18} stroke={1.5} />
          <Text fw={700} size="md" c="gray.0">
            {t("dashboard.recent_activity")}
          </Text>
        </Group>
        {stats?.recent_activities && stats.recent_activities.length > 0 ? (
          <Timeline active={stats.recent_activities.length - 1} bulletSize={24} lineWidth={2}>
            {stats.recent_activities.map((activity, i) => (
              <Timeline.Item
                key={i}
              bullet={ACTIVITY_ICONS[activity.type] || <IconClock size={16} />}
              title={activity.description}
            >
                <Text size="sm" c="gray.5">
                  {formatTimeAgo(activity.timestamp)}
                </Text>
              </Timeline.Item>
            ))}
          </Timeline>
        ) : (
          <EmptyState title={t("dashboard.no_activity")} />
        )}
      </Card>
    </>
  );
}
