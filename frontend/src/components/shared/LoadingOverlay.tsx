import { Center, Loader, Stack, Text } from "@mantine/core";

interface LoadingOverlayProps {
  message?: string;
}

export function LoadingOverlay({ message }: LoadingOverlayProps) {
  return (
    <Center py="xl">
      <Stack align="center" gap="sm">
        <Loader size="md" />
        {message && (
          <Text c="dimmed" size="md">
            {message}
          </Text>
        )}
      </Stack>
    </Center>
  );
}
