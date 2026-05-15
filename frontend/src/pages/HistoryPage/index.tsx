import { Tabs, Text, Badge, Paper } from "@mantine/core";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { DataTable, type Column } from "../../components/shared/DataTable";
import { EmptyState } from "../../components/shared/EmptyState";
import { useQuery } from "../../hooks/useApi";
import { listHistoricalHires } from "../../api/historical";
import { listMatchHistory } from "../../api/matches";
import type { HistoricalHire, MatchResponse } from "../../api/types";

export function HistoryPage() {
  const { t } = useTranslation();

  return (
    <>
      <PageHeader title={t("history.title")} subtitle={t("history.subtitle")} />

      <Tabs defaultValue="matches">
        <Tabs.List mb="md">
          <Tabs.Tab value="matches">{t("history.match_tab")}</Tabs.Tab>
          <Tabs.Tab value="hires">{t("history.hire_tab")}</Tabs.Tab>
        </Tabs.List>

        <Tabs.Panel value="matches">
          <MatchHistoryTab />
        </Tabs.Panel>

        <Tabs.Panel value="hires">
          <HireHistoryTab />
        </Tabs.Panel>
      </Tabs>
    </>
  );
}

function MatchHistoryTab() {
  const { t } = useTranslation();
  const { data: matches, loading } = useQuery(() => listMatchHistory());

  const columns: Column<MatchResponse>[] = [
    { key: "jd_title", header: t("history.jd_name") },
    {
      key: "created_at",
      header: t("history.match_time"),
      render: (row) => <Text size="md">{new Date(row.created_at).toLocaleDateString()}</Text>,
    },
    {
      key: "ranked_candidates",
      header: t("history.candidate_rank"),
      render: (row) => (
        <Text size="md">
          {row.ranked_candidates.length > 0
            ? `Top: ${row.ranked_candidates[0]?.resume_id?.slice(0, 8)}...`
            : "-"}
        </Text>
      ),
    },
  ];

  return (
    <Paper withBorder radius="lg" p="lg">
      <DataTable
        columns={columns}
        data={matches || []}
        loading={loading}
        rowKey={(r) => r.match_id}
        emptyState={<EmptyState title={t("history.no_matches")} />}
      />
    </Paper>
  );
}

function HireHistoryTab() {
  const { t } = useTranslation();
  const { data: hires, loading } = useQuery(() => listHistoricalHires());

  const columns: Column<HistoricalHire>[] = [
    { key: "jd_title", header: t("history.jd_name") },
    {
      key: "hire_date",
      header: t("history.hire_date"),
      render: (row) => (
        <Text size="md">{row.hire_date ? new Date(row.hire_date).toLocaleDateString() : "-"}</Text>
      ),
    },
    {
      key: "performance_rating",
      header: t("history.performance"),
      render: (row) =>
        row.performance_rating ? (
          <Badge
            color={row.performance_rating === "A" ? "cyan" : row.performance_rating === "B" ? "blue" : "gray"}
            variant="filled"
            size="md"
          >
            {row.performance_rating}
          </Badge>
        ) : (
          <Text size="md" c="dimmed">
            -
          </Text>
        ),
    },
  ];

  return (
    <Paper withBorder radius="lg" p="lg">
      <DataTable
        columns={columns}
        data={hires || []}
        loading={loading}
        rowKey={(r) => r.id}
        emptyState={<EmptyState title={t("history.no_hires")} />}
      />
    </Paper>
  );
}
