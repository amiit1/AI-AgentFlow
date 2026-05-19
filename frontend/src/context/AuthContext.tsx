"use client";

import React, { createContext, useContext, useState } from "react";

interface MockUser {
  uid: string;
  email: string;
}

interface AuthContextType {
  user: MockUser | null;
  loading: boolean;
  token: string | null;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  loading: false,
  token: null,
});

export const AuthProvider = ({ children }: { children: React.ReactNode }) => {
  // Hardcoded user for internal testing
  const [user] = useState<MockUser>({
    uid: "test-patient-123",
    email: "test.patient@mediflow-internal.test",
  });
  const [token] = useState<string>("mock-internal-testing-token");
  const [loading] = useState(false);

  return (
    <AuthContext.Provider value={{ user, loading, token }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
