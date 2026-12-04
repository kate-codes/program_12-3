import { useRef, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Button,
  Grid,
  IconButton,
  InputAdornment,
  MenuItem,
  Paper,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import type { SvgIconProps, TextFieldProps } from '@mui/material';
import ArrowDropDownIcon from '@mui/icons-material/ArrowDropDown';
import ClearIcon from '@mui/icons-material/Clear';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import SearchIcon from '@mui/icons-material/Search';
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined';
import RestartAltIcon from '@mui/icons-material/RestartAlt';
import type { ListingStatus, PetPolicy, PropertyFilters } from '../api/types';
import { LISTING_STATUSES, PET_POLICIES } from '../api/types';

interface FormState {
  minPrice: string;
  maxPrice: string;
  minBedrooms: string;
  maxBedrooms: string;
  minBathrooms: string;
  maxBathrooms: string;
  sqft: string;
  city: string;
  zip: string;
  status: ListingStatus | '';
  petPolicy: PetPolicy | '';
  keyword: string;
  targetBudget: string;
}

const EMPTY_FORM: FormState = {
  minPrice: '',
  maxPrice: '',
  minBedrooms: '',
  maxBedrooms: '',
  minBathrooms: '',
  maxBathrooms: '',
  sqft: '',
  city: '',
  zip: '',
  status: '',
  petPolicy: '',
  keyword: '',
  targetBudget: '',
};

const STATUS_LABELS: Record<ListingStatus, string> = {
  active: 'Active',
  pending: 'Pending',
  sold: 'Sold',
};

const PET_POLICY_LABELS: Record<PetPolicy, string> = {
  allowed: 'Pets allowed',
  not_allowed: 'No pets',
  restricted: 'Pet restrictions apply',
};

function toNumber(value: string): number | undefined {
  return value === '' ? undefined : Number(value);
}

function toFilters(form: FormState): PropertyFilters {
  return {
    minPrice: toNumber(form.minPrice),
    maxPrice: toNumber(form.maxPrice),
    minBedrooms: toNumber(form.minBedrooms),
    maxBedrooms: toNumber(form.maxBedrooms),
    minBathrooms: toNumber(form.minBathrooms),
    maxBathrooms: toNumber(form.maxBathrooms),
    sqft: toNumber(form.sqft),
    city: form.city === '' ? undefined : form.city,
    zip: form.zip === '' ? undefined : form.zip,
    status: form.status === '' ? undefined : form.status,
    petPolicy: form.petPolicy === '' ? undefined : form.petPolicy,
    keyword: form.keyword === '' ? undefined : form.keyword,
    targetBudget: toNumber(form.targetBudget),
  };
}

interface ClearableTextFieldProps extends Omit<
  TextFieldProps,
  'value' | 'onChange' | 'slotProps' | 'label'
> {
  label: string;
  value: string;
  onValueChange: (value: string) => void;
  /** Distinct from `onValueChange` -- clicking "x" applies the search immediately, typing doesn't. */
  onClear: () => void;
  startAdornment?: ReactNode;
}

/** A plain/number TextField with an "x" that resets its value to '' and re-runs the search immediately -- typing still waits for Search, same as every other field. */
function ClearableTextField({
  label,
  value,
  onValueChange,
  onClear,
  startAdornment,
  ...rest
}: ClearableTextFieldProps) {
  return (
    <TextField
      {...rest}
      label={label}
      value={value}
      onChange={(event) => onValueChange(event.target.value)}
      slotProps={{
        input: {
          startAdornment,
          endAdornment:
            value !== '' ? (
              <InputAdornment position='end'>
                <IconButton size='small' edge='end' aria-label={`Clear ${label}`} onClick={onClear}>
                  <ClearIcon fontSize='small' />
                </IconButton>
              </InputAdornment>
            ) : undefined,
        },
      }}
    />
  );
}

/**
 * MUI's documented clearable-select pattern: swap the dropdown arrow for
 * a clickable "x" once a value is selected. `pointerEvents: 'auto'`
 * undoes the `pointer-events: none` MUI puts on the select icon by
 * default (so clicks normally pass through to the trigger), and the
 * `onMouseDown` stopPropagation keeps that same click from also opening
 * the dropdown.
 */
function createClearableSelectIcon(hasValue: boolean, onClear: () => void, clearLabel: string) {
  return function ClearableSelectIcon(props: SvgIconProps) {
    if (!hasValue) {
      return <ArrowDropDownIcon {...props} />;
    }
    return (
      <ClearIcon
        {...props}
        fontSize='small'
        role='button'
        aria-label={clearLabel}
        aria-hidden={false}
        sx={{ pointerEvents: 'auto !important', cursor: 'pointer', zIndex: 1 }}
        onMouseDown={(event) => event.stopPropagation()}
        onClick={onClear}
      />
    );
  };
}

interface FilterPanelProps {
  onSearch: (filters: PropertyFilters) => void;
  loading: boolean;
}

/**
 * Deliberately does not block submission on client-side range checks
 * (e.g. minPrice > maxPrice) -- the root README calls for the server's
 * 400 + `{"error": "..."}` body to be surfaced verbatim, not silently
 * swapped/clamped away before the request ever goes out.
 */
export function FilterPanel({ onSearch, loading }: FilterPanelProps) {
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  // The last form state that was actually searched (via Search, Reset, or a
  // prior "x"). `handleClear` re-searches against THIS, not the live `form`
  // -- otherwise clicking "x" on one field would silently also apply
  // whatever unsubmitted edits happen to be sitting in other fields, since
  // typing alone is supposed to wait for an explicit Search.
  const committedFormRef = useRef<FormState>(EMPTY_FORM);

  const setField = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  /** Resets one field to its initial (empty) value and applies the search immediately, unlike typing which waits for Search. */
  const handleClear = <K extends keyof FormState>(key: K) => {
    setForm((prev) => ({ ...prev, [key]: EMPTY_FORM[key] }));
    const nextCommitted = { ...committedFormRef.current, [key]: EMPTY_FORM[key] };
    committedFormRef.current = nextCommitted;
    onSearch(toFilters(nextCommitted));
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    committedFormRef.current = form;
    onSearch(toFilters(form));
  };

  const handleReset = () => {
    setForm(EMPTY_FORM);
    committedFormRef.current = EMPTY_FORM;
    onSearch({});
  };

  return (
    <Paper
      component='form'
      onSubmit={handleSubmit}
      elevation={0}
      variant='outlined'
      sx={{ p: { xs: 2, sm: 3 } }}
    >
      <Stack spacing={2.5}>
        <Grid container spacing={2}>
          <Grid size={{ xs: 12, sm: 6, md: 2.4 }}>
            <ClearableTextField
              label='Min Price'
              type='number'
              fullWidth
              size='small'
              value={form.minPrice}
              onValueChange={(value) => setField('minPrice', value)}
              onClear={() => handleClear('minPrice')}
              startAdornment={<InputAdornment position='start'>$</InputAdornment>}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2.4 }}>
            <ClearableTextField
              label='Max Price'
              type='number'
              fullWidth
              size='small'
              value={form.maxPrice}
              onValueChange={(value) => setField('maxPrice', value)}
              onClear={() => handleClear('maxPrice')}
              startAdornment={<InputAdornment position='start'>$</InputAdornment>}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2.4 }}>
            <ClearableTextField
              label='Min Bedrooms'
              type='number'
              fullWidth
              size='small'
              value={form.minBedrooms}
              onValueChange={(value) => setField('minBedrooms', value)}
              onClear={() => handleClear('minBedrooms')}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2.4 }}>
            <ClearableTextField
              label='City'
              fullWidth
              size='small'
              value={form.city}
              onValueChange={(value) => setField('city', value)}
              onClear={() => handleClear('city')}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2.4 }}>
            <ClearableTextField
              label='Target Budget'
              type='number'
              fullWidth
              size='small'
              value={form.targetBudget}
              onValueChange={(value) => setField('targetBudget', value)}
              onClear={() => handleClear('targetBudget')}
              startAdornment={<InputAdornment position='start'>$</InputAdornment>}
              helperText={
                <Tooltip title='Used to rank results by relevance score alongside recency. If left blank, defaults to the midpoint of Min/Max Price when set, otherwise results rank by recency only.'>
                  <Stack
                    component='span'
                    direction='row'
                    spacing={0.5}
                    sx={{ alignItems: 'center' }}
                  >
                    <InfoOutlinedIcon sx={{ fontSize: 14 }} />
                    <span>Affects relevance ranking</span>
                  </Stack>
                </Tooltip>
              }
            />
          </Grid>
        </Grid>

        <Grid size={12}>
          <ClearableTextField
            label='Keyword'
            placeholder='e.g. garage, pool, cul-de-sac'
            fullWidth
            size='small'
            value={form.keyword}
            onValueChange={(value) => setField('keyword', value)}
            onClear={() => handleClear('keyword')}
            startAdornment={
              <InputAdornment position='start'>
                <SearchIcon fontSize='small' />
              </InputAdornment>
            }
            helperText='Matched against listing descriptions'
          />
        </Grid>

        <Accordion
          elevation={0}
          disableGutters
          sx={{ border: 1, borderColor: 'divider', borderRadius: 1 }}
        >
          <AccordionSummary expandIcon={<ExpandMoreIcon />}>
            <Typography variant='subtitle2'>Advanced filters</Typography>
          </AccordionSummary>
          <AccordionDetails>
            <Grid container spacing={2}>
              <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                <ClearableTextField
                  label='Max Bedrooms'
                  type='number'
                  fullWidth
                  size='small'
                  value={form.maxBedrooms}
                  onValueChange={(value) => setField('maxBedrooms', value)}
                  onClear={() => handleClear('maxBedrooms')}
                />
              </Grid>
              <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                <ClearableTextField
                  label='Min Bathrooms'
                  type='number'
                  fullWidth
                  size='small'
                  value={form.minBathrooms}
                  onValueChange={(value) => setField('minBathrooms', value)}
                  onClear={() => handleClear('minBathrooms')}
                />
              </Grid>
              <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                <ClearableTextField
                  label='Max Bathrooms'
                  type='number'
                  fullWidth
                  size='small'
                  value={form.maxBathrooms}
                  onValueChange={(value) => setField('maxBathrooms', value)}
                  onClear={() => handleClear('maxBathrooms')}
                />
              </Grid>
              <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                <ClearableTextField
                  label='Min Sqft'
                  type='number'
                  fullWidth
                  size='small'
                  value={form.sqft}
                  onValueChange={(value) => setField('sqft', value)}
                  onClear={() => handleClear('sqft')}
                />
              </Grid>
              <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                <ClearableTextField
                  label='Zip'
                  fullWidth
                  size='small'
                  value={form.zip}
                  onValueChange={(value) => setField('zip', value)}
                  onClear={() => handleClear('zip')}
                />
              </Grid>
              <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                <TextField
                  label='Status'
                  select
                  fullWidth
                  size='small'
                  value={form.status}
                  onChange={(e) => setField('status', e.target.value as ListingStatus | '')}
                  slotProps={{
                    select: {
                      IconComponent: createClearableSelectIcon(
                        form.status !== '',
                        () => handleClear('status'),
                        'Clear Status'
                      ),
                    },
                  }}
                >
                  <MenuItem value=''>Any</MenuItem>
                  {LISTING_STATUSES.map((status) => (
                    <MenuItem key={status} value={status}>
                      {STATUS_LABELS[status]}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
              <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                <TextField
                  label='Pet Policy'
                  select
                  fullWidth
                  size='small'
                  value={form.petPolicy}
                  onChange={(e) => setField('petPolicy', e.target.value as PetPolicy | '')}
                  slotProps={{
                    select: {
                      IconComponent: createClearableSelectIcon(
                        form.petPolicy !== '',
                        () => handleClear('petPolicy'),
                        'Clear Pet Policy'
                      ),
                    },
                  }}
                >
                  <MenuItem value=''>Any</MenuItem>
                  {PET_POLICIES.map((policy) => (
                    <MenuItem key={policy} value={policy}>
                      {PET_POLICY_LABELS[policy]}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
            </Grid>
          </AccordionDetails>
        </Accordion>

        <Stack direction='row' spacing={1.5}>
          <Button type='submit' variant='contained' startIcon={<SearchIcon />} disabled={loading}>
            Search
          </Button>
          <Button
            type='button'
            variant='text'
            startIcon={<RestartAltIcon />}
            onClick={handleReset}
            disabled={loading}
          >
            Reset
          </Button>
        </Stack>
      </Stack>
    </Paper>
  );
}

export default FilterPanel;
