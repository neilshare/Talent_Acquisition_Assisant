import { Badge, Group, Text } from "@mantine/core";

interface SkillBadgeProps {
  name: string;
  years?: number | null;
}

export function SkillBadge({ name, years }: SkillBadgeProps) {
  return (
    <Badge variant="filled" color="cyan" size="md">
      <Group gap={6} wrap="nowrap">
        <span>{name}</span>
        {years != null && years > 0 && (
          <Text component="span" opacity={0.8} size="sm">
            {years}y
          </Text>
        )}
      </Group>
    </Badge>
  );
}
