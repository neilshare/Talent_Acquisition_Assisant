import type { MantineTheme, MantineThemeOverride } from '@mantine/core';

export const componentOverrides: MantineThemeOverride['components'] = {
  AppShell: {
    styles: (_theme: MantineTheme) => ({
      root: {
        position: 'relative',
      },
      header: {
        background: 'var(--agent-header-bg)',
        backdropFilter: 'blur(12px)',
        borderBottom: '1px solid var(--agent-border)',
      },
      navbar: {
        background: 'var(--agent-navbar-bg)',
        backdropFilter: 'blur(12px)',
        borderRight: '1px solid var(--agent-border)',
      },
      main: {
        background: 'transparent',
        minHeight: '100vh',
        color: 'var(--agent-text)',
      },
    }),
  },
  Card: {
    defaultProps: {
      radius: 'lg',
      shadow: 'sm',
      padding: 'lg',
    },
    styles: () => ({
      root: {
        border: '1px solid var(--agent-border)',
        background: 'var(--agent-panel-bg)',
        backdropFilter: 'blur(14px)',
        boxShadow: '0 16px 36px rgba(15, 23, 42, 0.08)',
      },
    }),
  },
  Paper: {
    defaultProps: {
      radius: 'lg',
      p: 'lg',
    },
    styles: () => ({
      root: {
        border: '1px solid var(--agent-border)',
        background: 'var(--agent-panel-bg)',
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
        color: 'var(--agent-muted)',
        transition: 'background-color 140ms ease, color 140ms ease',
        '&[data-active="true"]': {
          background: 'var(--agent-active-surface)',
          color: 'var(--agent-text)',
        },
      },
    }),
  },
  Modal: {
    defaultProps: {
      radius: 'lg',
      size: 'lg',
    },
    styles: () => ({
      content: {
        border: '1px solid var(--agent-border)',
        background: 'var(--agent-modal-bg)',
        backdropFilter: 'blur(14px)',
        boxShadow: '0 28px 80px rgba(15, 23, 42, 0.18)',
      },
    }),
  },
  Tabs: {
    styles: (theme: MantineTheme) => ({
      tab: {
        borderRadius: theme.radius.lg,
        fontWeight: 700,
        color: 'var(--agent-muted)',
        '&[data-active="true"]': {
          background: 'var(--agent-active-surface)',
          color: 'var(--agent-text)',
        },
      },
      list: {
        gap: theme.spacing.xs,
        background: 'var(--agent-panel-soft)',
        padding: theme.spacing.xs,
        borderRadius: theme.radius.lg,
        border: '1px solid var(--agent-border-soft)',
      },
    }),
  },
  SegmentedControl: {
    styles: (theme: MantineTheme) => ({
      root: {
        background: 'var(--agent-panel-soft)',
        padding: theme.spacing.xs,
        border: '1px solid var(--agent-border-soft)',
      },
      label: {
        fontWeight: 700,
      },
      indicator: {
        borderRadius: `calc(${theme.radius.lg} - 2px)`,
        background: 'var(--mantine-color-cyan-6)',
      },
    }),
  },
  Select: {
    styles: (theme: MantineTheme) => ({
      input: {
        borderRadius: theme.radius.lg,
        background: 'var(--agent-input-bg)',
        borderColor: 'var(--agent-border)',
        color: 'var(--agent-text)',
        boxShadow: 'none',
      },
      dropdown: {
        borderRadius: theme.radius.lg,
        overflow: 'hidden',
        background: 'var(--agent-panel-strong)',
      },
    }),
  },
  TextInput: {
    defaultProps: {
      radius: 'lg',
    },
    styles: () => ({
      input: {
        boxShadow: 'none',
        background: 'var(--agent-input-bg)',
        borderColor: 'var(--agent-border)',
        color: 'var(--agent-text)',
      },
    }),
  },
  Textarea: {
    styles: () => ({
      input: {
        boxShadow: 'none',
        background: 'var(--agent-input-bg)',
        borderColor: 'var(--agent-border)',
        color: 'var(--agent-text)',
      },
    }),
  },
  Table: {
    styles: (theme: MantineTheme) => ({
      table: {
        borderCollapse: 'separate',
        borderSpacing: 0,
        color: 'var(--agent-text)',
      },
      th: {
        background: 'var(--agent-table-head)',
        color: 'var(--agent-text)',
        fontWeight: 700,
        textTransform: 'uppercase',
        letterSpacing: '0.08em',
        fontSize: theme.fontSizes.xs,
      },
      td: {
        borderTop: '1px solid var(--agent-border-soft)',
      },
      tr: {
        '&:hover td': {
          background: 'var(--agent-subtle-hover)',
        },
      },
    }),
  },
  Accordion: {
    styles: (theme: MantineTheme) => ({
      item: {
        border: '1px solid var(--agent-border)',
        borderRadius: theme.radius.lg,
        overflow: 'hidden',
        background: 'var(--agent-panel-soft)',
      },
      control: {
        paddingTop: theme.spacing.md,
        paddingBottom: theme.spacing.md,
      },
    }),
  },
};
