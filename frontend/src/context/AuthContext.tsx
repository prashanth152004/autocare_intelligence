"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { apiFetch, getToken, setToken } from "@/lib/api";

export interface AuthUser {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: "admin" | "dealer_manager" | "service_engineer" | "analyst";
  dealer_id: string | null;
}

interface GlobalFilters {
  model: string;
  dealerId: string;
  dateRange: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  filters: GlobalFilters;
  setFilters: React.Dispatch<React.SetStateAction<GlobalFilters>>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState<GlobalFilters>({
    model: "all",
    dealerId: "all",
    dateRange: "all",
  });
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    const token = getToken();
    const cached = typeof window !== "undefined" ? localStorage.getItem("autocare_user") : null;
    if (!token) {
      setLoading(false);
      if (pathname !== "/login") router.replace("/login");
      return;
    }
    if (cached) {
      try {
        setUser(JSON.parse(cached));
      } catch {}
    }
    apiFetch<AuthUser>("/api/auth/me")
      .then((u) => {
        setUser(u);
        localStorage.setItem("autocare_user", JSON.stringify(u));
      })
      .catch(() => {
        setToken(null);
        localStorage.removeItem("autocare_user");
        if (pathname !== "/login") router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [pathname, router]);

  const login = async (username: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: AuthUser }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    setToken(res.access_token);
    localStorage.setItem("autocare_user", JSON.stringify(res.user));
    setUser(res.user);
    router.push("/");
  };

  const logout = () => {
    setToken(null);
    localStorage.removeItem("autocare_user");
    setUser(null);
    router.push("/login");
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, filters, setFilters }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
