import React, { createContext, useContext, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { AuthTokensResponse, CreatorProfile } from "@shared/index";
import { apiClient, tokenStorage } from "../lib/api";

export type ThemeMode = "light" | "dark";

interface AppContextValue {
  theme: ThemeMode;
  toggleTheme: () => void;
  isAuthenticated: boolean;
  creator: CreatorProfile | null;
  loadingCreator: boolean;
  completeAuth: (tokens: AuthTokensResponse) => Promise<void>;
  refreshCreator: () => Promise<void>;
  signOut: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [theme, setTheme] = useState<ThemeMode>(() => {
    const saved = localStorage.getItem("ca_theme");
    if (saved === "light" || saved === "dark") return saved;
    return "dark";
  });

  const [hasToken, setHasToken] = useState<boolean>(() => Boolean(tokenStorage.getAccessToken()));
  const [creator, setCreator] = useState<CreatorProfile | null>(null);
  const [loadingCreator, setLoadingCreator] = useState<boolean>(() => Boolean(tokenStorage.getAccessToken()));

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("ca_theme", theme);
  }, [theme]);

  const toggleTheme = () => setTheme((prev) => (prev === "dark" ? "light" : "dark"));

  const refreshCreator = async () => {
    if (!tokenStorage.getAccessToken()) {
      setCreator(null);
      setHasToken(false);
      setLoadingCreator(false);
      return;
    }
    setLoadingCreator(true);
    try {
      const profile = await apiClient.getCreator();
      setCreator(profile);
      setHasToken(true);
    } catch {
      tokenStorage.clearTokens();
      setCreator(null);
      setHasToken(false);
    } finally {
      setLoadingCreator(false);
    }
  };

  useEffect(() => {
    void refreshCreator();
  }, []);

  const completeAuth = async (tokens: AuthTokensResponse) => {
    tokenStorage.setTokens(tokens.access_token, tokens.refresh_token);
    setHasToken(true);
    await refreshCreator();
  };

  const signOut = async () => {
    const rt = tokenStorage.getRefreshToken();
    if (rt) {
      try {
        await apiClient.logout(rt);
      } catch {
        // ignore network errors on signout
      }
    }
    tokenStorage.clearTokens();
    setCreator(null);
    setHasToken(false);
    queryClient.clear();
  };

  return (
    <AppContext.Provider
      value={{
        theme,
        toggleTheme,
        isAuthenticated: hasToken && Boolean(creator),
        creator,
        loadingCreator,
        completeAuth,
        refreshCreator,
        signOut,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
