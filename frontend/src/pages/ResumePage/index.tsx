import { useState, useRef, useCallback } from "react";
import { Badge, Group, Modal, Stack, Text, Card, Button, SegmentedControl, Progress } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { DataTable, type Column } from "../../components/shared/DataTable";
import { EmptyState } from "../../components/shared/EmptyState";
import { SkillBadge } from "../../components/shared/SkillBadge";
import { StatusBadge } from "../../components/shared/StatusBadge";
import { GradientButton } from "../../components/shared/GradientButton";
import { useQuery } from "../../hooks/useApi";
import { listResumes, getResume, uploadResume, updateResumeStatus } from "../../api/resumes";
import type { ResumeBrief, ResumeDetail } from "../../api/types";

type ResumeStatus = "candidate" | "hired" | "rejected";

const SENIORITY_COLORS: Record<string, string> = {
  junior: "gray", mid: "blue", senior: "cyan", lead: "orange", executive: "red",
};

export function ResumePage() {
  const { t } = useTranslation();
  const [currentStatus, setCurrentStatus] = useState<ResumeStatus>("candidate");
  const { data: resumes, loading, refresh } = useQuery(
    () => listResumes(currentStatus),
    [currentStatus]
  );
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState({ current: 0, total: 0 });
  const [detail, setDetail] = useState<ResumeDetail | null>(null);
  const [statusUpdating, setStatusUpdating] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // ── 批量上传 ──
  const handleBulkUpload = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    setUploading(true);
    setUploadProgress({ current: 0, total: files.length });

    const tasks = Array.from(files).map(async (file, i) => {
      try {
        await uploadResume(file);
        setUploadProgress((p) => ({ ...p, current: p.current + 1 }));
        return { ok: true };
      } catch {
        setUploadProgress((p) => ({ ...p, current: p.current + 1 }));
        return { ok: false, name: file.name };
      }
    });

    const results = await Promise.allSettled(tasks);
    const succeeded = results.filter((r) => r.status === "fulfilled" && r.value.ok).length;
    const failed = results.length - succeeded;

    notifications.show({
      message: t("resume.upload_result", { success: succeeded, fail: failed }),
      color: failed > 0 ? "orange" : "green",
    });

    setUploading(false);
    setUploadProgress({ current: 0, total: 0 });
    if (fileInputRef.current) fileInputRef.current.value = "";
    refresh();
  }, [refresh, t]);

  // ── 查看详情 ──
  const openDetail = async (resume: ResumeBrief) => {
    try {
      const full = await getResume(resume.id);
      setDetail(full);
    } catch {
      notifications.show({ message: t("common.error"), color: "red" });
    }
  };

  // ── 状态变更 ──
  const handleStatusChange = async (newStatus: string) => {
    if (!detail) return;
    setStatusUpdating(true);
    try {
      await updateResumeStatus(detail.id, newStatus);
      notifications.show({ message: t("common.success"), color: "green" });
      setDetail(null);
      refresh();
    } catch {
      notifications.show({ message: t("common.error"), color: "red" });
    }
    setStatusUpdating(false);
  };

  // ── 表格列 ──
  const columns: Column<ResumeBrief>[] = [
    { key: "original_filename", header: t("resume.filename") },
    { key: "most_recent_title", header: t("resume.most_recent_title") },
    {
      key: "seniority_level",
      header: t("resume.seniority"),
      render: (row) => (
        <Badge color={SENIORITY_COLORS[row.seniority_level] || "gray"} variant="light" size="sm">
          {t(`resume.level_${row.seniority_level}`) || row.seniority_level}
        </Badge>
      ),
    },
    {
      key: "total_years_experience",
      header: t("resume.total_years"),
      render: (row) => <Text size="sm">{row.total_years_experience ?? "-"}</Text>,
    },
    {
      key: "skills",
      header: t("resume.skills"),
      render: (row) => (
        <Group gap={4}>
          {row.skills.slice(0, 5).map((s) => <SkillBadge key={s} name={s} />)}
          {row.skills.length > 5 && (
            <Badge variant="light" color="gray" size="sm">+{row.skills.length - 5}</Badge>
          )}
        </Group>
      ),
    },
    {
      key: "status",
      header: t("resume.status_label"),
      render: (row) => <StatusBadge status={row.status} label={t(`resume.status_${row.status}`)} />,
    },
  ];

  const statusTabs = [
    { value: "candidate" as ResumeStatus, label: t("resume.tab_pending") },
    { value: "hired" as ResumeStatus, label: t("resume.tab_positive") },
    { value: "rejected" as ResumeStatus, label: t("resume.tab_negative") },
  ];

  return (
    <>
      <input
        type="file"
        ref={fileInputRef}
        style={{ display: "none" }}
        accept=".pdf,.docx,.txt"
        multiple
        onChange={handleBulkUpload}
      />

      <PageHeader
        title={t("resume.list_title")}
        actions={
          <GradientButton onClick={() => fileInputRef.current?.click()} loading={uploading}>
            {uploading ? t("resume.upload_progress") : t("resume.bulk_upload")}
          </GradientButton>
        }
      />

      {uploading && (
        <Card withBorder mb="md" padding="sm">
          <Group justify="space-between" mb={4}>
            <Text size="sm" fw={500}>
              {t("resume.upload_progress")}
            </Text>
            <Text size="xs" c="dimmed">
              {uploadProgress.current}/{uploadProgress.total}
            </Text>
          </Group>
          <Progress
            value={(uploadProgress.current / uploadProgress.total) * 100}
            size="sm"
            color="indigo"
            animated
          />
        </Card>
      )}

      <SegmentedControl
        data={statusTabs.map((tab) => tab.label)}
        value={statusTabs.find((t) => t.value === currentStatus)?.label || statusTabs[0].label}
        onChange={(label) => {
          const tab = statusTabs.find((t) => t.label === label);
          if (tab) setCurrentStatus(tab.value);
        }}
        mb="md"
      />

      <DataTable
        columns={columns}
        data={resumes || []}
        loading={loading}
        onRowClick={openDetail}
        rowKey={(r) => r.id}
        emptyState={
          <EmptyState
            title={t("resume.empty")}
            action={{ label: t("resume.bulk_upload"), onClick: () => fileInputRef.current?.click() }}
          />
        }
      />

      {/* ── 详情弹窗 ── */}
      <Modal
        opened={!!detail}
        onClose={() => setDetail(null)}
        title={t("resume.detail")}
        size="lg"
      >
        {detail && detail.structured_data && (
          <Stack gap="md">
            <Group justify="space-between">
              <Group>
                <Text fw={600}>{detail.structured_data.most_recent_title}</Text>
                <Badge
                  color={SENIORITY_COLORS[detail.structured_data.seniority_level] || "gray"}
                  variant="light"
                >
                  {t(`resume.level_${detail.structured_data.seniority_level}`) || detail.structured_data.seniority_level}
                </Badge>
              </Group>
              <StatusBadge status={detail.status} label={t(`resume.status_${detail.status}`)} />
            </Group>

            <Text size="sm" c="dimmed">
              {detail.structured_data.total_years_experience != null
                ? `${detail.structured_data.total_years_experience} ${t("resume.years_short")} · ${detail.structured_data.location || ""}`
                : detail.structured_data.location}
            </Text>

            <div>
              <Text size="sm" fw={600} mb="xs">{t("resume.skills")}</Text>
              <Group gap="xs">
                {detail.structured_data.skills.map((s) => (
                  <SkillBadge key={s.name} name={s.name} years={s.years} />
                ))}
              </Group>
            </div>

            {detail.structured_data.work_experiences.length > 0 && (
              <div>
                <Text size="sm" fw={600} mb="xs">{t("resume.work_experiences")}</Text>
                <Stack gap="sm">
                  {detail.structured_data.work_experiences.map((exp, i) => (
                    <Card key={i} padding="sm" withBorder>
                      <Text size="sm" fw={500}>{exp.title} @ {exp.company}</Text>
                      <Text size="xs" c="dimmed">{exp.start_date} — {exp.end_date}</Text>
                      <Text size="xs" mt={4}>{exp.description?.slice(0, 200)}</Text>
                    </Card>
                  ))}
                </Stack>
              </div>
            )}

            <Group>
              {detail.status !== "hired" && (
                <Button
                  color="blue"
                  onClick={() => handleStatusChange("hired")}
                  loading={statusUpdating}
                >
                  {t("resume.mark_hired")}
                </Button>
              )}
              {detail.status !== "rejected" && (
                <Button
                  color="red"
                  variant="light"
                  onClick={() => handleStatusChange("rejected")}
                  loading={statusUpdating}
                >
                  {t("resume.mark_rejected")}
                </Button>
              )}
              {detail.status !== "candidate" && (
                <Button
                  color="gray"
                  variant="subtle"
                  onClick={() => handleStatusChange("candidate")}
                  loading={statusUpdating}
                >
                  {t("resume.mark_candidate")}
                </Button>
              )}
            </Group>
          </Stack>
        )}
      </Modal>
    </>
  );
}
