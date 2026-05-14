import { useState } from "react";
import { Badge, Modal, Text, Stack, Group, Paper, SimpleGrid, TextInput, Textarea, Button } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { DataTable, type Column } from "../../components/shared/DataTable";
import { EmptyState } from "../../components/shared/EmptyState";
import { GradientButton } from "../../components/shared/GradientButton";
import { useQuery, useMutation } from "../../hooks/useApi";
import { listJDs, getJD, updateJD } from "../../api/jds";
import type { JDResponse } from "../../api/types";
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
  const [editRawText, setEditRawText] = useState("");
  const { execute: executeUpdate, loading: updating } = useMutation(updateJD);

  const openDetail = async (jd: JDResponse) => {
    try {
      const full = await getJD(jd.id);
      setDetail(full);
    } catch {
      setDetail(jd);
    }
  };

  const startEditing = () => {
    if (!detail) return;
    setEditTitle(detail.title);
    setEditDepartment(detail.department);
    setEditLocation(detail.location);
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
                  <Text fw={800} size="xl" c="gray.0">
                    {detail.title}
                  </Text>
                  <Text c="gray.4" size="md">
                    {detail.department} · {detail.location}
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
    </>
  );
}
