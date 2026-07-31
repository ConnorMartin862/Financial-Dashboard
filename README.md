# Personal Finance Dashboard

A cloud-native personal finance dashboard with statistical spending insights, built on AWS serverless infrastructure with a Python + C++ backend and a React + TypeScript frontend.

Built as a portfolio project to demonstrate applied cloud architecture (AWS Lambda, API Gateway, DynamoDB, S3, Lambda Layers), a real cross-language integration (Python calling a compiled C++ module via pybind11), and full-stack development with infrastructure-as-code throughout.

## Overview

The dashboard ingests transaction data, stores it in DynamoDB, and surfaces three kinds of insight via a custom C++ analysis module:

- **Anomaly detection** — flags transactions that are statistical outliers within their category (median + MAD, not mean/stddev — see [Known Limitations](#known-limitations) for why)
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
    Insights --> Layer[C++ Insights Layer<br/>pybind11 + analyze]
```

All backend infrastructure is defined in `backend/template.yaml` (AWS SAM) — nothing is provisioned by hand through the console.

## Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Backend compute | Python 3.14 (AWS Lambda) | Serverless, scales to zero, no idle cost |
| Analysis engine | C++ via pybind11, packaged as a Lambda Layer | Statistical computation with real performance, callable directly from Python with no subprocess overhead |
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
| `GET` | `/insights` | Runs the C++ `analyze()` function — anomalies, subscription creep, category trends |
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

## Getting Started

### Prerequisites

- AWS account + AWS CLI configured
- AWS SAM CLI
- Docker (for `sam build --use-container` and local API emulation)
- Python 3.14, Node.js 22+, g++ / CMake / pybind11 (only needed if modifying the C++ module)

### Backend

```bash
cd backend

# One-time: generate your login credentials
python3 -c "import bcrypt, getpass; p = getpass.getpass(); print(bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode())"
python3 -c "import secrets; print(secrets.token_hex(32))"

# Build and deploy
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

## Roadmap

Ideas under consideration for after MVP 1:

- Manual transaction entry (a new, simpler write endpoint alongside `/ingest`)
- A toggle between synthetic/demo data and real manually-entered data (likely via a `source` field on each transaction)
- General frontend polish once the app's been used in practice for a while

## Project Structure

```
Financial-Dashboard/
├── backend/
│   ├── template.yaml          # AWS SAM infrastructure definition
│   ├── lambdas/
│   │   ├── login/
│   │   ├── ingest/
│   │   ├── summary/
│   │   ├── insights/
│   │   └── transactions/
│   ├── layers/insights/       # Compiled C++ Lambda Layer
│   ├── cpp-insights/          # C++ source (pybind11 module)
│   └── scripts/                # Synthetic data generator
├── frontend/
│   └── src/
│       ├── api/                # Typed API client, types, token store
│       ├── screens/             # Login, Overview, Trends & Insights, drill-down modal
│       └── routes/              # Protected routes, nav layout
└── .github/workflows/          # CI (sam build on push/PR)
```
