import { useState } from "react";
import { Select, Stack, Card, Text, Group, Badge, Accordion, Progress, Loader, Center } from "@mantine/core";
import { useTranslation } from "react-i18next";
import { PageHeader } from "../../components/shared/PageHeader";
import { ScoreBadge } from "../../components/shared/ScoreBadge";
import { EmptyState } from "../../components/shared/EmptyState";
import { GradientButton } from "../../components/shared/GradientButton";
import { useQuery, useMutation } from "../../hooks/useApi";
import { listJDs } from "../../api/jds";
import { runMatch } from "../../api/matches";
import type { JDResponse, MatchResponse, CandidateMatchInfo } from "../../api/types";

function CandidateCard({ candidate }: { candidate: CandidateMatchInfo }) {
  const { t } = useTranslation();

  return (
    <Card withBorder shadow="sm" padding="lg" radius="md">
      <Group justify="space-between" mb="sm">
        <Group gap="sm">
          <Badge size="lg" radius="sm" variant="filled" color="indigo">
            #{candidate.rank}
          </Badge>
          <Text size="sm" c="dimmed" style={{ fontFamily: "monospace" }}>
            {candidate.resume_id.slice(0, 8)}...
          </Text>
        </Group>
        <ScoreBadge score={candidate.overall_score} size="lg" />
      </Group>
      <Text size="sm" mb="md" lineClamp={3}>
        {candidate.summary}
      </Text>
      <Accordion variant="contained">
        <Accordion.Item value="matched">
          <Accordion.Control>
            <Text size="sm" fw={500}>{t("match.matched_skills")}</Text>
          </Accordion.Control>
          <Accordion.Panel>
            <Stack gap={4}>
              {candidate.matched_skills.map((s) => (
                <Group key={s.skill} justify="space-between">
                  <Text size="sm">{s.skill}</Text>
                  <Text size="xs" c="dimmed">
                    {t("match.confidence")}: {(s.confidence * 100).toFixed(0)}%
                  </Text>
                </Group>
              ))}
            </Stack>
          </Accordion.Panel>
        </Accordion.Item>
        <Accordion.Item value="missing">
          <Accordion.Control>
            <Text size="sm" fw={500}>{t("match.missing_skills")}</Text>
          </Accordion.Control>
          <Accordion.Panel>
            <Group gap="xs">
              {candidate.missing_skills.map((s) => (
                <Badge key={s} color="red" variant="light" size="sm">{s}</Badge>
              ))}
            </Group>
          </Accordion.Panel>
        </Accordion.Item>
        <Accordion.Item value="strengths">
          <Accordion.Control>
            <Text size="sm" fw={500}>{t("match.strengths")}</Text>
          </Accordion.Control>
          <Accordion.Panel>
            <Stack gap={4}>
              {candidate.strengths.map((s, i) => (
                <Text key={i} size="sm" c="teal">{s}</Text>
              ))}
            </Stack>
          </Accordion.Panel>
        </Accordion.Item>
        <Accordion.Item value="gaps">
          <Accordion.Control>
            <Text size="sm" fw={500}>{t("match.gaps")}</Text>
          </Accordion.Control>
          <Accordion.Panel>
            <Stack gap={4}>
              {candidate.gaps.map((g, i) => (
                <Text key={i} size="sm" c="orange">{g}</Text>
              ))}
            </Stack>
          </Accordion.Panel>
        </Accordion.Item>
        {candidate.benchmark_comparison && (
          <Accordion.Item value="benchmark">
            <Accordion.Control>
              <Text size="sm" fw={500}>{t("match.benchmark_comparison")}</Text>
            </Accordion.Control>
            <Accordion.Panel>
              <Text size="sm">{candidate.benchmark_comparison}</Text>
            </Accordion.Panel>
          </Accordion.Item>
        )}
      </Accordion>
    </Card>
  );
}

export function MatchPage() {
  const { t } = useTranslation();
  const { data: jds } = useQuery(() => listJDs("open"));
  const [selectedJdId, setSelectedJdId] = useState<string | null>(null);
  const { execute: match, loading: matching } = useMutation(runMatch);
  const [result, setResult] = useState<MatchResponse | null>(null);

  const handleMatch = async () => {
    if (!selectedJdId) return;
    try {
      const res = await match(selectedJdId);
      setResult(res);
    } catch {
      // handled by hook
    }
  };

  return (
    <>
      <PageHeader title={t("match.start")} />

      <Card withBorder shadow="sm" padding="lg" radius="md" mb="lg">
        <Group align="flex-end">
          <Select
            data={(jds || []).map((jd: JDResponse) => ({ value: jd.id, label: `${jd.title} - ${jd.department}` }))}
            value={selectedJdId}
            onChange={setSelectedJdId}
            placeholder={t("match.select_jd")}
            searchable
            style={{ flex: 1 }}
          />
          <GradientButton onClick={handleMatch} loading={matching} disabled={!selectedJdId}>
            {t("match.start")}
          </GradientButton>
        </Group>
      </Card>

      {matching && (
        <Center py="xl">
          <Stack align="center">
            <Loader size="lg" />
            <Text c="dimmed">{t("match.searching")}</Text>
          </Stack>
        </Center>
      )}

      {result && !matching && (
        <>
          {result.benchmark_count > 0 && (
            <Card bg="blue.0" mb="lg" withBorder>
              <Text size="sm" fw={500}>
                {t("match.benchmarks")} — {t("match.benchmark_count", { count: result.benchmark_count })}
              </Text>
            </Card>
          )}

          <Text size="sm" c="dimmed" mb="md">
            {t("match.candidate_count", { count: result.ranked_candidates.length })}
          </Text>

          <Stack gap="md">
            {result.ranked_candidates.map((c) => (
              <CandidateCard key={c.resume_id} candidate={c} />
            ))}
          </Stack>
        </>
      )}

      {!result && !matching && (
        <EmptyState
          title={t("match.no_results")}
          description={t("match.select_jd")}
        />
      )}
    </>
  );
}
