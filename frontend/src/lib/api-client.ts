import { readStoredRefreshToken, useAuthStore } from "@/stores/auth-store";
import type { ApiErrorEnvelope, ApiSuccessResponse, TokenPair } from "@/types/erp";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000/api/v1";

export class ApiClientError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let refreshPromise: Promise<string | null> | null = null;

export async function refreshAccessToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;
  refreshPromise = (async () => {
    const state = useAuthStore.getState();
    const token = state.refreshToken ?? readStoredRefreshToken();
    try {
      const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify(token ? { refresh_token: token } : {}),
      });
      if (!res.ok) {
        useAuthStore.getState().clearSession();
        return null;
      }
      const json = (await res.json()) as ApiSuccessResponse<TokenPair>;
      useAuthStore
        .getState()
        .setAccessToken(json.data.access_token, json.data.refresh_token);
      return json.data.access_token;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();
  return refreshPromise;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  skipAuth?: boolean;
  retryOnAuthError?: boolean;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const {
    method = "GET",
    body,
    headers = {},
    skipAuth = false,
    retryOnAuthError = true,
  } = options;

  const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
  const reqHeaders: Record<string, string> = {
    ...headers,
  };
  if (body !== undefined && !(body instanceof FormData)) {
    reqHeaders["Content-Type"] = "application/json";
  }

  const accessToken = useAuthStore.getState().accessToken;
  if (!skipAuth && accessToken) {
    reqHeaders.Authorization = `Bearer ${accessToken}`;
  }

  const res = await fetch(url, {
    method,
    headers: reqHeaders,
    credentials: "include",
    body:
      body === undefined
        ? undefined
        : body instanceof FormData
          ? body
          : JSON.stringify(body),
  });

  if (res.status === 401 && !skipAuth && retryOnAuthError) {
    const newAccess = await refreshAccessToken();
    if (newAccess) {
      return apiRequest<T>(path, { ...options, retryOnAuthError: false });
    }
  }

  if (!res.ok) {
    let errorCode = "REQUEST_FAILED";
    let errorMessage = `Request failed (${res.status})`;
    let errorDetails: unknown = undefined;
    try {
      const parsed = (await res.json()) as ApiErrorEnvelope;
      if (parsed?.error) {
        errorCode = parsed.error.code ?? errorCode;
        errorMessage = parsed.error.message ?? errorMessage;
        errorDetails = parsed.error.details;
      }
    } catch {
      // Non-JSON response fallback
    }
    throw new ApiClientError(res.status, errorCode, errorMessage, errorDetails);
  }

  const json = (await res.json()) as ApiSuccessResponse<T>;
  return json.data;
}

export async function apiDownloadBlob(path: string): Promise<Blob> {
  const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
  const accessToken = useAuthStore.getState().accessToken;
  const res = await fetch(url, {
    method: "GET",
    credentials: "include",
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
  });
  if (res.status === 401) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      const retry = await fetch(url, {
        method: "GET",
        credentials: "include",
        headers: { Authorization: `Bearer ${refreshed}` },
      });
      if (!retry.ok) {
        throw new ApiClientError(retry.status, "DOWNLOAD_FAILED", "Failed to download export.");
      }
      return retry.blob();
    }
  }
  if (!res.ok) {
    throw new ApiClientError(res.status, "DOWNLOAD_FAILED", "Failed to download export.");
  }
  return res.blob();
}
