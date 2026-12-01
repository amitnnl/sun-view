"use client";

import { create } from "zustand";
import type { AuthMe } from "@/types/erp";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: AuthMe | null;
  activePropertyId: number;
  activeBranchId: number;
  hydrated: boolean;
  setSession: (payload: {
    accessToken: string;
    refreshToken?: string | null;
    user: AuthMe;
  }) => void;
  setAccessToken: (accessToken: string, refreshToken?: string | null) => void;
  setUser: (user: AuthMe | null) => void;
  setPropertyContext: (propertyId: number, branchId?: number) => void;
  clearSession: () => void;
  markHydrated: () => void;
}

const REFRESH_STORAGE_KEY = "sunview_refresh_token";
const ACCESS_STORAGE_KEY = "sunview_access_token";
const USER_STORAGE_KEY = "sunview_user_snapshot";
const CONTEXT_STORAGE_KEY = "sunview_property_ctx";

export function readStoredRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem(REFRESH_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function readStoredAccessSession(): {
  accessToken: string | null;
  refreshToken: string | null;
  user: AuthMe | null;
} {
  if (typeof window === "undefined") {
    return { accessToken: null, refreshToken: null, user: null };
  }
  try {
    const accessToken = window.sessionStorage.getItem(ACCESS_STORAGE_KEY);
    const refreshToken = window.sessionStorage.getItem(REFRESH_STORAGE_KEY);
    const rawUser = window.sessionStorage.getItem(USER_STORAGE_KEY);
    const user = rawUser ? (JSON.parse(rawUser) as AuthMe) : null;
    return { accessToken, refreshToken, user };
  } catch {
    return { accessToken: null, refreshToken: null, user: null };
  }
}

export function readStoredPropertyContext(): { propertyId: number; branchId: number } {
  if (typeof window === "undefined") return { propertyId: 1, branchId: 1 };
  try {
    const raw = window.sessionStorage.getItem(CONTEXT_STORAGE_KEY);
    if (!raw) return { propertyId: 1, branchId: 1 };
    const parsed = JSON.parse(raw) as { propertyId?: number; branchId?: number };
    return {
      propertyId: parsed.propertyId ?? 1,
      branchId: parsed.branchId ?? 1,
    };
  } catch {
    return { propertyId: 1, branchId: 1 };
  }
}

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  refreshToken: null,
  user: null,
  activePropertyId: 1,
  activeBranchId: 1,
  hydrated: false,

  setSession: ({ accessToken, refreshToken, user }) => {
    if (typeof window !== "undefined") {
      try {
        window.sessionStorage.setItem(ACCESS_STORAGE_KEY, accessToken);
        window.sessionStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
        if (refreshToken) window.sessionStorage.setItem(REFRESH_STORAGE_KEY, refreshToken);
      } catch {
        // Ignore sessionStorage restrictions
      }
    }
    const storedCtx = readStoredPropertyContext();
    set((state) => ({
      accessToken,
      refreshToken: refreshToken ?? state.refreshToken ?? readStoredRefreshToken(),
      user,
      activePropertyId: user.default_property_id ?? storedCtx.propertyId,
      activeBranchId: user.default_branch_id ?? storedCtx.branchId,
      hydrated: true,
    }));
  },

  setAccessToken: (accessToken, refreshToken) => {
    if (typeof window !== "undefined") {
      try {
        window.sessionStorage.setItem(ACCESS_STORAGE_KEY, accessToken);
        if (refreshToken) {
          window.sessionStorage.setItem(REFRESH_STORAGE_KEY, refreshToken);
        }
      } catch {
        // Ignore sessionStorage restrictions
      }
    }
    set((state) => ({
      accessToken,
      refreshToken: refreshToken ?? state.refreshToken,
    }));
  },

  setUser: (user) => {
    if (typeof window !== "undefined") {
      try {
        if (user) {
          window.sessionStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
        } else {
          window.sessionStorage.removeItem(USER_STORAGE_KEY);
        }
      } catch {
        // Ignore sessionStorage restrictions
      }
    }
    set({ user });
  },

  setPropertyContext: (propertyId, branchId) => {
    set((state) => {
      const nextBranchId = branchId ?? state.activeBranchId;
      if (typeof window !== "undefined") {
        try {
          window.sessionStorage.setItem(
            CONTEXT_STORAGE_KEY,
            JSON.stringify({ propertyId, branchId: nextBranchId }),
          );
        } catch {
          // Ignore sessionStorage restrictions
        }
      }
      return { activePropertyId: propertyId, activeBranchId: nextBranchId };
    });
  },

  clearSession: () => {
    if (typeof window !== "undefined") {
      try {
        window.sessionStorage.removeItem(ACCESS_STORAGE_KEY);
        window.sessionStorage.removeItem(USER_STORAGE_KEY);
        window.sessionStorage.removeItem(REFRESH_STORAGE_KEY);
      } catch {
        // Ignore
      }
    }
    set({
      accessToken: null,
      refreshToken: null,
      user: null,
      hydrated: true,
    });
  },

  markHydrated: () => set({ hydrated: true }),
}));
