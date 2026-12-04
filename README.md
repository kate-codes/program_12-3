# Sample work --> multi-tenant ingestion and search platform

## Preview of the completed UI

![Property Search frontend](frontend.png)

## What we have: 

MLS_A and MLS_B feed for now, likely many more potential feeds in the future account for scaling. 

## What we need to build: 
We need a system for ingesting, normalizing, deduplicating, and serving property listings across multiple MLS feeds. A multi-tenant ingestion and search platform!

### UI should support **Core User Flows:** 

#### Filter 
- [ ] minPrice
- [ ] maxPrice
- [ ] minBedrooms
- [ ] maxBedrooms (advanced feature)
- [ ] minBathrooms (advanced feature)
- [ ] maxBathrooms (advanced feature)
- [ ] sqft (advanced feature)
- [ ] city
- [ ] location (Zip) (advanced feature)
- [ ] status (advanced feature)
- [ ] pet policy (advanced feature)
- [ ] free-text keyword matched against the description

#### Search (Search Service)
A `targetBudget` value, used along with recency to rank results by **relevance score**:

```
relevance_score = (0.7 × price_proximity) + (0.3 × recency_score)
```

- **`price_proximity`** — how close the listing's price is to `targetBudget`, normalized 0–1 (closer = higher):

  ```
  price_proximity = max(0, 1 - |price - targetBudget| / targetBudget)
  ```

  Scales off `targetBudget` itself rather than the result set's price range, so it's deterministic per-listing and doesn't shift depending on what else matched the filters. It hits `0` once a listing's price is off by `targetBudget` or more in either direction (e.g. a $450k budget zeroes out at $0 and at $900k+), and `1` at an exact match. Guard: if `targetBudget` is `0`, skip the division and treat `price_proximity` as `0` rather than dividing by zero.

- **`recency_score`** — how recently `listedDate` was updated, decaying linearly to `0` over a 90-day window:

  ```
  days_since_listed = today - listedDate   (in days, floored at 0 for future-dated listings)
  recency_score = max(0, 1 - days_since_listed / 90)
  ```

  A listing listed today scores `1`; a listing 90+ days old scores `0`.

- **`targetBudget`** — a user-supplied search parameter, not a tenant default. If omitted, default to the midpoint of `minPrice`/`maxPrice` when those filters are set; otherwise drop the price term from the score entirely **and renormalize** — `relevance_score` becomes just `recency_score` (effective weight `1.0`), not `0.3 × recency_score` against a silently-zeroed price term.

