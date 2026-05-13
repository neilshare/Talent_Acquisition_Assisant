import { Center, Stack, Text, Button, type MantineColor } from "@mantine/core";
import { IconDatabaseOff } from "@tabler/icons-react";

interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: {
    label: string;
    onClick: () => void;
    color?: MantineColor;
  };
}

export function EmptyState({ icon, title, description, action }: EmptyStateProps) {
  return (
    <Center py="xl">
      <Stack align="center" gap="sm" maw={400}>
        {icon || <IconDatabaseOff size={48} stroke={1.5} color="var(--mantine-color-dimmed)" />}
        <Text fw={600} size="lg" ta="center">
          {title}
        </Text>
        {description && (
          <Text c="dimmed" size="sm" ta="center">
            {description}
          </Text>
        )}
        {action && (
          <Button mt="sm" color={action.color || "indigo"} onClick={action.onClick}>
            {action.label}
          </Button>
        )}
      </Stack>
    </Center>
  );
}
