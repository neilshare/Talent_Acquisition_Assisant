import { useState } from "react";
import { Alert, Select, SimpleGrid, Table, Text, Group, Card, Paper } from "@mantine/core";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { EmptyState } from "../../components/shared/EmptyState";
import { SkillBadge } from "../../components/shared/SkillBadge";
import { useQuery } from "../../hooks/useApi";
import { listResumes, getResume } from "../../api/resumes";
import type { ResumeDetail, Skill } from "../../api/types";

function diffColor(aVal: string | number | null | undefined, bVal: string | number | null | undefined, higherIsBetter = true): string | undefined {
  if (aVal == null || bVal == null) return undefined;
  if (higherIsBetter) {
    return aVal > bVal ? "cyan" : aVal < bVal ? "red" : undefined;
  }
  return aVal < bVal ? "cyan" : aVal > bVal ? "red" : undefined;
}

export function ComparisonPage() {
  const { t } = useTranslation();
  const { data: resumes } = useQuery(() => listResumes("candidate"));
  const [candidateA, setCandidateA] = useState<string | null>(null);
  const [candidateB, setCandidateB] = useState<string | null>(null);
  const [detailA, setDetailA] = useState<ResumeDetail | null>(null);
  const [detailB, setDetailB] = useState<ResumeDetail | null>(null);

  const handleSelectA = async (id: string | null) => {
    setCandidateA(id);
    if (id) {
      const res = await getResume(id, true);
      setDetailA(res);
    } else {
      setDetailA(null);
    }
  };

  const handleSelectB = async (id: string | null) => {
    setCandidateB(id);
    if (id) {
      const res = await getResume(id, true);
      setDetailB(res);
    } else {
      setDetailB(null);
    }
  };

  const inferYears = (rawText: string): number | null => {
    const match = rawText.match(/(\d+(?:\.\d+)?)\s*年/);
    return match ? Number(match[1]) : null;
  };

  const inferTitle = (rawText: string): string => {
    const line = rawText
      .split("\n")
      .map((item) => item.trim())
      .find((item) => item && item !== "个人概述");
    if (!line) return "";
    return line.split(/[，。；,(（]/)[0].trim();
  };

  const inferEducation = (rawText: string): string => {
    const match = rawText.match(/(博士|硕士|本科|学士|大专)/);
    return match ? match[1] : "";
  };

  const inferLanguages = (rawText: string): string[] => {
    const matched = rawText.match(/(英语|英文|日语|德语|法语|韩语|CET-4|CET-6|雅思|托福)/g);
    return matched ? Array.from(new Set(matched)) : [];
  };

  const inferSkills = (rawText: string): Skill[] => {
    const cueMatch = rawText.match(/(?:熟悉|精通|擅长|掌握|具备)([^。；\n]+)/);
    if (!cueMatch) return [];
    return cueMatch[1]
      .split(/[、，,\/]/)
      .map((item) => item.trim())
      .filter((item) => item.length >= 2)
      .slice(0, 8)
      .map((name) => ({ name, years: null, level: null }));
  };

  const getComparable = (detail: ResumeDetail | null) => {
    const structured = detail?.structured_data;
    const rawText = detail?.raw_text || "";
    return {
      title: structured?.most_recent_title || inferTitle(rawText) || detail?.original_filename || "-",
      years: structured?.total_years_experience ?? inferYears(rawText),
      seniority: structured?.seniority_level || "-",
      education: structured?.education?.[0]
        ? `${structured.education[0].degree} - ${structured.education[0].school}`
        : inferEducation(rawText) || "-",
      skills: structured?.skills?.length ? structured.skills : inferSkills(rawText),
      languages: structured?.languages?.length ? structured.languages : inferLanguages(rawText),
      rawPreview: rawText.slice(0, 220),
      parseMissing: !structured || detail?.parse_confidence === 0 || !structured.most_recent_title,
    };
  };

  const resumeOptions = (resumes || []).map((r) => ({
    value: r.id,
    label:
      r.total_years_experience != null
        ? `${r.most_recent_title || r.original_filename} (${r.total_years_experience}y)`
        : `${r.most_recent_title || r.original_filename}`,
  }));

  const comparableA = getComparable(detailA);
  const comparableB = getComparable(detailB);

  return (
    <>
      <PageHeader title={t("comparison.title")} subtitle={t("comparison.subtitle")} />

      <Paper withBorder radius="lg" p="lg" mb="lg">
        <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
          <Select
            data={resumeOptions}
            value={candidateA}
            onChange={handleSelectA}
            placeholder={t("comparison.select_a")}
            searchable
            clearable
            size="md"
          />
          <Select
            data={resumeOptions}
            value={candidateB}
            onChange={handleSelectB}
            placeholder={t("comparison.select_b")}
            searchable
            clearable
            size="md"
          />
        </SimpleGrid>
      </Paper>

      {detailA && detailB ? (
        <Card withBorder padding="lg" radius="lg">
          {(comparableA.parseMissing || comparableB.parseMissing) && (
            <Alert color="orange" variant="light" mb="md" title={t("comparison.parse_warning_title")}>
              {t("comparison.parse_warning_body")}
            </Alert>
          )}
          <Table striped highlightOnHover>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>{t("comparison.attribute")}</Table.Th>
                <Table.Th>{t("comparison.candidate_a")}</Table.Th>
                <Table.Th>{t("comparison.candidate_b")}</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              <Table.Tr>
                <Table.Td fw={700}>{t("comparison.current_position")}</Table.Td>
                <Table.Td>
                  {comparableA.title}
                </Table.Td>
                <Table.Td>
                  {comparableB.title}
                </Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("comparison.experience_years")}</Table.Td>
                <Table.Td c={diffColor(comparableA.years, comparableB.years)}>
                  {comparableA.years ?? "-"} {comparableA.years != null ? t("resume.years_short") : ""}
                </Table.Td>
                <Table.Td c={diffColor(comparableB.years, comparableA.years)}>
                  {comparableB.years ?? "-"} {comparableB.years != null ? t("resume.years_short") : ""}
                </Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("resume.seniority")}</Table.Td>
                <Table.Td>{comparableA.seniority}</Table.Td>
                <Table.Td>{comparableB.seniority}</Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("comparison.education_level")}</Table.Td>
                <Table.Td>{comparableA.education}</Table.Td>
                <Table.Td>{comparableB.education}</Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("comparison.skill_match")}</Table.Td>
                <Table.Td>
                  <Group gap={6}>
                    {comparableA.skills.map((s) => (
                      <SkillBadge key={s.name} name={s.name} years={s.years} />
                    ))}
                    {comparableA.skills.length === 0 && <Text size="md" c="dimmed">-</Text>}
                  </Group>
                </Table.Td>
                <Table.Td>
                  <Group gap={6}>
                    {comparableB.skills.map((s) => (
                      <SkillBadge key={s.name} name={s.name} years={s.years} />
                    ))}
                    {comparableB.skills.length === 0 && <Text size="md" c="dimmed">-</Text>}
                  </Group>
                </Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("resume.languages")}</Table.Td>
                <Table.Td>{comparableA.languages.join(", ") || "-"}</Table.Td>
                <Table.Td>{comparableB.languages.join(", ") || "-"}</Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("comparison.raw_preview")}</Table.Td>
                <Table.Td>{comparableA.rawPreview || "-"}</Table.Td>
                <Table.Td>{comparableB.rawPreview || "-"}</Table.Td>
              </Table.Tr>
            </Table.Tbody>
          </Table>
        </Card>
      ) : (
        <EmptyState
          title={t("comparison.select_both")}
          description={t("comparison.subtitle")}
        />
      )}
    </>
  );
}
