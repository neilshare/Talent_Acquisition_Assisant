import type { MantineTheme, MantineThemeOverride } from '@mantine/core';

export const componentOverrides: MantineThemeOverride['components'] = {
  AppShell: {
    styles: (theme: MantineTheme) => ({
      root: {
        position: 'relative',
      },
      header: {
        background: 'rgba(8, 13, 22, 0.92)',
        backdropFilter: 'blur(12px)',
        borderBottom: `1px solid ${theme.colors.dark[4]}`,
      },
      navbar: {
        background: 'rgba(12, 18, 28, 0.94)',
        backdropFilter: 'blur(12px)',
        borderRight: `1px solid ${theme.colors.dark[4]}`,
      },
      main: {
        background: 'transparent',
        minHeight: '100vh',
        color: theme.white,
      },
    }),
  },
  Card: {
    defaultProps: {
      radius: 'lg',
      shadow: 'sm',
      padding: 'lg',
    },
    styles: (theme: MantineTheme) => ({
      root: {
        border: `1px solid ${theme.colors.dark[4]}`,
        background: 'rgba(14, 20, 32, 0.82)',
        backdropFilter: 'blur(14px)',
        boxShadow: '0 18px 40px rgba(0, 0, 0, 0.28)',
      },
    }),
  },
  Paper: {
    defaultProps: {
      radius: 'lg',
      p: 'lg',
    },
    styles: (theme: MantineTheme) => ({
      root: {
        border: `1px solid ${theme.colors.dark[4]}`,
        background: 'rgba(14, 20, 32, 0.82)',
        backdropFilter: 'blur(14px)',
      },
    }),
  },
  Button: {
    defaultProps: {
      radius: 'lg',
    },
    styles: {
      root: {
        fontWeight: 700,
        letterSpacing: '0.01em',
        transition: 'transform 140ms ease, box-shadow 140ms ease',
      },
    },
  },
  ActionIcon: {
    defaultProps: {
      radius: 'lg',
      variant: 'subtle',
    },
  },
  Badge: {
    defaultProps: {
      radius: 'sm',
    },
    styles: {
      root: {
        letterSpacing: '0.02em',
        fontWeight: 700,
      },
    },
  },
  NavLink: {
    styles: (theme: MantineTheme) => ({
      root: {
        borderRadius: theme.radius.md,
        marginBottom: theme.spacing.xs,
        color: theme.colors.gray[4],
        transition: 'background-color 140ms ease, color 140ms ease',
        '&[data-active="true"]': {
          background: theme.colors.cyan[7],
          color: theme.white,
        },
      },
    }),
  },
  Modal: {
    defaultProps: {
      radius: 'lg',
      size: 'lg',
    },
    styles: (theme: MantineTheme) => ({
      content: {
        border: `1px solid ${theme.colors.dark[4]}`,
        background: 'rgba(10, 16, 26, 0.96)',
        backdropFilter: 'blur(14px)',
        boxShadow: '0 28px 80px rgba(0, 0, 0, 0.42)',
      },
    }),
  },
  Tabs: {
    styles: (theme: MantineTheme) => ({
      tab: {
        borderRadius: theme.radius.lg,
        fontWeight: 700,
        color: theme.colors.gray[4],
        '&[data-active="true"]': {
          background: theme.colors.cyan[7],
          color: theme.white,
        },
      },
      list: {
        gap: theme.spacing.xs,
        background: 'rgba(14, 20, 32, 0.72)',
        padding: theme.spacing.xs,
        borderRadius: theme.radius.lg,
        border: `1px solid ${theme.colors.dark[4]}`,
      },
    }),
  },
  SegmentedControl: {
    styles: (theme: MantineTheme) => ({
      root: {
        background: 'rgba(14, 20, 32, 0.72)',
        padding: theme.spacing.xs,
        border: `1px solid ${theme.colors.dark[4]}`,
      },
      label: {
        fontWeight: 700,
      },
      indicator: {
        borderRadius: `calc(${theme.radius.lg} - 2px)`,
        background: theme.colors.cyan[7],
      },
    }),
  },
  Select: {
    styles: (theme: MantineTheme) => ({
      input: {
        borderRadius: theme.radius.lg,
        background: 'rgba(14, 20, 32, 0.86)',
        borderColor: theme.colors.dark[4],
        color: theme.white,
        boxShadow: 'none',
      },
      dropdown: {
        borderRadius: theme.radius.lg,
        overflow: 'hidden',
        background: theme.colors.dark[7],
      },
    }),
  },
  TextInput: {
    defaultProps: {
      radius: 'lg',
    },
    styles: (theme: MantineTheme) => ({
      input: {
        boxShadow: 'none',
        background: 'rgba(14, 20, 32, 0.86)',
        borderColor: theme.colors.dark[4],
        color: theme.white,
      },
    }),
  },
  Textarea: {
    styles: (theme: MantineTheme) => ({
      input: {
        boxShadow: 'none',
        background: 'rgba(14, 20, 32, 0.86)',
        borderColor: theme.colors.dark[4],
        color: theme.white,
      },
    }),
  },
  Table: {
    styles: (theme: MantineTheme) => ({
      table: {
        borderCollapse: 'separate',
        borderSpacing: 0,
        color: theme.white,
      },
      th: {
        background: theme.colors.dark[6],
        color: theme.colors.gray[2],
        fontWeight: 700,
        textTransform: 'uppercase',
        letterSpacing: '0.08em',
        fontSize: theme.fontSizes.xs,
      },
      td: {
        borderTop: `1px solid ${theme.colors.dark[4]}`,
      },
      tr: {
        '&:hover td': {
          background: theme.colors.dark[5],
        },
      },
    }),
  },
  Accordion: {
    styles: (theme: MantineTheme) => ({
      item: {
        border: `1px solid ${theme.colors.dark[4]}`,
        borderRadius: theme.radius.lg,
        overflow: 'hidden',
        background: 'rgba(14, 20, 32, 0.72)',
      },
      control: {
        paddingTop: theme.spacing.md,
        paddingBottom: theme.spacing.md,
      },
    }),
  },
};
