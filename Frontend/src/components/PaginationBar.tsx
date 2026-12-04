import { Pagination, Stack, Typography } from '@mui/material';

interface PaginationBarProps {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
}

export function PaginationBar({ page, pageSize, total, onPageChange }: PaginationBarProps) {
  if (total === 0) {
    return null;
  }

  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const start = (page - 1) * pageSize + 1;
  const end = Math.min(total, page * pageSize);

  return (
    <Stack
      direction={{ xs: 'column', sm: 'row' }}
      spacing={1.5}
      sx={{ justifyContent: 'space-between', alignItems: 'center' }}
    >
      <Typography variant='body2' color='text.secondary'>
        Showing {start}–{end} of {total}
      </Typography>
      <Pagination
        page={page}
        count={pageCount}
        color='primary'
        shape='rounded'
        onChange={(_event, value) => onPageChange(value)}
      />
    </Stack>
  );
}

export default PaginationBar;
