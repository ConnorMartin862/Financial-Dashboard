// tokenStore.ts — holds the JWT in memory only, for the lifetime of the
// page. No localStorage/sessionStorage: per the original design decision,
// a page refresh means logging in again, which is an acceptable tradeoff
// for a single-user personal project and avoids ever writing a real
// credential to disk in the browser.

let currentToken: string | null = null;

export function setToken(token: string): void {
  currentToken = token;
}

export function getToken(): string | null {
  return currentToken;
}

export function clearToken(): void {
  currentToken = null;
}

export function isLoggedIn(): boolean {
  return currentToken !== null;
}