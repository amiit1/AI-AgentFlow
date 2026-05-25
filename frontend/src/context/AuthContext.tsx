"use client";

import React, { createContext, useContext, useState, useEffect } from "react";
import { AppUser, getMe, login, register } from "@/lib/api-client";

interface AuthContextType {
  user: AppUser | null;
  loading: boolean;
  token: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  loading: true,
  token: null,
  signIn: async () => {},
  signUp: async () => {},
  signOut: async () => {},
});

export const AuthProvider = ({ children }: { children: React.ReactNode }) => {
  const [user, setUser] = useState<AppUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function restoreSession() {
      const savedToken = localStorage.getItem("mediflow_token");
      if (!savedToken) {
        setLoading(false);
        return;
      }
      try {
        const currentUser = await getMe(savedToken);
        setToken(savedToken);
        setUser(currentUser);
      } catch {
        localStorage.removeItem("mediflow_token");
        setToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    }

    restoreSession();
  }, []);

  const persistSession = (accessToken: string, nextUser: AppUser) => {
    localStorage.setItem("mediflow_token", accessToken);
    setToken(accessToken);
    setUser(nextUser);
  };

  const signIn = async (email: string, password: string) => {
    const response = await login(email, password);
    persistSession(response.access_token, response.user);
  };

  const signUp = async (email: string, password: string) => {
    const response = await register(email, password);
    persistSession(response.access_token, response.user);
  };

  const signOut = async () => {
    localStorage.removeItem("mediflow_token");
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, token, signIn, signUp, signOut }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
