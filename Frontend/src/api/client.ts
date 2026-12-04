import type { PropertiesPage, PropertyFilters } from './types';

/**
 * Same-origin in production (CloudFront proxies /api/*, see
 * Infra/infra/frontend_stack.py); for local dev, point this at wherever
 * `uvicorn app.main:app` is running (see Backend/BusinessLogic/README.md).
 */
const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? 'http://localhost:8000';

export type FetchPropertiesResult =
  | { kind: 'success'; data: PropertiesPage }
  | { kind: 'validation_error'; message: string }
  | { kind: 'error'; message: string };

function buildQueryString(filters: PropertyFilters, page: number, pageSize: number): string {
  const params = new URLSearchParams();
  const entries: Array<[string, string | number | undefined]> = [
    ['minPrice', filters.minPrice],
    ['maxPrice', filters.maxPrice],
    ['minBedrooms', filters.minBedrooms],
    ['maxBedrooms', filters.maxBedrooms],
    ['minBathrooms', filters.minBathrooms],
    ['maxBathrooms', filters.maxBathrooms],
    ['sqft', filters.sqft],
    ['city', filters.city],
    ['zip', filters.zip],
    ['status', filters.status],
    ['petPolicy', filters.petPolicy],
    ['keyword', filters.keyword],
    ['targetBudget', filters.targetBudget],
    ['page', page],
    ['pageSize', pageSize],
  ];
  for (const [key, value] of entries) {
    if (value !== undefined && value !== '') {
      params.set(key, String(value));
    }
  }
  return params.toString();
}

/**
 * Deliberately never collapses the API's two distinct non-2xx-adjacent
 * outcomes -- a structured 400 (`{"error": "..."}`, query never ran) vs.
 * a network/5xx failure -- into one generic "error" bucket, since the
 * root README calls out keeping "invalid request" and "zero matches"
 * visually distinct in the UI. A 200 with an empty `results` array is
 * NOT an error at all; it comes back as `kind: 'success'` and the caller
 * renders the no-results state from `data.results.length === 0`.
 */
export async function fetchProperties(
  filters: PropertyFilters,
  page: number,
  pageSize: number,
  signal?: AbortSignal
): Promise<FetchPropertiesResult> {
  const query = buildQueryString(filters, page, pageSize);

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/properties?${query}`, { signal });
  } catch {
    return {
      kind: 'error',
      message: 'Could not reach the search service. Check your connection and try again.',
    };
  }

  if (response.status === 400) {
    const body = (await response.json().catch(() => null)) as { error?: string } | null;
    return { kind: 'validation_error', message: body?.error ?? 'Invalid search parameters.' };
  }

  if (!response.ok) {
    return {
      kind: 'error',
      message: `Search service error (${response.status}). Please try again.`,
    };
  }

  const data = (await response.json()) as PropertiesPage;
  return { kind: 'success', data };
}
