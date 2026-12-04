import { Alert, AlertTitle, Grid, Paper, Skeleton, Stack, Typography } from '@mui/material';
import SearchOffIcon from '@mui/icons-material/SearchOff';
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutlineOutlined';
import { ListingCard } from './ListingCard';
import type { Listing } from '../api/types';
import type { SearchError } from '../hooks/useProperties';

interface ResultsListProps {
  listings: Listing[];
  loading: boolean;
  error: SearchError | null;
  hasSearched: boolean;
}

const SKELETON_COUNT = 6;

/**
 * Keeps the README's two failure shapes visually distinct: a validation
 * error (400, query never ran) renders as an alert with the server's own
 * message, while a well-formed search with zero matches (200, empty
 * `results`) renders the no-results panel below -- never the error
 * alert, since that's a correct answer, not a failure.
 */
export function ResultsList({ listings, loading, error, hasSearched }: ResultsListProps) {
  if (error) {
    return (
      <Alert severity='error' icon={<ErrorOutlineIcon />}>
        <AlertTitle>
          {error.kind === 'validation_error' ? 'Invalid search' : 'Something went wrong'}
        </AlertTitle>
        {error.message}
      </Alert>
    );
  }

  if (loading) {
    return (
      <Grid container spacing={2}>
        {Array.from({ length: SKELETON_COUNT }).map((_, index) => (
          <Grid key={index} size={{ xs: 12, sm: 6, md: 4 }}>
            <Skeleton variant='rounded' height={220} />
          </Grid>
        ))}
      </Grid>
    );
  }

  if (hasSearched && listings.length === 0) {
    return (
      <Paper variant='outlined' sx={{ p: 4, textAlign: 'center' }}>
        <Stack spacing={1} sx={{ alignItems: 'center' }}>
          <SearchOffIcon sx={{ fontSize: 40, color: 'text.disabled' }} />
          <Typography variant='h6'>No listings match your search</Typography>
          <Typography variant='body2' color='text.secondary'>
            Try widening your filters — a different price range, city, or fewer advanced filters.
          </Typography>
        </Stack>
      </Paper>
    );
  }

  return (
    <Grid container spacing={2}>
      {listings.map((listing) => (
        <Grid key={listing.id} size={{ xs: 12, sm: 6, md: 4 }}>
          <ListingCard listing={listing} />
        </Grid>
      ))}
    </Grid>
  );
}

export default ResultsList;
