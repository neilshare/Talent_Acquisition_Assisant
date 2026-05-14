import { useState } from "react";
import { Badge, Modal, Text, Stack, Group, Paper, SimpleGrid } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { DataTable, type Column } from "../../components/shared/DataTable";
import { EmptyState } from "../../components/shared/EmptyState";
import { GradientButton } from "../../components/shared/GradientButton";
import { useQuery } from "../../hooks/useApi";
import { listJDs, getJD } from "../../api/jds";
import type { JDResponse } from "../../api/types";
import { JDCreateModal } from "./JDCreateModal";

export function JDPage() {
  const { t } = useTranslation();
  const { data: jds, loading, refresh } = useQuery(() => listJDs("open"));
  const [createOpen, setCreateOpen] = useState(false);
  const [detail, setDetail] = useState<JDResponse | null>(null);

  const openDetail = async (jd: JDResponse) => {
    try {
      const full = await getJD(jd.id);
      setDetail(full);
    } catch {
      setDetail(jd);
    }
  };

  const columns: Column<JDResponse>[] = [
    { key: "title", header: t("jd.title") },
    { key: "department", header: t("jd.department") },
    { key: "location", header: t("jd.location") },
    {
      key: "status",
      header: t("jd.status_open") || "Status",
      render: () => (
        <Badge color="cyan" variant="filled" size="md">
          {t("jd.status_open")}
        </Badge>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title={t("jd.list_title")}
        subtitle={t("jd.subtitle") || "Manage open roles and their hiring criteria."}
        actions={<GradientButton onClick={() => setCreateOpen(true)}>{t("jd.create")}</GradientButton>}
      />

      <DataTable
        columns={columns}
        data={jds || []}
        loading={loading}
        onRowClick={openDetail}
        rowKey={(r) => r.id}
        emptyState={
          <EmptyState
            title={t("jd.empty")}
            description={t("jd.empty") || "Create the first role to start matching candidates."}
            action={{ label: t("jd.create"), onClick: () => setCreateOpen(true) }}
          />
        }
      />

      <JDCreateModal
        opened={createOpen}
        onClose={() => setCreateOpen(false)}
        onSuccess={() => {
          setCreateOpen(false);
          refresh();
          notifications.show({ message: t("common.success"), color: "cyan" });
        }}
      />

      <Modal
        opened={!!detail}
        onClose={() => setDetail(null)}
        title={t("jd.detail")}
        size="lg"
      >
        {detail && (
          <Stack gap="md">
            <Paper withBorder radius="lg" p="md">
              <Group justify="space-between" align="flex-start">
                <Stack gap={4}>
                  <Text fw={800} size="xl" c="gray.0">
                    {detail.title}
                  </Text>
                  <Text c="gray.4" size="md">
                    {detail.department} · {detail.location}
                  </Text>
                </Stack>
                <Badge color="cyan" variant="filled" size="md">
                  {t("jd.status_open")}
                </Badge>
              </Group>
            </Paper>

            {detail.structured_data && (
              <Stack gap="md">
                <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
                  <Paper withBorder radius="lg" p="md">
                    <Text size="sm" c="gray.5" tt="uppercase" fw={700}>
                      {t("jd.required_skills")}
                    </Text>
                    <Group gap="xs" mt="sm">
                      {detail.structured_data.required_skills.map((s) => (
                        <Badge key={s.skill} color="red" variant="filled" size="md">
                          {s.skill}
                          {s.min_years ? ` (${s.min_years}y)` : ""}
                        </Badge>
                      ))}
                    </Group>
                  </Paper>
                  <Paper withBorder radius="lg" p="md">
                    <Text size="sm" c="gray.5" tt="uppercase" fw={700}>
                      {t("jd.preferred_skills")}
                    </Text>
                    <Group gap="xs" mt="sm">
                      {detail.structured_data.preferred_skills.map((s) => (
                        <Badge key={s.skill} color="cyan" variant="filled" size="md">
                          {s.skill}
                          {s.min_years ? ` (${s.min_years}y)` : ""}
                        </Badge>
                      ))}
                    </Group>
                  </Paper>
                </SimpleGrid>

                {detail.structured_data.min_total_years_experience != null && (
                  <Text size="md" c="gray.3">
                    {t("jd.min_experience")}: {detail.structured_data.min_total_years_experience} {t("resume.years_short")}
                  </Text>
                )}
                {detail.structured_data.education_required.length > 0 && (
                  <Text size="md" c="gray.3">
                    {t("jd.education")}: {detail.structured_data.education_required.map((e) => e.degree).join(", ")}
                  </Text>
                )}
              </Stack>
            )}
          </Stack>
        )}
      </Modal>
    </>
  );
}
