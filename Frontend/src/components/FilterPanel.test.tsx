import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { FilterPanel } from './FilterPanel';
import type { PropertyFilters } from '../api/types';

/**
 * Regression coverage for the "x" clear control: clicking it must reset
 * that field AND apply the search immediately with the field excluded,
 * for every basic and advanced input.
 *
 * Covers two real bugs found while writing this suite:
 * - Clearing one field was silently also applying whatever unsubmitted
 *   draft value happened to be sitting in another field (fixed via
 *   `committedFormRef` in FilterPanel -- "x" now re-searches against the
 *   last *committed* filters with just that one field cleared, not the
 *   live, possibly-dirty `form`).
 * - The Select clear icon (Status/Pet Policy) wasn't actually clickable
 *   in a real browser -- the underlying combobox div intercepted the
 *   click because MUI's base `.MuiSelect-icon` style wins the `pointer-
 *   events` cascade battle unless overridden with `!important`.
 *
 * (A `type='button'` check is also asserted below as a defensive pin --
 * MUI's IconButton already defaults to it, so this isn't guarding a live
 * bug, but it's cheap insurance against the classic "button inside a
 * form defaults to type=submit" footgun if that ever changes upstream.)
 */

interface SetUpAndSearchField {
  label: string;
  value: string;
  expectedKey: keyof PropertyFilters;
  /** jest-dom's `toHaveValue` wants `null` (not `''`) to assert an empty `type="number"` input. */
  isNumberInput: boolean;
}

const BASIC_FIELDS: SetUpAndSearchField[] = [
  { label: 'Min Price', value: '200000', expectedKey: 'minPrice', isNumberInput: true },
  { label: 'Max Price', value: '600000', expectedKey: 'maxPrice', isNumberInput: true },
  { label: 'Min Bedrooms', value: '2', expectedKey: 'minBedrooms', isNumberInput: true },
  { label: 'City', value: 'Springfield', expectedKey: 'city', isNumberInput: false },
  { label: 'Target Budget', value: '450000', expectedKey: 'targetBudget', isNumberInput: true },
  { label: 'Keyword', value: 'garage', expectedKey: 'keyword', isNumberInput: false },
];

const ADVANCED_FIELDS: SetUpAndSearchField[] = [
  { label: 'Max Bedrooms', value: '4', expectedKey: 'maxBedrooms', isNumberInput: true },
  { label: 'Min Bathrooms', value: '1', expectedKey: 'minBathrooms', isNumberInput: true },
  { label: 'Max Bathrooms', value: '3', expectedKey: 'maxBathrooms', isNumberInput: true },
  { label: 'Min Sqft', value: '900', expectedKey: 'sqft', isNumberInput: true },
  { label: 'Zip', value: '22150', expectedKey: 'zip', isNumberInput: false },
];

async function openAdvancedFilters(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByText('Advanced filters'));
}

