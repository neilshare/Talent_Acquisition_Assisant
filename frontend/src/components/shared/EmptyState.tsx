import { Center, Stack, Text, Button, type MantineColor, Paper, ThemeIcon } from "@mantine/core";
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
      <Paper
        withBorder
        radius="lg"
        p="xl"
        style={{
          maxWidth: 460,
          width: "100%",
          textAlign: "center",
          background: "var(--agent-page-glass)",
        }}
      >
        <Stack align="center" gap="md">
          <ThemeIcon size={64} radius="md" variant="filled" color="cyan">
            {icon || <IconDatabaseOff size={30} stroke={1.5} />}
          </ThemeIcon>
          <Stack gap={8} align="center">
            <Text fw={700} size="lg" ta="center">
              {title}
            </Text>
            {description && (
              <Text c="dimmed" size="md" ta="center" lh={1.75}>
                {description}
              </Text>
            )}
          </Stack>
          {action && (
            <Button mt="xs" color={action.color || "cyan"} onClick={action.onClick}>
              {action.label}
            </Button>
          )}
        </Stack>
      </Paper>
    </Center>
  );
}
