import {
  AppBar,
  Container,
  CssBaseline,
  Stack,
  ThemeProvider,
  Toolbar,
  Typography,
} from '@mui/material';
import ApartmentIcon from '@mui/icons-material/Apartment';
import { FilterPanel } from './components/FilterPanel';
import { ResultsList } from './components/ResultsList';
import { PaginationBar } from './components/PaginationBar';
import { useProperties } from './hooks/useProperties';
import { theme } from './theme';

function App() {
  const { listings, total, page, pageSize, loading, error, hasSearched, search, setPage } =
    useProperties();

  const handlePageChange = (nextPage: number) => {
    setPage(nextPage);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <AppBar
        position='static'
        color='default'
        elevation={0}
        sx={{ borderBottom: 1, borderColor: 'divider' }}
      >
        <Toolbar>
          <ApartmentIcon color='primary' sx={{ mr: 1.5 }} />
          <Typography variant='h6' component='div' sx={{ fontWeight: 600 }}>
            Property Search
          </Typography>
        </Toolbar>
      </AppBar>

      <Container maxWidth='lg' sx={{ py: 4 }}>
        <Stack spacing={3}>
          <FilterPanel onSearch={search} loading={loading} />
          <ResultsList
            listings={listings}
            loading={loading}
            error={error}
            hasSearched={hasSearched}
          />
          <PaginationBar
            page={page}
            pageSize={pageSize}
            total={total}
            onPageChange={handlePageChange}
          />
        </Stack>
      </Container>
    </ThemeProvider>
  );
}

export default App;
