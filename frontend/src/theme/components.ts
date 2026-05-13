import type { MantineThemeOverride } from '@mantine/core';

export const componentOverrides: MantineThemeOverride['components'] = {
  AppShell: {
    styles: {
      main: { background: 'var(--mantine-color-body)' },
    },
  },
};
