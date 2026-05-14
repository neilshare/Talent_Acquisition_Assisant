import { createTheme } from '@mantine/core';
import { componentOverrides } from './components';

export const mantineTheme = createTheme({
  primaryColor: 'cyan',
  primaryShade: { light: 6, dark: 5 },
  defaultRadius: 'lg',
  fontFamily:
    '"Inter", "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif',
  headings: {
    fontFamily:
      '"Inter", "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif',
    fontWeight: '800',
  },
  fontSizes: {
    xs: '0.8rem',
    sm: '0.9rem',
    md: '1rem',
    lg: '1.1rem',
    xl: '1.25rem',
  },
  components: componentOverrides,
});
