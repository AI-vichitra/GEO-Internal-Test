"use client";

import React, { createContext, useContext, useState, useEffect, useCallback, useMemo, ReactNode } from "react";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "https://api.optimiseurbrand.tech";

// ─── Types ────────────────────────────────────────────────────────────────────

interface SubscriptionStatus {
  is_active: boolean;
  subscription_plan: string | null;
  subscription_status: string | null;
  subscription_start: string | null;
  subscription_end: string | null;
  billing_cycle: string | null;
}

const DEFAULT_SUBSCRIPTION: SubscriptionStatus = {
  is_active: false,
  subscription_plan: null,
  subscription_status: null,
  subscription_start: null,
  subscription_end: null,
  billing_cycle: null,
};

type AdminStatus = "unknown" | "disabled" | "user" | "admin";

interface AuthContextType {
  adminStatus: AdminStatus;
  isAuthenticated: boolean;
  isAdmin: boolean;
  userId: string | null;
  email: string | null;
  token: string | null;
  subscription: SubscriptionStatus;
  isLoading: boolean;
  login: (token: string, userId: string, email: string, subscription?: SubscriptionStatus, role?: string) => void;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

// ─── Context ──────────────────────────────────────────────────────────────────

const AuthContext = createContext<AuthContextType | undefined>(undefined);

// ─── Provider ─────────────────────────────────────────────────────────────────

export function AuthProvider({ children }: { children: ReactNode }) {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [userId, setUserId] = useState<string | null>(null);
  const [email, setEmail] = useState<string | null>(null);
  const [adminStatus, setAdminStatus] = useState<AdminStatus>("unknown");
  const [token, setToken] = useState<string | null>(null);
  const [subscription, setSubscription] = useState<SubscriptionStatus>(DEFAULT_SUBSCRIPTION);
  const [isLoading, setIsLoading] = useState(true);

  const logout = useCallback(() => {
    localStorage.removeItem("token");
    localStorage.removeItem("userId");
    localStorage.removeItem("userEmail");

    try {
      document.cookie = `token=; Max-Age=0; path=/`;
    } catch (e) { }

    setAdminStatus("unknown");
    setToken(null);
    setUserId(null);
    setEmail(null);
    setSubscription(DEFAULT_SUBSCRIPTION);
    setIsAuthenticated(false);
  }, []);

  const fetchUserProfile = useCallback(async (storedToken: string) => {
    try {
      const headers = { Authorization: `Bearer ${storedToken}` };
      const [meRes, subRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/auth/me`, { headers }),
        fetch(`${API_BASE_URL}/api/payments/subscription-status`, { headers }),
      ]);

      if (localStorage.getItem("token") !== storedToken) return;
      if (meRes.status === 401 || meRes.status === 403) return logout();
      if (!meRes.ok) throw new Error("Token invalid or expired");

      const profile = await meRes.json();
      const subData = subRes.ok ? await subRes.json() : null;
      const subscriptionData: SubscriptionStatus =
        subData?.subscription ?? DEFAULT_SUBSCRIPTION;

      if (localStorage.getItem("token") !== storedToken) return;
      const role = profile.user?.role;
      setAdminStatus(role === "admin" || role === "user" ? role : "disabled");
      setSubscription(subscriptionData);
    } catch (err) {
      console.error("Auth profile fetch failed:", err);
      // Don't force logout here — token may still be valid for other purposes
      setSubscription(DEFAULT_SUBSCRIPTION);
    }
  }, [logout]);

  // ── Load auth state from localStorage on mount ────────────────────────────
  useEffect(() => {
    const storedToken = localStorage.getItem("token");
    const storedUserId = localStorage.getItem("userId");
    const storedEmail = localStorage.getItem("userEmail");

    if (storedToken && storedUserId) {
      setToken(storedToken);
      setUserId(storedUserId);
      setEmail(storedEmail);
      setIsAuthenticated(true);

      // Fetch latest subscription from the server (source of truth)
      fetchUserProfile(storedToken).finally(() => setIsLoading(false));
    } else {
      setIsLoading(false);
    }
  }, [fetchUserProfile]);

  // ── login: called right after successful auth response ────────────────────
  const login = useCallback((
    newToken: string,
    newUserId: string,
    newEmail: string,
    newSubscription: SubscriptionStatus = DEFAULT_SUBSCRIPTION,
    role = "user"
  ) => {
    localStorage.setItem("token", newToken);
    localStorage.setItem("userId", newUserId);
    localStorage.setItem("userEmail", newEmail);

    try {
      document.cookie = `token=${newToken}; path=/`;
    } catch (e) {
      // ignore in non-browser environments
    }

    setAdminStatus(role === "admin" ? "admin" : "user");
    setToken(newToken);
    setUserId(newUserId);
    setEmail(newEmail);
    setSubscription(newSubscription);
    setIsAuthenticated(true);
  }, []);

  // ── refreshUser: called by pricing page after payment to force-sync state ──
  const refreshUser = useCallback(async () => {
    const storedToken = localStorage.getItem("token");
    if (!storedToken) return;
    await fetchUserProfile(storedToken);
  }, [fetchUserProfile]);

  const value = useMemo(
    () => ({
      isAuthenticated,
      adminStatus,
      isAdmin: adminStatus === "admin",
      userId,
      email,
      token,
      subscription,
      isLoading,
      login,
      logout,
      refreshUser,
    }),
    [isAuthenticated, adminStatus, userId, email, token, subscription, isLoading, login, logout, refreshUser]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

// ─── Hook ─────────────────────────────────────────────────────────────────────

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
