import { useState } from "react";
import { Badge, Modal, Text, Stack, Group } from "@mantine/core";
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
  const [detailLoading, setDetailLoading] = useState(false);

  const openDetail = async (jd: JDResponse) => {
    setDetailLoading(true);
    try {
      const full = await getJD(jd.id);
      setDetail(full);
    } catch {
      setDetail(jd);
    }
    setDetailLoading(false);
  };

  const columns: Column<JDResponse>[] = [
    { key: "title", header: t("jd.title") },
    { key: "department", header: t("jd.department") },
    { key: "location", header: t("jd.location") },
    {
      key: "status",
      header: t("jd.status_open"),
      render: () => <Badge color="green" variant="light" size="sm">{t("jd.status_open")}</Badge>,
    },
  ];

  return (
    <>
      <PageHeader
        title={t("jd.list_title")}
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
          notifications.show({ message: t("common.success"), color: "green" });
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
            <Group>
              <Text fw={600}>{detail.title}</Text>
              <Text c="dimmed">{detail.department} · {detail.location}</Text>
            </Group>
            {detail.structured_data && (
              <>
                <div>
                  <Text size="sm" fw={600} mb="xs">{t("jd.required_skills")}</Text>
                  <Group gap="xs">
                    {detail.structured_data.required_skills.map((s) => (
                      <Badge key={s.skill} color="red" variant="light" size="sm">
                        {s.skill}{s.min_years ? ` (${s.min_years}y)` : ""}
                      </Badge>
                    ))}
                  </Group>
                </div>
                <div>
                  <Text size="sm" fw={600} mb="xs">{t("jd.preferred_skills")}</Text>
                  <Group gap="xs">
                    {detail.structured_data.preferred_skills.map((s) => (
                      <Badge key={s.skill} color="blue" variant="light" size="sm">
                        {s.skill}{s.min_years ? ` (${s.min_years}y)` : ""}
                      </Badge>
                    ))}
                  </Group>
                </div>
                {detail.structured_data.min_total_years_experience != null && (
                  <Text size="sm">{t("jd.min_experience")}: {detail.structured_data.min_total_years_experience} {t("resume.years_short")}</Text>
                )}
                {detail.structured_data.education_required.length > 0 && (
                  <Text size="sm">{t("jd.education")}: {detail.structured_data.education_required.map((e) => e.degree).join(", ")}</Text>
                )}
              </>
            )}
          </Stack>
        )}
      </Modal>
    </>
  );
}
