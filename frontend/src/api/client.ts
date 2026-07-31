// client.ts — typed fetch wrapper. Every function here returns a real
// TypeScript type matching the backend's actual verified response shape,
// and automatically attaches the JWT to authenticated requests.

import type {
  LoginResponse,
  SummaryResponse,
  InsightsResponse,
  TransactionsResponse,
  ApiErrorBody,
} from "./types";
import { getToken } from "./tokenstore";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL as string;

if (!API_BASE_URL) {
  // Fails loudly at startup rather than silently sending requests to
  // "undefined/login" if the .env file is missing or misnamed.
  throw new Error(
    "VITE_API_BASE_URL is not set. Copy .env.example to .env and set it."
  );
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

interface RequestOptions {
  method?: "GET" | "POST";
  body?: unknown;
  requireAuth?: boolean;
}

async function request<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const { method = "GET", body, requireAuth = true } = options;

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };

  if (requireAuth) {
    const token = getToken();
    if (!token) {
      throw new ApiError(401, "Not logged in — no token available");
    }
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  const responseBody = await response.json();

  if (!response.ok) {
    const errorBody = responseBody as ApiErrorBody;
    throw new ApiError(
      response.status,
      errorBody.error || `Request failed with status ${response.status}`
    );
  }

  return responseBody as T;
}

// --- Endpoint functions ---

export function login(
  username: string,
  password: string
): Promise<LoginResponse> {
  return request<LoginResponse>("/login", {
    method: "POST",
    body: { username, password },
    requireAuth: false, // logging in is how you GET a token, can't require one yet
  });
}

export function getSummary(): Promise<SummaryResponse> {
  return request<SummaryResponse>("/summary");
}

export function getInsights(): Promise<InsightsResponse> {
  return request<InsightsResponse>("/insights");
}

export function getTransactionsByCategory(
  category: string
): Promise<TransactionsResponse> {
  return request<TransactionsResponse>(
    `/transactions?category=${encodeURIComponent(category)}`
  );
}

export function getTransactionsByMerchant(
  merchant: string
): Promise<TransactionsResponse> {
  return request<TransactionsResponse>(
    `/transactions?merchant=${encodeURIComponent(merchant)}`
  );
}