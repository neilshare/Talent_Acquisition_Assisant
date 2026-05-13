import { useState, useRef, useCallback } from "react";
import {
  Badge,
  Group,
  Modal,
  Stack,
  Text,
  Card,
  Button,
  SegmentedControl,
  Progress,
  Select,
  Textarea,
  Paper,
} from "@mantine/core";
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
import { listJDs } from "../../api/jds";
import { createCandidateOutcome } from "../../api/outcomes";
import type { CandidateOutcome, ResumeBrief, ResumeDetail } from "../../api/types";

type ResumeStatus = "candidate" | "hired" | "rejected";

const SENIORITY_COLORS: Record<string, string> = {
  junior: "gray",
  mid: "blue",
  senior: "cyan",
  lead: "orange",
  executive: "red",
};

export function ResumePage() {
  const { t } = useTranslation();
  const [currentStatus, setCurrentStatus] = useState<ResumeStatus>("candidate");
  const { data: resumes, loading, refresh } = useQuery(() => listResumes(currentStatus), [currentStatus]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState({ current: 0, total: 0 });
  const [detail, setDetail] = useState<ResumeDetail | null>(null);
  const [statusUpdating, setStatusUpdating] = useState(false);
  const { data: jds } = useQuery(() => listJDs("open"));
  const [outcomeJdId, setOutcomeJdId] = useState<string | null>(null);
  const [outcomeValue, setOutcomeValue] = useState<CandidateOutcome["outcome"]>("rejected");
  const [outcomeReason, setOutcomeReason] = useState("");
  const [outcomeSaving, setOutcomeSaving] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleBulkUpload = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const files = e.target.files;
      if (!files || files.length === 0) return;

      setUploading(true);
      setUploadProgress({ current: 0, total: files.length });

      const tasks = Array.from(files).map(async (file) => {
        try {
          await uploadResume(file);
          setUploadProgress((p) => ({ ...p, current: p.current + 1 }));
          return { ok: true };
        } catch {
          setUploadProgress((p) => ({ ...p, current: p.current + 1 }));
          return { ok: false };
        }
      });

      const results = await Promise.allSettled(tasks);
      const succeeded = results.filter((r) => r.status === "fulfilled" && r.value.ok).length;
      const failed = results.length - succeeded;

      notifications.show({
        message: t("resume.upload_result", { success: succeeded, fail: failed }),
        color: failed > 0 ? "orange" : "cyan",
      });

      setUploading(false);
      setUploadProgress({ current: 0, total: 0 });
      if (fileInputRef.current) fileInputRef.current.value = "";
      refresh();
    },
    [refresh, t]
  );

  const openDetail = async (resume: ResumeBrief) => {
    try {
      const full = await getResume(resume.id);
      setDetail(full);
    } catch {
      notifications.show({ message: t("common.error"), color: "red" });
    }
  };

  const handleStatusChange = async (newStatus: string) => {
    if (!detail) return;
    setStatusUpdating(true);
    try {
      await updateResumeStatus(detail.id, newStatus);
      notifications.show({ message: t("common.success"), color: "cyan" });
      setDetail(null);
      refresh();
    } catch {
      notifications.show({ message: t("common.error"), color: "red" });
    }
    setStatusUpdating(false);
  };

  const handleCreateOutcome = async () => {
    if (!detail || !outcomeJdId) return;
    setOutcomeSaving(true);
    try {
      await createCandidateOutcome({
        jd_id: outcomeJdId,
        resume_id: detail.id,
        outcome: outcomeValue,
        reason: outcomeReason,
      });
      notifications.show({ message: t("common.success"), color: "cyan" });
      setDetail(null);
      setOutcomeJdId(null);
      setOutcomeReason("");
      refresh();
    } catch {
      notifications.show({ message: t("common.error"), color: "red" });
    }
    setOutcomeSaving(false);
  };

  const columns: Column<ResumeBrief>[] = [
    { key: "original_filename", header: t("resume.filename") },
    { key: "most_recent_title", header: t("resume.most_recent_title") },
    {
      key: "seniority_level",
      header: t("resume.seniority"),
      render: (row) => (
        <Badge color={SENIORITY_COLORS[row.seniority_level] || "gray"} variant="filled" size="md">
          {t(`resume.level_${row.seniority_level}`) || row.seniority_level}
        </Badge>
      ),
    },
    {
      key: "total_years_experience",
      header: t("resume.total_years"),
      render: (row) => <Text size="md">{row.total_years_experience ?? "-"}</Text>,
    },
    {
      key: "skills",
      header: t("resume.skills"),
      render: (row) => (
        <Group gap={6}>
          {row.skills.slice(0, 5).map((s) => (
            <SkillBadge key={s} name={s} />
          ))}
          {row.skills.length > 5 && (
            <Badge variant="light" color="gray" size="md">
              +{row.skills.length - 5}
            </Badge>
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
        subtitle={t("resume.subtitle") || "Review resumes, update outcomes, and track status changes."}
        actions={
          <GradientButton onClick={() => fileInputRef.current?.click()} loading={uploading}>
            {uploading ? t("resume.upload_progress") : t("resume.bulk_upload")}
          </GradientButton>
        }
      />

      {uploading && (
        <Paper withBorder radius="lg" p="md" mb="md">
          <Group justify="space-between" mb={6}>
            <Text size="md" fw={700}>
              {t("resume.upload_progress")}
            </Text>
            <Text size="sm" c="gray.5">
              {uploadProgress.current}/{uploadProgress.total}
            </Text>
          </Group>
          <Progress
            value={(uploadProgress.current / uploadProgress.total) * 100}
            size="sm"
            color="cyan"
            animated
          />
        </Paper>
      )}

      <SegmentedControl
        data={statusTabs.map((tab) => tab.label)}
        value={statusTabs.find((t) => t.value === currentStatus)?.label || statusTabs[0].label}
        onChange={(label) => {
          const tab = statusTabs.find((t) => t.label === label);
          if (tab) setCurrentStatus(tab.value);
        }}
        mb="md"
        size="md"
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
            description={t("resume.empty") || "Upload your first batch of resumes to begin matching."}
            action={{ label: t("resume.bulk_upload"), onClick: () => fileInputRef.current?.click() }}
          />
        }
      />

      <Modal
        opened={!!detail}
        onClose={() => setDetail(null)}
        title={t("resume.detail")}
        size="lg"
      >
        {detail && detail.structured_data && (
          <Stack gap="md">
            <Paper withBorder radius="lg" p="md">
              <Group justify="space-between" align="flex-start">
                <Group>
                  <Text fw={800} size="md">
                    {detail.structured_data.most_recent_title}
                  </Text>
                  <Badge color={SENIORITY_COLORS[detail.structured_data.seniority_level] || "gray"} variant="filled">
                    {t(`resume.level_${detail.structured_data.seniority_level}`) || detail.structured_data.seniority_level}
                  </Badge>
                </Group>
                <StatusBadge status={detail.status} label={t(`resume.status_${detail.status}`)} />
              </Group>
            </Paper>

            <Text size="md" c="gray.4">
              {detail.structured_data.total_years_experience != null
                ? `${detail.structured_data.total_years_experience} ${t("resume.years_short")} · ${detail.structured_data.location || ""}`
                : detail.structured_data.location}
            </Text>

            <div>
              <Text size="md" fw={700} mb="xs">
                {t("resume.skills")}
              </Text>
              <Group gap="xs">
                {detail.structured_data.skills.map((s) => (
                  <SkillBadge key={s.name} name={s.name} years={s.years} />
                ))}
              </Group>
            </div>

            {detail.structured_data.work_experiences.length > 0 && (
              <div>
                <Text size="md" fw={700} mb="xs">
                  {t("resume.work_experiences")}
                </Text>
                <Stack gap="sm">
                  {detail.structured_data.work_experiences.map((exp, i) => (
                    <Card key={i} p="md" withBorder radius="lg">
                      <Text size="md" fw={600}>
                        {exp.title} @ {exp.company}
                      </Text>
                      <Text size="sm" c="gray.5">
                        {exp.start_date} — {exp.end_date}
                      </Text>
                      <Text size="sm" mt={4}>
                        {exp.description?.slice(0, 200)}
                      </Text>
                    </Card>
                  ))}
                </Stack>
              </div>
            )}

            <Card withBorder p="md" radius="lg">
              <Stack gap="xs">
                <Text size="md" fw={700}>
                  Record JD decision
                </Text>
                <Select
                  data={(jds || []).map((jd) => ({ value: jd.id, label: `${jd.title} - ${jd.department}` }))}
                  value={outcomeJdId}
                  onChange={setOutcomeJdId}
                  placeholder="Select JD"
                  searchable
                  size="md"
                />
                <Select
                  data={[
                    { value: "hired", label: "HIRED" },
                    { value: "rejected", label: "REJECTED" },
                    { value: "shortlisted", label: "SHORTLISTED" },
                    { value: "interviewed", label: "INTERVIEWED" },
                    { value: "withdrawn", label: "WITHDRAWN" },
                  ]}
                  value={outcomeValue}
                  onChange={(value) => setOutcomeValue((value || "rejected") as CandidateOutcome["outcome"])}
                  size="md"
                />
                <Textarea
                  value={outcomeReason}
                  onChange={(event) => setOutcomeReason(event.currentTarget.value)}
                  placeholder="Decision reason"
                  autosize
                  minRows={2}
                  size="md"
                />
                <Button onClick={handleCreateOutcome} loading={outcomeSaving} disabled={!outcomeJdId} color="cyan">
                  Save JD decision
                </Button>
              </Stack>
            </Card>

            <Group wrap="wrap">
              {detail.status !== "hired" && (
                <Button color="cyan" onClick={() => handleStatusChange("hired")} loading={statusUpdating}>
                  {t("resume.mark_hired")}
                </Button>
              )}
              {detail.status !== "rejected" && (
                <Button color="red" variant="filled" onClick={() => handleStatusChange("rejected")} loading={statusUpdating}>
                  {t("resume.mark_rejected")}
                </Button>
              )}
              {detail.status !== "candidate" && (
                <Button color="gray" variant="light" onClick={() => handleStatusChange("candidate")} loading={statusUpdating}>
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
