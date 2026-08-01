# Personal Finance Dashboard

A cloud-native personal finance dashboard with statistical spending insights, built on AWS serverless infrastructure with a Python + C++ backend and a React + TypeScript frontend.

Built as a portfolio project to demonstrate applied cloud architecture (AWS Lambda, API Gateway, DynamoDB, S3, Lambda Layers), a real cross-language integration (Python calling compiled C++ modules via pybind11 — including a documented, benchmarked optimization from a JSON-based interface to a numpy buffer-based one), and full-stack development with infrastructure-as-code throughout.

## Overview

The dashboard ingests transaction data, stores it in DynamoDB, and surfaces three kinds of insight via compiled C++ analysis modules:

- **Anomaly detection** — flags transactions that are statistical outliers within their category (median + MAD, not mean/stddev — see [Known Limitations](#known-limitations) for why). Runs through a numpy buffer-based C++ module (see [Performance](#performance-anomaly-detection-json-vs-numpy)).
- **Subscription price-creep detection** — flags recurring charges whose price has increased over time
- **Category trend detection** — flags categories with 3+ consecutive months of rising spend, tagged `actionable` or `informational` based on whether the category is elastic (discretionary) or inelastic (fixed/necessary)

Since this is an MVP built for demonstration rather than connected to a real bank, transaction data comes from a synthetic data generator rather than a live financial API (no Plaid, no OAuth, no third-party account linking).

## Architecture

```mermaid
flowchart TD
    Gen[Synthetic Data Generator] -->|JSON batches| Ingest
    FE[React + TypeScript Frontend] -->|JWT auth| Login
    FE --> Summary
    FE --> Insights
    FE --> Transactions
    Login[Login Lambda] -->|JWT| FE
    Ingest[Ingest Lambda] --> S3[(S3 - raw batches)]
    Ingest --> DDB[(DynamoDB - Transactions)]
    Summary[Summary Lambda] --> DDB
    Transactions[Transactions Lambda] --> DDB
    Insights[Insights Lambda] --> DDB
    Insights --> NumpyLayer[C++ Insights Layer<br/>anomaly detection - numpy buffers]
    Insights --> JsonLayer[C++ Insights Layer<br/>subscriptions + trends - JSON]
```

All backend infrastructure is defined in `backend/template.yaml` (AWS SAM) — nothing is provisioned by hand through the console.

## Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Backend compute | Python 3.14 (AWS Lambda) | Serverless, scales to zero, no idle cost |
| Analysis engine (anomaly detection) | C++ via pybind11 + numpy buffers, packaged as a Lambda Layer | Crosses the Python↔C++ boundary once per call as contiguous arrays instead of once per row — benchmarked 4.5-7x faster than a per-row JSON/dict interface at scale, with the margin growing as data volume grows (see [Performance](#performance-anomaly-detection-json-vs-numpy)) |
| Analysis engine (subscriptions + trends) | C++ via pybind11, JSON string in/out, packaged as a Lambda Layer | String/date-keyed logic that doesn't map cleanly onto fixed-width numeric buffers, so it kept the original JSON interface |
| Database | DynamoDB | Fast key-based lookups; `category-index` GSI for category queries |
| Object storage | S3 | Durable raw-batch archive, decoupled from the queryable DynamoDB records |
| API layer | API Gateway (REST) | Routes HTTP requests to Lambda functions |
| Auth | JWT (PyJWT + bcrypt) | Single-user MVP auth, no third-party auth provider |
| Frontend | React + TypeScript (Vite) | Typed API contracts, fast dev loop |
| Charts | Recharts | Category breakdown donut, monthly spend trend line |
| Routing | react-router-dom | Protected routes, persistent nav, real URLs |
| Infrastructure | AWS SAM (CloudFormation) | Everything reproducible from `template.yaml`, no manual console setup |
| CI | GitHub Actions | Runs `sam build` on every push/PR |

## Features

- **JWT-authenticated single-user login**
- **Overview screen** — last 30 days spend, 30-day trend vs. prior period, anomaly count, fixed vs. flexible spend split, monthly spend trend chart, category breakdown donut
- **Trends and Insights screen** — month-by-month table with deltas, and a three-section insights panel (anomalies, subscription price creep, rising category trends)
- **Drill-down** — click a category slice or a subscription to see the real underlying transactions, powered by a dedicated `/transactions` endpoint using the `category-index` GSI

## API Reference

All endpoints except `/login` require `Authorization: Bearer <token>`.

| Method | Path | Description |
|---|---|---|
| `POST` | `/login` | Exchanges username/password for a JWT (24h expiry) |
| `POST` | `/ingest` | Accepts a JSON array of transactions, archives raw batch to S3, writes parsed records to DynamoDB |
| `GET` | `/summary` | Returns last-30-days/prior-30-days totals, month-by-month breakdown, category breakdown, fixed/flexible split |
| `GET` | `/insights` | Runs anomaly detection (numpy C++ path) and subscription/trend detection (JSON C++ path), and returns one combined payload |
| `GET` | `/transactions?category=X` or `?merchant=X` | Returns individual transaction records filtered by category or merchant (exactly one required) |

## Data Model

**DynamoDB table: `Transactions`**

| Field | Type | Notes |
|---|---|---|
| `id` | Number | Primary key |
| `title` | String | |
| `amount` | Number | |
| `date` | String | ISO format `YYYY-MM-DD` |
| `merchant` | String | |
| `category` | String | Also the `category-index` GSI partition key |
| `elasticity` | String | `"elastic"` or `"inelastic"` |
| `isAnomaly` | Bool | Ground-truth flag from the synthetic generator (used for testing detection accuracy, not read by the app itself) |
| `isRecurring` | Bool | |
| `rawBatchS3Key` | String | Pointer back to the raw S3 batch file |

**GSI:** `category-index` — partition key `category`, sort key `date` — powers fast category queries in both `/transactions` and drill-down.

## Performance: anomaly detection, JSON vs. numpy

The anomaly detector went through three implementations before landing on the current one — kept here because the dead ends were as informative as the fix:

1. **JSON string in/out** (the original interface, still used by the subscription/trend detectors). Profiling with `std::chrono` showed `nlohmann::json::parse()` building an in-memory DOM tree accounted for ~83% of total runtime — the actual median/MAD computation was only ~4%. Net result: this path was measurably *slower* than an equivalent pure-Python implementation, not faster.
2. **Native Python dicts via pybind11** (`py::dict`, no JSON). This removed the JSON DOM-parsing cost, but reintroduced a version of the same problem: ~2.5 million individual Python C-API calls (5 fields × 500K rows) reproduced roughly the same overhead in a different shape. Still not faster than pure Python.
3. **numpy buffers** (current). Amounts and category codes cross the Python↔C++ boundary once, as contiguous arrays; the per-row loop runs entirely in C++ with raw pointer access, touching zero Python objects per row. This is the version actually deployed.

**Benchmarked speedup (numpy vs. pure Python, correctness-verified against a reference implementation):**

| N (transactions) | Speedup |
|---|---|
| 10,000 | ~4.5x |
| 100,000 | ~5.0x |
| 1,000,000 | ~7.1x |

The speedup grows with data volume because the one-time array-construction cost is fixed regardless of N, while the actual O(n log n) compute — the part C++ is genuinely faster at — grows with N. At this MVP's real data volumes (a few hundred transactions), the difference is imperceptible to a user; the benchmark is meant to demonstrate scaling behavior, not to claim a UX improvement at current scale.

Reproduce this yourself:
```bash
cd backend/cpp-insights
python3 compare_anomaly_detectors.py --sizes 1000 10000 100000 1000000
```
(requires both `insights_module` and `insights_numpy_module` built — see Getting Started below)

## Getting Started

### Prerequisites

- AWS account + AWS CLI configured
- AWS SAM CLI
- Docker (for `sam build --use-container` and local API emulation — required, not optional, since `numpy` ships compiled extensions that must be built against Lambda's actual runtime, not your local OS)
- Python 3.14, Node.js 22+, g++ / CMake / pybind11 / numpy (only needed if modifying the C++ modules)

### Backend

```bash
cd backend

# One-time: generate your login credentials
python3 -c "import bcrypt, getpass; p = getpass.getpass(); print(bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode())"
python3 -c "import secrets; print(secrets.token_hex(32))"

# Build and deploy (compiles both insights_module and insights_numpy_module
# inside a Lambda-matching container, per Runtime: python3.14 in template.yaml)
sam build --use-container
sam deploy --parameter-overrides \
  LoginUsername=<your-username> \
  LoginPasswordHash='<hash-from-above>' \
  JwtSecret='<secret-from-above>'
```

Generate and load sample data:
```bash
cd scripts
python3 generate_synthetic_data.py
# then POST each generated file to /ingest with a valid JWT
```

### Frontend

```bash
cd frontend
cp .env.example .env   # set VITE_API_BASE_URL to your deployed API Gateway URL
npm install
npm run dev
```

## Known Limitations

This is an MVP, and a few scope decisions were made deliberately rather than by oversight:

- **Expense-only.** The synthetic data generator produces spending transactions only — there's no income data, so there's no income-vs-expense comparison anywhere in the app.
- **Single-user.** Auth is a single hardcoded username/password pair, no registration or multi-user support.
- **Anomaly detection has a documented small-sample blind spot.** Categories with very few transactions (e.g. a category with only 5 total transactions where 2 are anomalies) can evade detection — when outliers make up a large share of a tiny sample, no statistical method (robust or not) can reliably distinguish them from "normal" without more historical data to establish a baseline. This was found and verified empirically against known ground truth, not discovered after the fact.
- **`id`-only DynamoDB primary key.** Date-range queries (`/summary`'s 30-day window) use a table Scan with a filter expression rather than a fast key query — a deliberate simplicity tradeoff for a single-user MVP at small data volume. The fix at scale would be a GSI on `date`.
- **Only anomaly detection uses the numpy buffer interface.** Subscription-creep and category-trend detection remain on the JSON-string interface, since they're keyed by merchant/date strings rather than shaped as fixed-width numeric arrays — converting them would need a different approach, not just the same fix applied twice.

## Roadmap

Ideas under consideration for after MVP 1:

- Manual transaction entry (a new, simpler write endpoint alongside `/ingest`)
- A toggle between synthetic/demo data and real manually-entered data (likely via a `source` field on each transaction)
- General frontend polish once the app's been used in practice for a while
- Evaluate whether subscription-creep/category-trend detection would benefit from a buffer-based interface (e.g. encoding merchant/category as integer codes, dates as ordinal day counts)

## Project Structure

```
Financial-Dashboard/
├── backend/
│   ├── template.yaml          # AWS SAM infrastructure definition
│   ├── lambdas/
│   │   ├── login/
│   │   ├── ingest/
│   │   ├── summary/
│   │   ├── insights/           # calls both C++ paths, merges into one response
│   │   └── transactions/
│   ├── layers/insights/       # Compiled C++ Lambda Layer (both modules)
│   ├── cpp-insights/          # C++ source (pybind11 modules)
│   │   ├── insights.cpp                     # JSON path — subscriptions, trends
│   │   ├── insights_numpy.cpp               # numpy path — anomaly detection
│   │   ├── transaction.hpp
│   │   ├── compare_anomaly_detectors.py     # on-demand JSON-vs-numpy benchmark CLI
│   │   ├── generate_bench_data.py
│   │   └── pure_python_reference.py         # correctness baseline for the benchmark
│   └── scripts/                # Synthetic data generator
├── frontend/
│   └── src/
│       ├── api/                # Typed API client, types, token store
│       ├── screens/             # Login, Overview, Trends & Insights, drill-down modal
│       └── routes/              # Protected routes, nav layout
└── .github/workflows/          # CI (sam build on push/PR)