import { useState } from "react";
import { Badge, Modal, Text, Stack, Group, Paper, SimpleGrid, TextInput, Textarea, Button, NumberInput } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { DataTable, type Column } from "../../components/shared/DataTable";
import { EmptyState } from "../../components/shared/EmptyState";
import { GradientButton } from "../../components/shared/GradientButton";
import { useQuery, useMutation } from "../../hooks/useApi";
import { listJDs, getJD, updateJD, deleteJD, getJDVacancySummary } from "../../api/jds";
import type { JDResponse, JDVacancySummary } from "../../api/types";
import { JDCreateModal } from "./JDCreateModal";

export function JDPage() {
  const { t } = useTranslation();
  const { data: jds, loading, refresh } = useQuery(() => listJDs("open"));
  const [createOpen, setCreateOpen] = useState(false);
  const [detail, setDetail] = useState<JDResponse | null>(null);
  const [editing, setEditing] = useState(false);
  const [editTitle, setEditTitle] = useState("");
  const [editDepartment, setEditDepartment] = useState("");
  const [editLocation, setEditLocation] = useState("");
  const [editVacancyCount, setEditVacancyCount] = useState<number | "">("");
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [vacancySummary, setVacancySummary] = useState<JDVacancySummary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [editRawText, setEditRawText] = useState("");
  const { execute: executeUpdate, loading: updating } = useMutation(updateJD);

  const [allJds, setAllJds] = useState<JDResponse[] | null>(null);
  const [allJdsLoading, setAllJdsLoading] = useState(false);
  const [listDetail, setListDetail] = useState<JDResponse | null>(null);
  const [listDetailLoading, setListDetailLoading] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [deleting, setDeleting] = useState(false);

  const openVacancySummary = async () => {
    setSummaryLoading(true);
    try {
      const summary = await getJDVacancySummary();
      setVacancySummary(summary);
      setSummaryOpen(true);
    } catch {
      notifications.show({ message: t("common.error"), color: "red" });
    } finally {
      setSummaryLoading(false);
    }
  };

  const loadAllJDs = async () => {
    setAllJdsLoading(true);
    try {
      const jds = await listJDs();
      setAllJds(jds);
    } catch {
      notifications.show({ message: t("common.error"), color: "red" });
    } finally {
      setAllJdsLoading(false);
    }
  };

  const openListDetail = async (jd: JDResponse) => {
    setListDetailLoading(true);
    try {
      const full = await getJD(jd.id);
      setListDetail(full);
    } catch {
      setListDetail(jd);
    } finally {
      setListDetailLoading(false);
    }
  };

  const openDetail = async (jd: JDResponse) => {
    try {
      const full = await getJD(jd.id);
      setDetail(full);
    } catch {
      setDetail(jd);
    }
  };

  const handleBulkDelete = async () => {
    if (selectedIds.size === 0) return;
    setDeleting(true);
    const ids = Array.from(selectedIds);
    let failed = 0;
    for (const id of ids) {
      try {
        await deleteJD(id);
      } catch {
        failed++;
      }
    }
    setDeleting(false);
    setSelectedIds(new Set());
    notifications.show({
      message: t("resume.upload_result", { success: ids.length - failed, fail: failed }),
      color: failed > 0 ? "orange" : "cyan",
    });
    refresh();
    if (detail && ids.includes(detail.id)) setDetail(null);
  };

  const handleSingleDelete = async () => {
    if (!detail) return;
    setDeleting(true);
    try {
      await deleteJD(detail.id);
      notifications.show({ message: t("common.success"), color: "cyan" });
      setDetail(null);
      refresh();
    } catch {
      notifications.show({ message: t("common.error"), color: "red" });
    }
    setDeleting(false);
  };

  const startEditing = () => {
    if (!detail) return;
    setEditTitle(detail.title);
    setEditDepartment(detail.department);
    setEditLocation(detail.location);
    setEditVacancyCount(detail.vacancy_count ?? "");
    setEditRawText(detail.raw_text);
    setEditing(true);
  };

  const handleCancelEdit = () => {
    setEditing(false);
  };

  const handleSaveEdit = async () => {
    if (!detail) return;
    try {
      const updated = await executeUpdate(detail.id, {
        title: editTitle,
        department: editDepartment,
        location: editLocation,
        vacancy_count: editVacancyCount === "" ? null : editVacancyCount,
        raw_text: editRawText,
      });
      setDetail(updated);
      setEditing(false);
      refresh();
      notifications.show({ message: t("common.success"), color: "cyan" });
    } catch {
      // error handled by hook
    }
  };

  const columns: Column<JDResponse>[] = [
    { key: "title", header: t("jd.title") },
    { key: "department", header: t("jd.department") },
    { key: "location", header: t("jd.location") },
    {
      key: "vacancy_count",
      header: t("jd.vacancy_count"),
      render: (row) => (
        <Text size="md">
          {row.vacancy_count == null ? t("jd.vacancy_count_placeholder") : row.vacancy_count}
        </Text>
      ),
    },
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
        subtitle={t("jd.subtitle")}
        actions={
          <Group gap="sm">
            {selectedIds.size > 0 && (
              <Button color="red" onClick={handleBulkDelete} loading={deleting} size="sm">
                {t("jd.delete_selected")} ({selectedIds.size})
              </Button>
            )}
            <Button variant="outline" color="cyan" onClick={openVacancySummary} loading={summaryLoading}>
              {t("jd.query_vacancies")}
            </Button>
            <Button variant="outline" color="cyan" onClick={loadAllJDs} loading={allJdsLoading}>
              {t("jd.list_all")}
            </Button>
            <GradientButton onClick={() => setCreateOpen(true)}>{t("jd.create")}</GradientButton>
          </Group>
        }
      />

      <DataTable
        columns={columns}
        data={jds || []}
        loading={loading}
        onRowClick={openDetail}
        rowKey={(r) => r.id}
        selectable
        selectedIds={selectedIds}
        onSelectionChange={setSelectedIds}
        getRowId={(r) => r.id}
        emptyState={
          <EmptyState
            title={t("jd.empty")}
            description={t("jd.empty") || "Create the first role to start matching candidates."}
            action={{ label: t("jd.create"), onClick: () => setCreateOpen(true) }}
          />
        }
      />

      {allJds !== null && (
        <Stack gap="md" mt="md">
          <Group justify="space-between">
            <Text fw={700} size="lg">{t("jd.list_all_title")}</Text>
            <Button variant="subtle" color="gray" size="sm" onClick={() => setAllJds(null)}>
              {t("common.close")}
            </Button>
          </Group>
          {allJds.length === 0 ? (
            <Text c="dimmed">{t("jd.no_jds_found")}</Text>
          ) : (
            allJds.map((jd) => (
              <Paper
                key={jd.id}
                withBorder
                radius="lg"
                p="md"
                style={{ cursor: "pointer" }}
                onClick={() => openListDetail(jd)}
              >
                <Group justify="space-between" align="flex-start">
                  <Stack gap={4}>
                    <Text fw={700} size="md">{jd.title}</Text>
                    <Text c="dimmed" size="sm">
                      {jd.department} · {jd.location}
                    </Text>
                    <Text c="dimmed" size="sm">
                      {t("jd.vacancy_count")}:{" "}
                      {jd.vacancy_count == null ? t("jd.vacancy_count_placeholder") : jd.vacancy_count}
                    </Text>
                  </Stack>
                  <Badge color={jd.status === "open" ? "cyan" : "gray"} variant="filled" size="md">
                    {jd.status === "open" ? t("jd.status_open") : t("jd.status_closed")}
                  </Badge>
                </Group>
              </Paper>
            ))
          )}
        </Stack>
      )}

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
        opened={summaryOpen}
        onClose={() => setSummaryOpen(false)}
        title={t("jd.vacancy_summary")}
        size="md"
      >
        {vacancySummary && (
          <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
            <Paper withBorder radius="lg" p="md">
              <Text size="sm" c="dimmed" fw={700}>{t("jd.open_jds")}</Text>
              <Text size="xl" fw={800}>{vacancySummary.open_jds}</Text>
            </Paper>
            <Paper withBorder radius="lg" p="md">
              <Text size="sm" c="dimmed" fw={700}>{t("jd.total_vacancies")}</Text>
              <Text size="xl" fw={800}>{vacancySummary.total_vacancies}</Text>
            </Paper>
            <Paper withBorder radius="lg" p="md">
              <Text size="sm" c="dimmed" fw={700}>{t("jd.jds_with_vacancy_count")}</Text>
              <Text size="xl" fw={800}>{vacancySummary.jds_with_vacancy_count}</Text>
            </Paper>
            <Paper withBorder radius="lg" p="md">
              <Text size="sm" c="dimmed" fw={700}>{t("jd.jds_without_vacancy_count")}</Text>
              <Text size="xl" fw={800}>{vacancySummary.jds_without_vacancy_count}</Text>
            </Paper>
          </SimpleGrid>
        )}
      </Modal>

      <Modal
        opened={!!detail}
        onClose={() => {
          setDetail(null);
          setEditing(false);
        }}
        title={editing ? t("jd.edit_title") : t("jd.detail")}
        size="lg"
      >
        {detail && !editing && (
          <Stack gap="md">
            <Paper withBorder radius="lg" p="md">
              <Group justify="space-between" align="flex-start">
                <Stack gap={4}>
                  <Text fw={800} size="xl">
                    {detail.title}
                  </Text>
                  <Text c="dimmed" size="md">
                    {detail.department} · {detail.location}
                  </Text>
                  <Text c="dimmed" size="sm">
                    {t("jd.vacancy_count")}: {" "}
                    {detail.vacancy_count == null ? t("jd.vacancy_count_placeholder") : detail.vacancy_count}
                  </Text>
                </Stack>
                <Group>
                  <Button variant="outline" color="cyan" size="sm" onClick={startEditing}>
                    {t("jd.edit")}
                  </Button>
                  <Badge color="cyan" variant="filled" size="md">
                    {t("jd.status_open")}
                  </Badge>
                </Group>
              </Group>
            </Paper>

            {detail.structured_data && (
              <Stack gap="md">
                <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
                  <Paper withBorder radius="lg" p="md">
                    <Text size="sm" c="dimmed" tt="uppercase" fw={700}>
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
                    <Text size="sm" c="dimmed" tt="uppercase" fw={700}>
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
                  <Text size="md" c="dimmed">
                    {t("jd.min_experience")}: {detail.structured_data.min_total_years_experience} {t("resume.years_short")}
                  </Text>
                )}
                {detail.structured_data.education_required.length > 0 && (
                  <Text size="md" c="dimmed">
                    {t("jd.education")}: {detail.structured_data.education_required.map((e) => e.degree).join(", ")}
                  </Text>
                )}
              </Stack>
            )}
            <Button color="red" variant="subtle" onClick={handleSingleDelete} loading={deleting}>
              {t("jd.delete")}
            </Button>
          </Stack>
        )}

        {detail && editing && (
          <Stack gap="md">
            <TextInput
              label={t("jd.title")}
              value={editTitle}
              onChange={(e) => setEditTitle(e.target.value)}
              required
            />
            <TextInput
              label={t("jd.department")}
              value={editDepartment}
              onChange={(e) => setEditDepartment(e.target.value)}
            />
            <TextInput
              label={t("jd.location")}
              value={editLocation}
              onChange={(e) => setEditLocation(e.target.value)}
            />
            <NumberInput
              label={t("jd.vacancy_count")}
              placeholder={t("jd.vacancy_count_placeholder")}
              value={editVacancyCount}
              onChange={(value) => setEditVacancyCount(typeof value === "number" ? value : "")}
              min={0}
              allowDecimal={false}
            />
            <Textarea
              label={t("jd.raw_text")}
              value={editRawText}
              onChange={(e) => setEditRawText(e.target.value)}
              minRows={8}
              autosize
              required
            />
            <Group>
              <GradientButton onClick={handleSaveEdit} loading={updating} disabled={!editTitle || !editRawText}>
                {t("common.save")}
              </GradientButton>
              <Button variant="subtle" color="gray" onClick={handleCancelEdit}>
                {t("common.cancel")}
              </Button>
            </Group>
          </Stack>
        )}
      </Modal>

      <Modal
        opened={!!listDetail}
        onClose={() => setListDetail(null)}
        title={listDetail?.title || t("jd.detail")}
        size="lg"
      >
        {listDetailLoading ? (
          <Text c="dimmed">{t("common.loading")}</Text>
        ) : listDetail ? (
          <Stack gap="md">
            <TextInput
              label={t("jd.title")}
              value={listDetail.title}
              disabled
              readOnly
            />
            <TextInput
              label={t("jd.department")}
              value={listDetail.department}
              disabled
              readOnly
            />
            <TextInput
              label={t("jd.location")}
              value={listDetail.location}
              disabled
              readOnly
            />
            <NumberInput
              label={t("jd.vacancy_count")}
              placeholder={t("jd.vacancy_count_placeholder")}
              value={listDetail.vacancy_count ?? ""}
              disabled
              readOnly
              min={0}
              allowDecimal={false}
            />
            <Group>
              <Text size="sm" fw={500}>{t("resume.status_label")}:</Text>
              <Badge color={listDetail.status === "open" ? "cyan" : "gray"} variant="filled" size="md">
                {listDetail.status === "open" ? t("jd.status_open") : t("jd.status_closed")}
              </Badge>
            </Group>
            <Textarea
              label={t("jd.raw_text")}
              value={listDetail.raw_text}
              disabled
              readOnly
              minRows={8}
              autosize
            />
          </Stack>
        ) : null}
      </Modal>
    </>
  );
}
