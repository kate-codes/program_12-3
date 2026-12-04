import { Box, Card, CardContent, Chip, Divider, Stack, Tooltip, Typography } from '@mui/material';
import HotelIcon from '@mui/icons-material/Hotel';
import BathtubIcon from '@mui/icons-material/Bathtub';
import SquareFootIcon from '@mui/icons-material/SquareFoot';
import PlaceIcon from '@mui/icons-material/Place';
import { HouseIcon } from '../assets/HouseIcon';
import type { Listing, ListingStatus } from '../api/types';

const STATUS_COLOR: Record<ListingStatus, 'success' | 'warning' | 'default'> = {
  active: 'success',
  pending: 'warning',
  sold: 'default',
};

const currencyFormatter = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});

interface ListingCardProps {
  listing: Listing;
}

/**
 * The relevance score is rendered via the shared `HouseIcon` treatment
 * (root README: "make it where every listing's relevance score is
 * visible in some way") rather than as a plain number, so every card in
 * the results grid gets the same at-a-glance ranking cue.
 */
export function ListingCard({ listing }: ListingCardProps) {
  return (
    <Card variant='outlined' sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <CardContent sx={{ flexGrow: 1, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Stack
          direction='row'
          spacing={1}
          sx={{ justifyContent: 'space-between', alignItems: 'flex-start' }}
        >
          <Box sx={{ minWidth: 0 }}>
            <Typography variant='subtitle1' sx={{ fontWeight: 600, lineHeight: 1.25 }}>
              {listing.address}
            </Typography>
            <Stack
              direction='row'
              spacing={0.5}
              sx={{ alignItems: 'center', color: 'text.secondary' }}
            >
              <PlaceIcon sx={{ fontSize: 14 }} />
              <Typography variant='body2'>
                {listing.city}, {listing.state} {listing.zip}
              </Typography>
            </Stack>
          </Box>
          <Tooltip
            title={`Relevance score ${listing.relevance_score.toFixed(3)} — 0.7 × price proximity + 0.3 × recency`}
          >
            <Box sx={{ flexShrink: 0 }}>
              <HouseIcon value={listing.relevance_score} width={88} height={88} />
            </Box>
          </Tooltip>
        </Stack>

        <Stack direction='row' spacing={1} sx={{ alignItems: 'center' }}>
          <Typography variant='h6' sx={{ color: 'primary.main', fontWeight: 700 }}>
            {currencyFormatter.format(listing.price)}
          </Typography>
          <Chip
            size='small'
            label={listing.status}
            color={STATUS_COLOR[listing.status]}
            sx={{ textTransform: 'capitalize' }}
          />
        </Stack>

        <Stack direction='row' spacing={2} sx={{ color: 'text.secondary' }}>
          <Stack direction='row' spacing={0.5} sx={{ alignItems: 'center' }}>
            <HotelIcon fontSize='small' />
            <Typography variant='body2'>{listing.bedrooms} bd</Typography>
          </Stack>
          <Stack direction='row' spacing={0.5} sx={{ alignItems: 'center' }}>
            <BathtubIcon fontSize='small' />
            <Typography variant='body2'>{listing.bathrooms} ba</Typography>
          </Stack>
          <Stack direction='row' spacing={0.5} sx={{ alignItems: 'center' }}>
            <SquareFootIcon fontSize='small' />
            <Typography variant='body2'>{listing.sqft.toLocaleString()} sqft</Typography>
          </Stack>
        </Stack>

        <Divider />

        <Typography
          variant='body2'
          sx={{
            color: 'text.secondary',
            display: '-webkit-box',
            WebkitLineClamp: 3,
            WebkitBoxOrient: 'vertical',
            overflow: 'hidden',
          }}
        >
          {listing.description}
        </Typography>

        <Typography variant='caption' sx={{ color: 'text.disabled', mt: 'auto' }}>
          {listing.source} · {listing.source_id} · Listed {listing.listed_date}
        </Typography>
      </CardContent>
    </Card>
  );
}

export default ListingCard;
