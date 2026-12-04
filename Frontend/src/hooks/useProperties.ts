import { useCallback, useEffect, useState } from 'react';
import { fetchProperties } from '../api/client';
import type { Listing, PropertyFilters } from '../api/types';

export const DEFAULT_PAGE_SIZE = 9;

export interface SearchError {
  kind: 'validation_error' | 'error';
  message: string;
}

export interface UseProperties {
  listings: Listing[];
  total: number;
  page: number;
  pageSize: number;
  loading: boolean;
  /** Set only for a 400 (bad params) or a network/5xx failure -- never for a well-formed, zero-match 200. */
  error: SearchError | null;
  hasSearched: boolean;
  search: (filters: PropertyFilters) => void;
  setPage: (page: number) => void;
}

/**
 * Owns the committed filters + page, and re-fetches whenever either
 * changes. `search()` always resets to page 1 so a new filter set never
 * leaves the user stranded on a page past the new result count.
 */
export function useProperties(pageSize: number = DEFAULT_PAGE_SIZE): UseProperties {
  const [filters, setFilters] = useState<PropertyFilters>({});
  const [page, setPageState] = useState(1);
  const [listings, setListings] = useState<Listing[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<SearchError | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    fetchProperties(filters, page, pageSize, controller.signal).then((result) => {
      if (controller.signal.aborted) return;
      setLoading(false);
      setHasSearched(true);
      if (result.kind === 'success') {
        setListings(result.data.results);
        setTotal(result.data.total);
        setError(null);
      } else {
        setListings([]);
        setTotal(0);
        setError({ kind: result.kind, message: result.message });
      }
    });
    return () => controller.abort();
  }, [filters, page, pageSize]);

  const search = useCallback((nextFilters: PropertyFilters) => {
    setFilters(nextFilters);
    setPageState(1);
  }, []);

  const setPage = useCallback((nextPage: number) => {
    setPageState(nextPage);
  }, []);

  return { listings, total, page, pageSize, loading, error, hasSearched, search, setPage };
}
