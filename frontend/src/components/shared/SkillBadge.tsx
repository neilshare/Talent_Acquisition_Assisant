import { Badge, Group, Text } from "@mantine/core";

interface SkillBadgeProps {
  name: string;
  years?: number | null;
}

export function SkillBadge({ name, years }: SkillBadgeProps) {
  return (
    <Badge variant="light" color="indigo" size="sm">
      <Group gap={4} wrap="nowrap">
        <span>{name}</span>
        {years != null && years > 0 && (
          <Text component="span" opacity={0.7} size="xs">
            {years}y
          </Text>
        )}
      </Group>
    </Badge>
  );
}
