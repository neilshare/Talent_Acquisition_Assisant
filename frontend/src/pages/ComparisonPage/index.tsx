import { useState } from "react";
import { Select, SimpleGrid, Table, Text, Group, Stack, Card, Paper } from "@mantine/core";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { EmptyState } from "../../components/shared/EmptyState";
import { SkillBadge } from "../../components/shared/SkillBadge";
import { useQuery } from "../../hooks/useApi";
import { listResumes, getResume } from "../../api/resumes";
import type { ParsedResume } from "../../api/types";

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
  const [detailA, setDetailA] = useState<ParsedResume | null>(null);
  const [detailB, setDetailB] = useState<ParsedResume | null>(null);

  const handleSelectA = async (id: string | null) => {
    setCandidateA(id);
    if (id) {
      const res = await getResume(id);
      setDetailA(res.structured_data);
    } else {
      setDetailA(null);
    }
  };

  const handleSelectB = async (id: string | null) => {
    setCandidateB(id);
    if (id) {
      const res = await getResume(id);
      setDetailB(res.structured_data);
    } else {
      setDetailB(null);
    }
  };

  const resumeOptions = (resumes || []).map((r) => ({
    value: r.id,
    label: `${r.most_recent_title || r.original_filename} (${r.total_years_experience ?? 0}y)`,
  }));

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
                <Table.Td c={diffColor(detailA.seniority_level, detailB.seniority_level, false)}>
                  {detailA.most_recent_title}
                </Table.Td>
                <Table.Td c={diffColor(detailB.seniority_level, detailA.seniority_level, false)}>
                  {detailB.most_recent_title}
                </Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("comparison.experience_years")}</Table.Td>
                <Table.Td c={diffColor(detailA.total_years_experience, detailB.total_years_experience)}>
                  {detailA.total_years_experience ?? "-"} {t("resume.years_short")}
                </Table.Td>
                <Table.Td c={diffColor(detailB.total_years_experience, detailA.total_years_experience)}>
                  {detailB.total_years_experience ?? "-"} {t("resume.years_short")}
                </Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("resume.seniority")}</Table.Td>
                <Table.Td>{detailA.seniority_level || "-"}</Table.Td>
                <Table.Td>{detailB.seniority_level || "-"}</Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("comparison.education_level")}</Table.Td>
                <Table.Td>
                  {detailA.education?.[0] ? `${detailA.education[0].degree} - ${detailA.education[0].school}` : "-"}
                </Table.Td>
                <Table.Td>
                  {detailB.education?.[0] ? `${detailB.education[0].degree} - ${detailB.education[0].school}` : "-"}
                </Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("comparison.skill_match")}</Table.Td>
                <Table.Td>
                  <Group gap={6}>
                    {detailA.skills.map((s) => (
                      <SkillBadge key={s.name} name={s.name} years={s.years} />
                    ))}
                    {detailA.skills.length === 0 && <Text size="md" c="dimmed">-</Text>}
                  </Group>
                </Table.Td>
                <Table.Td>
                  <Group gap={6}>
                    {detailB.skills.map((s) => (
                      <SkillBadge key={s.name} name={s.name} years={s.years} />
                    ))}
                    {detailB.skills.length === 0 && <Text size="md" c="dimmed">-</Text>}
                  </Group>
                </Table.Td>
              </Table.Tr>
              <Table.Tr>
                <Table.Td fw={700}>{t("resume.languages")}</Table.Td>
                <Table.Td>{detailA.languages?.join(", ") || "-"}</Table.Td>
                <Table.Td>{detailB.languages?.join(", ") || "-"}</Table.Td>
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
