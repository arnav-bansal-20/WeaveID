import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { authApi, getStoredToken, setStoredToken, type UserSummary, voiceApi } from "../api/client";

interface AuthContextValue {
  user: UserSummary | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<UserSummary>;
  register: (payload: Record<string, unknown>) => Promise<UserSummary>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  registerVoiceCleanup: (fn: (() => Promise<void>) | null, activeRoom?: string | null) => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(Boolean(getStoredToken()));
  const voiceCleanupRef = useRef<(() => Promise<void>) | null>(null);
  const activeRoomRef = useRef<string | null>(null);

  const registerVoiceCleanup = useCallback((fn: (() => Promise<void>) | null, activeRoom?: string | null) => {
    voiceCleanupRef.current = fn;
    activeRoomRef.current = activeRoom ?? null;
  }, []);

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await authApi.me();
      setUser(me);
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const logout = useCallback(async () => {
    try {
      if (voiceCleanupRef.current) {
        await voiceCleanupRef.current();
      } else if (activeRoomRef.current) {
        await voiceApi.end(activeRoomRef.current).catch(() => undefined);
      }
    } finally {
      activeRoomRef.current = null;
      setStoredToken(null);
      setUser(null);
    }
  }, []);

  useEffect(() => {
    const onUnauthorized = () => {
      if (voiceCleanupRef.current) {
        void voiceCleanupRef.current();
      }
      setUser(null);
    };
    window.addEventListener("weaveid:unauthorized", onUnauthorized);
    return () => window.removeEventListener("weaveid:unauthorized", onUnauthorized);
  }, []);

  const login = async (email: string, password: string): Promise<UserSummary> => {
    const res = await authApi.login({ email, password });
    setStoredToken(res.access_token);
    const verified = await authApi.me();
    setUser(verified);
    return verified;
  };

  const register = async (payload: Record<string, unknown>): Promise<UserSummary> => {
    const res = await authApi.register(payload);
    setStoredToken(res.access_token);
    const verified = await authApi.me();
    setUser(verified);
    return verified;
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshUser, registerVoiceCleanup }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

export function getHomePathForRole(role: string): string {
  if (role === "buyer") return "/buyer";
  if (role === "artisan") return "/seller";
  if (role === "admin") return "/verify";
  return "/";
}
