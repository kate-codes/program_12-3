import { createTheme } from '@mui/material/styles';

/**
 * Keeps the accent purple from the pre-MUI index.css palette, switching
 * light/dark off `prefers-color-scheme` the same way that file did --
 * `colorSchemeSelector: 'media'` is MUI's equivalent of that media query
 * rather than a manual light/dark toggle.
 */
export const theme = createTheme({
  cssVariables: { colorSchemeSelector: 'media' },
  colorSchemes: {
    light: {
      palette: {
        primary: { main: '#aa3bff' },
        background: { default: '#fff', paper: '#fff' },
      },
    },
    dark: {
      palette: {
        primary: { main: '#c084fc' },
        background: { default: '#16171d', paper: '#1f2028' },
      },
    },
  },
  shape: { borderRadius: 10 },
  typography: {
    fontFamily: 'system-ui, "Segoe UI", Roboto, sans-serif',
  },
});

export default theme;
