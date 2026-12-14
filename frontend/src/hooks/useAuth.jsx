import React, { createContext, useContext, useEffect, useState } from 'react';
import { authApi } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem('askdocs_user');
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => localStorage.getItem('askdocs_token'));
  const [loading, setLoading] = useState(Boolean(localStorage.getItem('askdocs_token')));

  useEffect(() => {
    let active = true;
    async function verifySession() {
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const res = await authApi.me();
        if (active) {
          setUser(res.data);
          localStorage.setItem('askdocs_user', JSON.stringify(res.data));
        }
      } catch {
        if (active) {
          localStorage.removeItem('askdocs_token');
          localStorage.removeItem('askdocs_user');
          setToken(null);
          setUser(null);
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    verifySession();
    return () => {
      active = false;
    };
  }, [token]);

  const saveSession = (authData) => {
    localStorage.setItem('askdocs_token', authData.access_token);
    localStorage.setItem('askdocs_user', JSON.stringify(authData.user));
    setToken(authData.access_token);
    setUser(authData.user);
  };

  const login = async (email, password) => {
    const res = await authApi.login({ email, password });
    saveSession(res.data);
    return res.data;
  };

  const register = async (fullName, email, password) => {
    const res = await authApi.register({ full_name: fullName, email, password });
    saveSession(res.data);
    return res.data;
  };

  const updateProfile = async (updates) => {
    const res = await authApi.updateProfile(updates);
    setUser(res.data);
    localStorage.setItem('askdocs_user', JSON.stringify(res.data));
    return res.data;
  };

  const logout = () => {
    localStorage.removeItem('askdocs_token');
    localStorage.removeItem('askdocs_user');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        isAuthenticated: Boolean(token && user),
        login,
        register,
        updateProfile,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider');
  }
  return ctx;
}
