/**
 * Mirrors Backend/BusinessLogic/app/schemas.py (`ListingOut`, `PropertiesPage`).
 * Response bodies are snake_case even though query params are camelCase --
 * see validation.py's docstring for why those two conventions differ.
 */

export type ListingStatus = 'active' | 'pending' | 'sold';

export type PetPolicy = 'allowed' | 'not_allowed' | 'restricted';

export interface Listing {
  id: number;
  source: string;
  source_id: string;
  address: string;
  city: string;
  state: string;
  zip: string;
  price: number;
  bedrooms: number;
  bathrooms: number;
  sqft: number;
  latitude: number;
  longitude: number;
  listed_date: string;
  status: ListingStatus;
  description: string;
  relevance_score: number;
}

export interface PropertiesPage {
  results: Listing[];
  total: number;
  page: number;
  page_size: number;
}

/** GET /properties query params, per validation.py's `parse_property_filters`. */
export interface PropertyFilters {
  minPrice?: number;
  maxPrice?: number;
  minBedrooms?: number;
  maxBedrooms?: number;
  minBathrooms?: number;
  maxBathrooms?: number;
  /** Minimum sqft -- the API's own query param is just called `sqft`. */
  sqft?: number;
  city?: string;
  zip?: string;
  status?: ListingStatus;
  petPolicy?: PetPolicy;
  keyword?: string;
  targetBudget?: number;
}

export const LISTING_STATUSES: ListingStatus[] = ['active', 'pending', 'sold'];

export const PET_POLICIES: PetPolicy[] = ['allowed', 'not_allowed', 'restricted'];
