import { useState } from "react";
import { Alert, Select, Stack, Card, Text, Group, Badge, Accordion, Loader, Center, Paper } from "@mantine/core";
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
  const decisionColor =
    candidate.decision === "qualified" ? "cyan" :
    candidate.decision === "not_qualified" ? "red" : "yellow";
  const candidateLabel = candidate.candidate_name || `${candidate.resume_id.slice(0, 8)}...`;

  return (
    <Card withBorder shadow="sm" padding="lg" radius="lg">
      <Group justify="space-between" mb="md" align="flex-start">
        <Group gap="sm" align="center">
          <Badge size="md" radius="sm" variant="filled" color="cyan">
            #{candidate.rank}
          </Badge>
          <Stack gap={0}>
            <Text size="lg" fw={700}>
              {candidateLabel}
            </Text>
            {candidate.candidate_name && (
              <Text size="xs" c="dimmed" style={{ fontFamily: "monospace" }}>
                {candidate.resume_id.slice(0, 8)}...
              </Text>
            )}
          </Stack>
        </Group>
        <Group gap="xs" justify="flex-end">
          <Badge color={decisionColor} variant="filled" size="md">
            {candidate.decision.replace("_", " ")}
          </Badge>
          <Badge color={candidate.must_have_pass ? "cyan" : "red"} variant="light" size="md">
            Must-have {candidate.must_have_pass ? "pass" : "fail"}
          </Badge>
          <ScoreBadge score={candidate.overall_score} size="lg" />
        </Group>
      </Group>

      <Text size="md" c="dimmed" mb="xs">
        Decision confidence: {(candidate.decision_confidence * 100).toFixed(0)}%
      </Text>
      <Text size="md" mb="md" lineClamp={3}>
        {candidate.summary}
      </Text>

      <Accordion variant="contained">
        {candidate.deal_breakers.length > 0 && (
          <Accordion.Item value="deal-breakers">
            <Accordion.Control>
              <Text size="md" fw={700}>
                Deal breakers
              </Text>
            </Accordion.Control>
            <Accordion.Panel>
              <Stack gap={6}>
                {candidate.deal_breakers.map((s, i) => (
                  <Text key={i} size="md" c="red.4">
                    {s}
                  </Text>
                ))}
              </Stack>
            </Accordion.Panel>
          </Accordion.Item>
        )}

        <Accordion.Item value="matched">
          <Accordion.Control>
            <Text size="md" fw={700}>
              {t("match.matched_skills")}
            </Text>
          </Accordion.Control>
          <Accordion.Panel>
            <Stack gap={8}>
              {candidate.matched_skills.map((s) => (
                <Group key={s.skill} justify="space-between">
                  <Text size="md">{s.skill}</Text>
                  <Text size="sm" c="dimmed">
                    {t("match.confidence")}: {(s.confidence * 100).toFixed(0)}%
                  </Text>
                </Group>
              ))}
            </Stack>
          </Accordion.Panel>
        </Accordion.Item>

        <Accordion.Item value="missing">
          <Accordion.Control>
            <Text size="md" fw={700}>
              {t("match.missing_skills")}
            </Text>
          </Accordion.Control>
          <Accordion.Panel>
            <Group gap="xs">
              {candidate.missing_skills.map((s) => (
                <Badge key={s} color="red" variant="light" size="md">
                  {s}
                </Badge>
              ))}
            </Group>
          </Accordion.Panel>
        </Accordion.Item>

        <Accordion.Item value="strengths">
          <Accordion.Control>
            <Text size="md" fw={700}>
              {t("match.strengths")}
            </Text>
          </Accordion.Control>
          <Accordion.Panel>
            <Stack gap={6}>
              {candidate.strengths.map((s, i) => (
                <Text key={i} size="md" c="cyan.4">
                  {s}
                </Text>
              ))}
            </Stack>
          </Accordion.Panel>
        </Accordion.Item>

        <Accordion.Item value="gaps">
          <Accordion.Control>
            <Text size="md" fw={700}>
              {t("match.gaps")}
            </Text>
          </Accordion.Control>
          <Accordion.Panel>
            <Stack gap={6}>
              {candidate.gaps.map((g, i) => (
                <Text key={i} size="md" c="orange.4">
                  {g}
                </Text>
              ))}
            </Stack>
          </Accordion.Panel>
        </Accordion.Item>

        {candidate.benchmark_comparison && (
          <Accordion.Item value="benchmark">
            <Accordion.Control>
              <Text size="md" fw={700}>
                {t("match.benchmark_comparison")}
              </Text>
            </Accordion.Control>
            <Accordion.Panel>
              <Text size="md">{candidate.benchmark_comparison}</Text>
            </Accordion.Panel>
          </Accordion.Item>
        )}

        {(candidate.similar_hired_patterns.length > 0 || candidate.similar_rejected_patterns.length > 0) && (
          <Accordion.Item value="patterns">
            <Accordion.Control>
              <Text size="md" fw={700}>
                Historical patterns
              </Text>
            </Accordion.Control>
            <Accordion.Panel>
              <Stack gap="xs">
                {candidate.similar_hired_patterns.map((s, i) => (
                  <Text key={`hired-${i}`} size="md" c="cyan.4">
                    {s}
                  </Text>
                ))}
                {candidate.similar_rejected_patterns.map((s, i) => (
                  <Text key={`rejected-${i}`} size="md" c="red.4">
                    {s}
                  </Text>
                ))}
              </Stack>
            </Accordion.Panel>
          </Accordion.Item>
        )}

        {candidate.risk_flags.length > 0 && (
          <Accordion.Item value="risks">
            <Accordion.Control>
              <Text size="md" fw={700}>
                Risk flags
              </Text>
            </Accordion.Control>
            <Accordion.Panel>
              <Stack gap={6}>
                {candidate.risk_flags.map((s, i) => (
                  <Text key={i} size="md" c="orange.4">
                    {s}
                  </Text>
                ))}
              </Stack>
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
  const { execute: match, loading: matching, error: matchError } = useMutation(runMatch);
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
      <PageHeader title={t("match.start")} subtitle={t("match.subtitle")} />

      <Paper withBorder radius="lg" p="lg" mb="lg">
        <Group align="flex-end" wrap="wrap">
          <Select
            data={(jds || []).map((jd: JDResponse) => ({ value: jd.id, label: `${jd.title} - ${jd.department}` }))}
            value={selectedJdId}
            onChange={setSelectedJdId}
            placeholder={t("match.select_jd")}
            searchable
            style={{ flex: 1, minWidth: 280 }}
            size="md"
          />
          <GradientButton onClick={handleMatch} loading={matching} disabled={!selectedJdId}>
            {t("match.start")}
          </GradientButton>
        </Group>
      </Paper>

      {matching && (
        <Center py="xl">
          <Stack align="center" gap="md">
            <Loader size="lg" />
            <Text c="dimmed" size="md">
              {t("match.searching")}
            </Text>
          </Stack>
        </Center>
      )}

      {matchError && !matching && (
        <Alert color="red" variant="light" mb="lg">
          {matchError.message}
        </Alert>
      )}

      {result && !matching && (
        <>
          {result.benchmark_count > 0 && (
            <Card withBorder radius="lg" mb="lg" p="md">
              <Text size="md" fw={700}>
                {t("match.benchmarks")} - {result.positive_benchmark_count} HIRED / {result.negative_benchmark_count} REJECTED
              </Text>
            </Card>
          )}

          <Text size="md" c="dimmed" mb="md">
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
