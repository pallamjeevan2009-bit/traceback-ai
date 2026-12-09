import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import type { NotificationItem, User } from "../types";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  loading: boolean;
  notifications: NotificationItem[];
  unreadCount: number;
  login: (email: string, password: string) => Promise<User>;
  register: (payload: Record<string, unknown>) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  refreshNotifications: () => Promise<void>;
  markNotificationRead: (id: string) => Promise<void>;
  markAllNotificationsRead: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("traceback_token"));
  const [loading, setLoading] = useState(true);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const refreshNotifications = useCallback(async () => {
    if (!localStorage.getItem("traceback_token")) return;
    try {
      const res = await api.get("/api/notifications");
      setNotifications(res.data.items || []);
      setUnreadCount(res.data.unread_count || 0);
    } catch {
      // ignore if unauthenticated
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const saved = localStorage.getItem("traceback_token");
    if (!saved) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.get<User>("/api/auth/me");
      setUser(res.data);
      await refreshNotifications();
    } catch {
      localStorage.removeItem("traceback_token");
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [refreshNotifications]);

  useEffect(() => {
    let active = true;
    const init = async () => {
      await Promise.resolve();
      if (active) {
        await refreshUser();
      }
    };
    void init();
    return () => {
      active = false;
    };
  }, [refreshUser]);

  // Real-time WebSocket notifications (with automatic polling fallback for serverless hosts)
  useEffect(() => {
    if (!token || !user) return;
    let ws: WebSocket | null = null;
    const isLocal = ["localhost", "127.0.0.1"].includes(window.location.hostname);

    if (isLocal) {
      const protocol = window.location.protocol === "https:" ? "wss" : "ws";
      const host = window.location.host;
      ws = new WebSocket(`${protocol}://${host}/ws/notifications?token=${encodeURIComponent(token)}`);
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.event === "notification" && msg.data) {
            setNotifications((prev) => [msg.data, ...prev]);
            setUnreadCount((c) => c + 1);
          }
        } catch {
          // ignore malformed frames
        }
      };
    }

    const pollTimer = window.setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send("ping");
      } else {
        refreshNotifications();
      }
    }, 15000);

    return () => {
      window.clearInterval(pollTimer);
      if (ws) ws.close();
    };
  }, [token, user, refreshNotifications]);

  const login = async (email: string, password: string): Promise<User> => {
    const res = await api.post("/api/auth/login", { email, password });
    const { access_token, user: userData } = res.data;
    localStorage.setItem("traceback_token", access_token);
    setToken(access_token);
    setUser(userData);
    await refreshNotifications();
    return userData;
  };

  const register = async (payload: Record<string, unknown>): Promise<User> => {
    const res = await api.post("/api/auth/register", payload);
    const { access_token, user: userData } = res.data;
    localStorage.setItem("traceback_token", access_token);
    setToken(access_token);
    setUser(userData);
    await refreshNotifications();
    return userData;
  };

  const logout = async () => {
    try {
      await api.post("/api/auth/logout");
    } catch {
      // proceed with client logout
    }
    localStorage.removeItem("traceback_token");
    setToken(null);
    setUser(null);
    setNotifications([]);
    setUnreadCount(0);
  };

  const markNotificationRead = async (id: string) => {
    await api.put(`/api/notifications/${id}/read`);
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    setUnreadCount((c) => Math.max(0, c - 1));
  };

  const markAllNotificationsRead = async () => {
    await api.put("/api/notifications/read-all");
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnreadCount(0);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        notifications,
        unreadCount,
        login,
        register,
        logout,
        refreshUser,
        refreshNotifications,
        markNotificationRead,
        markAllNotificationsRead,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
