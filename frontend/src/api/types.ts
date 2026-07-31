// types.ts — TypeScript interfaces matching the real, verified JSON shapes
// returned by the backend. These match exactly what we confirmed live
// against deployed AWS (see the curl tests from Weeks 2-3), not a guess
// at what the API "should" return.

export interface LoginResponse {
  token: string;
}

// --- /summary ---

export interface PeriodTotal {
  total: number;
  count: number;
}

export interface MonthSummary {
  month: string; // "YYYY-MM"
  total: number;
  count: number;
  deltaFromPrior: number | null; // null for the first month, no prior to compare
}

export interface CategoryTotal {
  category: string;
  total: number;
}

export interface ElasticityBreakdown {
  fixed: number;
  flexible: number;
}

export interface SummaryResponse {
  last30Days: PeriodTotal;
  prior30Days: PeriodTotal;
  percentChange: number | null; // null if prior30Days.total was 0
  monthly: MonthSummary[];
  categoryBreakdown: CategoryTotal[];
  elasticityBreakdown: ElasticityBreakdown;
}

// --- /insights ---

export interface Anomaly {
  transactionId: number;
  category: string;
  merchant: string;
  amount: number;
  date: string; // "YYYY-MM-DD"
  categoryMedian: number;
  categoryMad: number;
}

export interface SubscriptionCreep {
  merchant: string;
  category: string;
  firstAmount: number;
  firstDate: string;
  latestAmount: number;
  latestDate: string;
}

export type Actionability = "actionable" | "informational";

export interface CategoryTrend {
  category: string;
  actionability: Actionability;
}

export interface InsightsResponse {
  anomalies: Anomaly[];
  anomalyCount: number;
  subscriptions: SubscriptionCreep[];
  subscriptionCount: number;
  trends: CategoryTrend[];
  trendCount: number;
}

// --- /transactions ---

export interface Transaction {
  id: number;
  title: string;
  amount: number;
  date: string;
  merchant: string;
  category: string;
  elasticity: "elastic" | "inelastic";
  isAnomaly: boolean;
  isRecurring: boolean;
  rawBatchS3Key: string;
}

export interface TransactionsResponse {
  transactions: Transaction[];
  count: number;
}

// --- shared error shape ---
// The backend's _response() helper always returns { "error": "..." } on
// non-2xx responses (see login/ingest/summary/insights app.py files).

export interface ApiErrorBody {
  error: string;
}