describe('FilterPanel text/number field clear ("x") behavior', () => {
  it.each(BASIC_FIELDS)(
    'clearing "$label" removes it from the search immediately, without reviving the old value',
    async ({ label, value, expectedKey, isNumberInput }) => {
      const user = userEvent.setup();
      const onSearch = vi.fn();
      render(<FilterPanel onSearch={onSearch} loading={false} />);

      const input = screen.getByLabelText(label);
      await user.type(input, value);
      await user.click(screen.getByRole('button', { name: 'Search' }));

      expect(onSearch).toHaveBeenLastCalledWith(
        expect.objectContaining({ [expectedKey]: expect.anything() })
      );

      const clearButton = screen.getByRole('button', { name: `Clear ${label}` });
      // Guards the actual bug directly: an unset native button `type` defaults to
      // "submit" inside <Paper component='form'>, so clicking "x" would also
      // trigger the form's onSubmit with the stale, pre-clear value right behind
      // it -- visually clearing the field while silently reviving the old filter.
      expect(clearButton).toHaveAttribute('type', 'button');
      await user.click(clearButton);

      expect(input).toHaveValue(isNumberInput ? null : '');
      const lastCall = onSearch.mock.calls[onSearch.mock.calls.length - 1][0] as PropertyFilters;
      expect(lastCall[expectedKey]).toBeUndefined();
    }
  );

  it.each(ADVANCED_FIELDS)(
    'clearing advanced field "$label" removes it from the search immediately, without reviving the old value',
    async ({ label, value, expectedKey, isNumberInput }) => {
      const user = userEvent.setup();
      const onSearch = vi.fn();
      render(<FilterPanel onSearch={onSearch} loading={false} />);

      await openAdvancedFilters(user);

      const input = screen.getByLabelText(label);
      await user.type(input, value);
      await user.click(screen.getByRole('button', { name: 'Search' }));

      expect(onSearch).toHaveBeenLastCalledWith(
        expect.objectContaining({ [expectedKey]: expect.anything() })
      );

      const clearButton = screen.getByRole('button', { name: `Clear ${label}` });
      expect(clearButton).toHaveAttribute('type', 'button');
      await user.click(clearButton);

      expect(input).toHaveValue(isNumberInput ? null : '');
      const lastCall = onSearch.mock.calls[onSearch.mock.calls.length - 1][0] as PropertyFilters;
      expect(lastCall[expectedKey]).toBeUndefined();
    }
  );

  it('does not call onSearch a second time with the stale pre-clear value', async () => {
    const user = userEvent.setup();
    const onSearch = vi.fn();
    render(<FilterPanel onSearch={onSearch} loading={false} />);

    const keywordInput = screen.getByLabelText('Keyword');
    await user.type(keywordInput, 'pool');
    await user.click(screen.getByRole('button', { name: 'Search' }));
    onSearch.mockClear();

    await user.click(screen.getByRole('button', { name: 'Clear Keyword' }));

    expect(onSearch).toHaveBeenCalledTimes(1);
    expect(onSearch).toHaveBeenCalledWith(expect.objectContaining({ keyword: undefined }));
  });

  it('clearing one field does not silently apply an unsubmitted edit sitting in another field', async () => {
    const user = userEvent.setup();
    const onSearch = vi.fn();
    render(<FilterPanel onSearch={onSearch} loading={false} />);

    await user.type(screen.getByLabelText('Keyword'), 'garage');
    await user.click(screen.getByRole('button', { name: 'Search' }));
    onSearch.mockClear();

    // Never submitted via Search -- should stay a draft, not leak into the next query.
    await user.type(screen.getByLabelText('City'), 'ShouldNotApply');

    await user.click(screen.getByRole('button', { name: 'Clear Keyword' }));

    expect(onSearch).toHaveBeenCalledTimes(1);
    const lastCall = onSearch.mock.calls[0][0] as PropertyFilters;
    expect(lastCall.keyword).toBeUndefined();
    expect(lastCall.city).toBeUndefined();
    // The draft itself is untouched -- still there for the next explicit Search.
    expect(screen.getByLabelText('City')).toHaveValue('ShouldNotApply');
  });
});

/**
 * The clear icon's clickability relies on a `pointer-events: auto
 * !important` override beating the base `.MuiSelect-icon` style (verified
 * directly against real Chromium via Playwright -- it works there). jsdom's
 * CSS engine doesn't resolve that merged `!important` declaration the same
 * way, so `userEvent.click` 's real-geometry pointer-events pre-check
 * reports a false "element intercepts pointer events" here. `fireEvent`
 * skips that pre-check; it's used only for this one click, where jsdom's
 * fidelity gap, not app behavior, is what's in question.
 */
describe('FilterPanel select field clear behavior', () => {
  it('clearing Status removes it from the search immediately', async () => {
    const user = userEvent.setup();
    const onSearch = vi.fn();
    render(<FilterPanel onSearch={onSearch} loading={false} />);

    await openAdvancedFilters(user);

    await user.click(screen.getByLabelText('Status'));
    await user.click(await screen.findByRole('option', { name: 'Active' }));
    await user.click(screen.getByRole('button', { name: 'Search' }));

    expect(onSearch).toHaveBeenLastCalledWith(expect.objectContaining({ status: 'active' }));

    fireEvent.click(screen.getByRole('button', { name: 'Clear Status' }));

    const lastCall = onSearch.mock.calls[onSearch.mock.calls.length - 1][0] as PropertyFilters;
    expect(lastCall.status).toBeUndefined();
  });

  it('clearing Pet Policy removes it from the search immediately', async () => {
    const user = userEvent.setup();
    const onSearch = vi.fn();
    render(<FilterPanel onSearch={onSearch} loading={false} />);

    await openAdvancedFilters(user);

    await user.click(screen.getByLabelText('Pet Policy'));
    await user.click(await screen.findByRole('option', { name: 'Pets allowed' }));
    await user.click(screen.getByRole('button', { name: 'Search' }));

    expect(onSearch).toHaveBeenLastCalledWith(expect.objectContaining({ petPolicy: 'allowed' }));

    fireEvent.click(screen.getByRole('button', { name: 'Clear Pet Policy' }));

    const lastCall = onSearch.mock.calls[onSearch.mock.calls.length - 1][0] as PropertyFilters;
    expect(lastCall.petPolicy).toBeUndefined();
  });
});
