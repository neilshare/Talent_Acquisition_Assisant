import { Text, Progress } from "@mantine/core";

function scoreColor(score: number): string {
  if (score >= 85) return "green";
  if (score >= 70) return "teal";
  if (score >= 50) return "yellow";
  return "red";
}

interface ScoreBadgeProps {
  score: number;
  showProgress?: boolean;
  size?: "sm" | "md" | "lg";
}

export function ScoreBadge({ score, showProgress = true, size = "md" }: ScoreBadgeProps) {
  const color = scoreColor(score);
  const fontSize = size === "lg" ? "2.1rem" : size === "md" ? "1.6rem" : "1.2rem";

  return (
    <div>
      <Text
        c={color}
        fw={700}
        style={{ fontSize, lineHeight: 1.15 }}
      >
        {Math.round(score)}
        <Text component="span" c="gray.5" size="md" fw={500}>
          /100
        </Text>
      </Text>
      {showProgress && <Progress value={score} color={color} size="sm" mt={6} />}
    </div>
  );
}