Weights are fixed for now (`0.7` / `0.3`) rather than tuned per tenant — same "static now, learn later" approach as `source_trust` (see [Matching & Merge Rules](#matching--merge-rules)). Revisit once there's usage data to tune against.

In our case we want to make it easy to see the relevance score, so let's make it where every listing's relevance score is visible in some way.

Let's update the [public domain Open Clip Art Library Listing](https://commons.wikimedia.org/wiki/File:House.svg) to display this value dynamically? See [HouseIcon.tsx](Frontend\assets\HouseIcon.tsx)

#### Pagination
Pagination through results, with the user able to see and move between pages.

#### Input Validation
Two different failure shapes have to stay distinct — collapsing them into one is exactly where "silent empty result" or "wrong data" bugs come from:

- **Invalid request (`400`, query never runs):** the parameters themselves are malformed or self-contradictory, independent of what's in the data — e.g. `minPrice > maxPrice`, `pageSize <= 0` (or `page < 1`), a non-numeric value on a numeric param (`minPrice=abc`), negative `minBedrooms`. These return a structured error body (e.g. `{ "error": "minPrice (500000) cannot exceed maxPrice (300000)" }`) and the UI surfaces that message directly — never silently swap/clamp the values and run the query anyway.
- **Valid request, zero matches (`200`, empty result):** the parameters are well-formed but nothing in the dataset matches — e.g. a `city` with no listings. This is not an error, it's a correct answer. The API returns `200` with an empty `results` array (and accurate `total`/pagination metadata), and the UI renders the existing **no-results** state, not an error banner.

The sample dataset makes both paths easy to exercise: `city=Nowhereville` hits no-results, `minPrice=900000&maxPrice=100000` hits the `400`.

## Basal Sample Requirements based on what the Sample Data Tells Us
Looking across the 12 sample records, a real-world ingestion pipeline has to handle several messy realities right away:

* **Duplicate & Near-Duplicate Listings:** `A1`/`B7` (`123 Main St, Apt 4B` vs. `123 Main Street, Unit 4B`), `A3`/`B9` (`789 Pine Rd`), and `A5`/`B11` (`55 Elm Ct` vs. `55 Elm Court`) represent the same properties with slightly different prices, descriptions, and listing dates.
* **Conflicting Metadata:** `A2` and `B8` both refer to `456 Oak Ave/Avenue` in Springfield, VA with identical coordinates (`38.7791, -77.1901`), beds, baths, and sqft, yet list different ZIP codes (`22150` vs. `22151`).
* **Unstructured Attributes:** Pet policies (`"Pet friendly"`, `"Pets allowed"`, `"no pets"`, `"Pet restrictions apply"`, `"no pets due to HOA"`) and amenities (`"garage"`, `"pool"`, `"cul-de-sac"`, `"Metro"`) live inside `description` rather than structured fields.
* **Lifecycle & Geo Data:** Listings have statuses (`active`, `pending`), `listedDate` values, and `latitude`/`longitude` coordinates needed for map search and proximity queries.

## Full-Stack Architecture

### Limits 
- Must have a python backend
- Must have react frontend with typescript

### Backend (Ingest & Data Layers Compute and Storage)
#### CDK 
Infrastructure as code (IaC) is the practice of provisioning and managing IT infrastructure—such as servers, networks, databases, and storage—through machine-readable configuration files rather than manual setup or graphical interfaces. In this case we want to use CDK for managing all infra and also for CI/CD and Monitoring stack configurations (see [future work](#future-work)). We can assume we'll eventually use AWS CDK (aws-cdk-lib) to organize infrastructure into three dedicated layers: a self-mutating CI/CD pipeline (pipelines.CodePipeline), automated testing hooks (ShellStep and aws-cdk-lib/assertions), and observability constructs (aws-cloudwatch).

#### Event-Driven Ingestion Pipeline (Python + Kafka/SQS + AWS Lambda/ECS) with Data Validation and Normalization
- We treat incoming records from the MLS feeds (MLS_A, MLS_B) as events published to an ingestion topic/queue (e.g., mls.raw.ingested) rather than synchronous HTTP writes. Each event is stamped with the `tenant_id` of whichever customer's subscription pulled it — `source` (which feed) and `tenant_id` (whose account) are independent, which is what lets `A2`/`B8` land in the same tenant partition and still get merged.
- Use Python workers for schema validation, address/unit normalization, geospatial/fuzzy deduplication, and attribute enrichment (e.g., extracting pet rules or indexing listing descriptions/amenities into embeddings). Favor **Lambda** for short, bursty validation steps and **ECS** for anything approaching Lambda's 15-minute execution timeout or running at sustained/high volume, where ECS's steady-state (autoscaling) capacity beats per-invocation billing on cost. (Note: when getting ready for production we can put some monitoring in here so that we can identify whether any of the processes here would be better on ECS than Lambda, initially let's put all the compute on Lambda for this layer though just to get the prototype up.)

#### Multi-Tenant Data Layer (AWS Aurora PostgreSQL + PostGIS Extension):
- Isolate tenants cleanly (via tenant_id columns + row-level security or schema/DB isolation depending on enterprise tier) across `raw_listings`, `canonical_properties`, `property_source_links`, and `field_conflicts`.
- `tenant_id` is assigned at ingestion time based on whose subscription pulled the record, not derived from `source` — a tenant can subscribe to multiple feeds (e.g. both `MLS_A` and `MLS_B`), and the merge logic only ever compares records sharing a `tenant_id`, regardless of which feed they came from.
- Use **PostGIS** for bounding-box/radius queries and spatial proximity checks (such as matching A1/B7 or A2/B8 by coordinates). The spatial/fuzzy-match index is partitioned by `tenant_id` (e.g. a composite index on `(tenant_id, geom)`) so candidate pairs are never generated across tenants in the first place. Then provision the database, queues/topics, IAM, and ECS workloads via CDK (Terraform is an option here but we should use CDK in this case see [tradeoffs](#tradeoffs)).

#### API & Search Service
One Python service to serve the frontend directly.

- For the prototype build: a single FastAPI (or Flask) app backed by a real Postgres database — not an in-memory list. A seed script for loading `sample_listings.json` into a `listings` table. Filtering, scoring, and pagination run as real SQL-backed queries plus app-level relevance scoring, not a mocked response.
- This is intentionally the simple, pre-ingestion-pipeline schema: a single `listings` table, no multi-tenancy, no `canonical_properties`/`property_source_links`. The [Multi-Tenant Data Layer](#multi-tenant-data-layer-aws-aurora-postgresql--postgis-extension) schema above is the production evolution of this table once the ingestion pipeline actually exists — not something the prototype needs yet.
- Query logic (filters, scoring, validation) stays server-side, off the client.
- Caveat: Python workers on SQS/Kafka/ECS must handle heavy ingestion/dedup workloads asynchronously — never inline in the API's request path.

### Frontend
- Plain React + TypeScript (Vite), calling the Python API directly over REST — no Next.js, no server routes, no BFF. The ground rules only ask for a UI that "actually calls your API and renders real results"; there's no SSR/SEO need here that would justify a meta-framework.
- Search/filter controls, a results list (address, price, bedrooms, and relevance score per listing — see the `HouseIcon` treatment below), pagination controls, and loading/no-results/error states per [Input Validation](#input-validation).
- Tenant context, map view, and source-attribution/field-discrepancy UI (e.g. A2 vs. B8's ZIP) are production-scope extensions once multi-tenancy and the dedup pipeline actually exist — not part of the prototype build. See [UI should support **Core User Flows:**](#ui-should-support-core-user-flows) for what is.

### Diagram

Here is my breakdown of the architecture. 

```mermaid
flowchart TD
    subgraph Sources["MLS Feeds (tenant-scoped)"]
        A["MLS_A"]
        B["MLS_B"]
        F["Future feeds..."]
    end

    subgraph Ingestion["Event-Driven Ingestion Pipeline (Python)"]
        Q[["mls.raw.ingested<br/>Kafka / SQS"]]
        W["Workers (ECS / Lambda)<br/>validate, normalize, dedupe, enrich"]
    end

    subgraph Data["Multi-Tenant Data Layer<br/>Aurora PostgreSQL + PostGIS"]
        RL[("raw_listings")]
        CP[("canonical_properties")]
        PSL[("property_source_links")]
        FC[("field_conflicts<br/>(future / HITL, not built yet)")]
        ST[("source_trust<br/>(source, field_name) -> trust_score")]
    end

    subgraph API["Search API (Python / FastAPI)"]
        EP["GET /properties, GET /properties/:id<br/>filter + score + paginate"]
    end

    subgraph UI["React + TypeScript SPA"]
        Filters["Search / Filter Controls"]
        MapList["Synchronized Map + Results List"]
        Detail["Listing Detail<br/>source attribution + field conflicts"]
    end

    CDK{{"AWS CDK<br/>IaC, CI/CD, Observability"}}

    A --> Q
    B --> Q
    F --> Q
    Q --> W
    W --> RL
    W --> CP
    W --> PSL
    W --> FC

    RL --> EP
    CP --> EP
    PSL --> EP
    FC --> EP

    EP --> Filters
    EP --> MapList
    EP --> Detail

    ST -. "trust_score lookup for conflict resolution" .-> W

    CDK -.-> Ingestion
    CDK -.-> Data
    CDK -.-> API

    style FC stroke-dasharray: 5 5
```

## Data Modeling & Deduplication Strategy

Rather than overwriting raw feed data destructively, separate **raw source records** from **canonical properties**:

1. **`raw_listings`**: Populated by entries like what you see in the [sample_listings.json](sample_listings.json) "raws". Stores every ingested payload keyed by `(source, id)` along with a `raw_payload` JSONB snapshot and `last_seen_at`. `last_seen_at` is purely an ingestion-pipeline timestamp (when *we* last saw this record) — it's used for staleness/dead-record detection (see Future Work), never for deciding which source's data is more current. This preserves provenance and lets you re-run normalization rules later.
2. **`canonical_properties`**: Represents the unified property shown to end users, storing normalized address components, canonical coordinates, best/latest price and status, extracted attributes (like `pet_policy`), and a `primary_listing_id`. "Latest" is literal: on every new ingestion event for an already-linked `raw_listing`, the mutable/lifecycle fields (`price`, `description`, `status`) get refreshed from whichever linked source has the newest `listedDate` the feed's own self-reported recency, not our ingestion timestamp e.g. `A2`'s Sept 2 update overwrites the price and description even though `B8` was the first to merge into this canonical property. Structural/identity fields (`zip`, `address`, `bedrooms`, `bathrooms`, `sqft`, coordinates) are explicitly *not* refreshed this way — see Conflict Resolution below for why.
3. **`property_source_links`**: Maps `canonical_property_id` to one or more `raw_listings` rows with a `merge_score` (the **merge score**) and `match_status` (`auto_merged`, `needs_review`, `rejected`).
4. **`field_conflicts`** *(future work, not part of the initial build — see [Future Work](#future-work))*: Placeholder for the HITL review queue described under [Conflict Resolution](#conflict-resolution). In the initial prototype, conflicting field values are just resolved automatically (higher-trust feed / geocoder-verified value, see Matching & Merge Rules below) and nothing is persisted for review. Once built, this table would be created when two linked `raw_listings` disagree on a field and `source_trust` doesn't give a clear winner for that `field_name` (comparable or tied `trust_score`s), storing `canonical_property_id`, `field_name` (e.g. `zip`), `conflicting_values` (JSONB map of `source` → value, e.g. `{"MLS_A": "22150", "MLS_B": "22151"}`), and a `resolution_status` (`open`, `resolved`, `dismissed`) — with `resolved_value`, `resolved_by`, and `resolved_at` set once a human (or a future automated rule) picks a winner.
5. **`source_trust`**: A small reference table keyed on `(source, field_name)` → `trust_score`, with a source-level default row (`field_name = null`) used as fallback when there's no field-specific override. Seeded statically (e.g. via config/seed script) for the initial build — this is what "higher-trust feed" actually resolves against in Conflict Resolution below, since a source can be reliable on `price`/`bedrooms` while still being weak on `zip`/`address`.

### Matching & Merge Rules

* **Tenant Partitioning (hard filter, not a signal):** Candidate pairs are only ever generated within the same `tenant_id` — two `raw_listings` from different tenants are never compared, let alone scored. This runs *before* the merge score, not as an input to it, so a near-identical property in another tenant's feed can't accidentally get merged in. If the same physical property appears in two tenants' feeds, it gets deduped separately per tenant (two canonical properties, not one shared row) — a deliberate tradeoff for strict isolation.
* **Merge Score (Deterministic + Spatial + Fuzzy Scoring):** 
We need to normalize the data like so: 
- street suffixes (`St` → `Street`, `Ave` → `Avenue`, `Ct` → `Court`)
- unit designators (`Apt` → `Unit`)
- then compute a merge score for candidate pairs using normalized address similarity, Haversine/PostGIS distance (e.g., within 50–100 meters), and structural parity (`bedrooms`, `bathrooms`, `sqft`).
* **Recency-Based Field Refresh:** Mutable/lifecycle fields (`price`, `description`, `status`) are expected to legitimately change over a listing's life, so the newest `listedDate` among linked sources just wins and overwrites `canonical_properties` outright — no conflict, no review. This deliberately uses `listedDate` (the feed's self-reported recency), not `last_seen_at` (our ingestion timestamp). A slow-polling feed re-ingesting an unchanged payload could otherwise "win" purely from poll timing, not because its data is actually newer.
* **Conflict Resolution:** Structural/identity fields (`zip`, `address`, `bedrooms`, `bathrooms`, `sqft`, coordinates) don't get the recency treatment. In case of a mismatch there is more likely a data error than a real change, so blindly trusting whichever source re-ingested last would just be a coin flip dressed up as a timestamp. When `A2` and `B8` conflict on `zip`, look up each source's `trust_score` for that `field_name` in `source_trust`: a clear winner auto-resolves the value (no review needed), and a tie flags the field conflict instead of silently picking one at random.
* **Attribute Extraction:** Parse `description` using deterministic rules first (e.g., regex/keyword classifiers for pet rules and garage/pool/transit mentions)


## Tradeoffs 

I decided to build this out around an early or mid-stage startup of reasonable size (maybe still sub 500 employees), or alternatively a massive enterprise putting together a tiger team to test the waters on a prototype in a new space.

### Technology 
Limiting to Python backend so it is easy to hire for the backend developer portion of the team and easy to expand into future work with semantic / LLM extraction as a natural next step. We can also grow into using Sqlalchemy and Alembic (or PeeWee if necessary) for ORM choice.

#### Cloud Provider
**AWS** over multi-cloud (because you can use both Apache Kafka and Amazon SQS on AWS, either separately or together in the same architecture) is the best move for this level of project and for hiring or getting a small team together to implement. AWS CDK offers distinct workflow and architectural advantages for AWS-native teams. CDK is better for developer experience because you can write infrastructure as code (IaC) in general purpose programming languages like TypeScript, Python, Java, Go, or C# rather than HashiCorp Configuration Language (HCL). This gives you native loops, conditionals, type safety, and IDE autocomplete out of the box. CDK includes opinionated, AWS-maintained High-level abstractions (L2/L3 constructs) that bundle sensible security defaults and boilerplate together. A few lines of CDK can generate dozens of underlying IAM roles, security groups, and routing rules that you would otherwise wire manually in Terraform. CDK choice also gives the pros of infrastructure testing, unified backend monorepos are more possible, cleaner code, etc.

### ECS vs Lambda 
Lambda bills per-invocation and caps out at a 15-minute hard timeout, so it's great for short/bursty validation work but gets both expensive and architecturally awkward for sustained or long-running jobs (e.g., batch dedup/enrichment over many records), where ECS's steady-state (and still autoscaling) capacity wins on cost and removes the timeout ceiling.

### Conflict Resolution
When trying to ensure dedup of data records with a potential for incorrect data entering the DB. We accept that there will be some human error caught in the mix, although we will always attempt to minimize, one of the only real-world ways to really prevent it is to have a Human-in-the-loop (HITL) process. It would only be to monitor and sort-out these conflicts where the feeds have equal or universally low trust, and the system would need to highlight specific data fields that are in contention, not every field. There are real-world locations that have the same external address and extremely similar internal data, for instance a duplex might have the same street but different apartment numbers. A human error on the input field could accidentally dedup the duplex. 😲

This would be backed by a future `field_conflicts` table (see [Data Modeling & Deduplication Strategy](#data-modeling--deduplication-strategy)) — not built in the initial prototype — where each open row is one field-level disagreement a reviewer needs to pick a winner on, rather than a dump of every mismatched record.

### Attribute Extraction
IRL future work on this would be to build a semantic / LLM extraction step with confidence scores for nuanced descriptions, and perhaps for localization. For example in Europe a bathroom would be called a WC short for a "water closet".

Additionally RAG enrichment (e.g., extracting pet rules or indexing listing descriptions/amenities into embeddings/vector search for natural-language or RAG-assisted property Q&A) is out of scope for the Ingestion Pipeline for this prototype, but would be reasonable to implement IRL.

### PROTOTYPE VS. IRL System -- Search Service and APIs that serve the frontend exclusively
Earlier drafts of this doc floated a Next.js/TypeScript BFF in front of the Python services. Dropped that in favor of one Python API, backed by a real Postgres database, serving the React frontend directly. Which keeps the real logic in one language in one place which may be easier to hire folks to manage. It's still a genuine, production-shaped API (real DB, real indexes, real HTTP), just without the ingestion pipeline in front of it yet.

# Future Work
## Post Prototype Work -- Suggested Build Sequence (MVP to Production)
Note: We did not build this for an authentication or authorization (authN/Z) requirement only as a strict ingest from public MLS feed and universally accessible get endpoints. Although, the get endpoints could at any point be network hardened, or security hardened to limit access, etc. ...

1. **Database & Seed Loader:** Create the schema in PostgreSQL/PostGIS and write a script to ingest `sample_listings.json` idempotently.
2. **Normalization & Deduplication Engine:** Build address standardization, merge score computation, and canonical property grouping; verify how `A1`/`B7`, `A2`/`B8`, `A3`/`B9`, and `A5`/`B11` are handled.
3. **Search & Detail API:** Expose `GET /properties` (filtering, sorting, pagination, map bounds) and `GET /properties/:id` (including linked MLS sources and price/status history).
4. **Frontend Search & Review UI:** Build the property search page, map/list sync, detail drawer, and a lightweight internal "Duplicate & Conflict Queue" for borderline matches.
5. **Production Hardening:** Add incremental sync cursors, dead-letter handling for malformed feed payloads, stale-listing detection when a feed stops sending an ID, and automated tests on tricky fixture cases. We have built this system primarily as a Get/Public no authN/Z requirement system. However, in the real world we may want to enable accounts with various features tied to specific personas (such as general user, admin, listing manager, tenant, etc.)
6. **Learned Trust Scoring:** The natural evolution of `source_trust` is computing `trust_score` automatically from HITL resolution history — how often a source's value got overturned per field — instead of the static, manually-seeded config. This has a cold-start problem though: you need resolved conflicts to exist before you can learn from them, so the static config is the right starting point, not something to build until `field_conflicts` has enough reviewed history behind it.