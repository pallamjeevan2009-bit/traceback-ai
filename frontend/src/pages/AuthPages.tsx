import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ShieldCheck, KeyRound, Mail, UserCheck } from "lucide-react";
import { AlertBanner } from "../components/UiPrimitives";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { Organization, UserRole } from "../types";
import { getErrorMessage } from "../utils/errors";

function routeByRole(role: UserRole): string {
  if (role === "admin") return "/admin";
  if (role === "org_manager") return "/organization";
  if (role === "recovery_agent") return "/recovery-agent";
  return "/dashboard";
}

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const user = await login(email, password);
      navigate(routeByRole(user.role));
    } catch (err: unknown) {
      setError(getErrorMessage(err, "Invalid email or password."));
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = (demoEmail: string) => {
    setEmail(demoEmail);
    setPassword("Password123!");
  };

  return (
    <div className="mx-auto max-w-md px-4 py-14">
      <div className="card-surface p-8">
        <div className="text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-navy-900 text-white">
            <ShieldCheck className="h-6 w-6" aria-hidden="true" />
          </div>
          <h1 className="mt-4 text-2xl font-bold text-navy-900">Sign in to TraceBack AI</h1>
          <p className="mt-1 text-sm text-slate-500">Access your reports, AI matches, and recovery tracking</p>
        </div>

        {error && (
          <div className="mt-4">
            <AlertBanner message={error} variant="error" />
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="login-email" className="block text-xs font-semibold text-slate-700">
              Email Address
            </label>
            <input
              id="login-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@university.edu"
              className="input-field mt-1"
            />
          </div>
          <div>
            <label htmlFor="login-password" className="block text-xs font-semibold text-slate-700">
              Password
            </label>
            <input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="input-field mt-1"
            />
          </div>
          <div className="flex justify-end">
            <Link to="/forgot-password" className="text-xs font-medium text-blue-600 hover:underline">
              Forgot password?
            </Link>
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full">
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Seeded Local Accounts (Password123!)</p>
          <div className="mt-2 grid grid-cols-2 gap-1.5">
            <button type="button" onClick={() => fillDemo("student@traceback.ai")} className="rounded-lg bg-white border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-blue-50">
              Regular User
            </button>
            <button type="button" onClick={() => fillDemo("admin@traceback.ai")} className="rounded-lg bg-white border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-blue-50">
              Administrator
            </button>
            <button type="button" onClick={() => fillDemo("org@traceback.ai")} className="rounded-lg bg-white border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-blue-50">
              Org Manager
            </button>
            <button type="button" onClick={() => fillDemo("agent@traceback.ai")} className="rounded-lg bg-white border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-blue-50">
              Recovery Agent
            </button>
          </div>
        </div>

        <p className="mt-5 text-center text-xs text-slate-500">
          Don&apos;t have an account?{" "}
          <Link to="/register" className="font-semibold text-blue-600 hover:underline">
            Register now
          </Link>
        </p>
      </div>
    </div>
  );
}

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    confirm_password: "",
    role: "user",
    organization_id: "",
    organization_name: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.get<Organization[]>("/api/organizations").then((res) => setOrgs(res.data)).catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (form.password !== form.confirm_password) {
      setError("Passwords do not match.");
      return;
    }
    if (form.password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    setLoading(true);
    try {
      const user = await register({
        ...form,
        organization_id: form.organization_id || null,
        organization_name: form.organization_name || null,
      });
      navigate(routeByRole(user.role));
    } catch (err: unknown) {
      setError(getErrorMessage(err, "Registration failed."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-lg px-4 py-12">
      <div className="card-surface p-8">
        <h1 className="text-2xl font-bold text-navy-900">Create Your TraceBack AI Account</h1>
        <p className="mt-1 text-sm text-slate-500">Join the AI-powered lost &amp; found recovery network</p>

        {error && (
          <div className="mt-4">
            <AlertBanner message={error} variant="error" />
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="reg-fullname" className="block text-xs font-semibold text-slate-700">
              Full Name *
            </label>
            <input
              id="reg-fullname"
              type="text"
              required
              autoComplete="name"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="input-field mt-1"
              placeholder="Aarav Sharma"
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-email" className="block text-xs font-semibold text-slate-700">
                Email Address *
              </label>
              <input
                id="reg-email"
                type="email"
                required
                autoComplete="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="input-field mt-1"
                placeholder="aarav@university.edu"
              />
            </div>
            <div>
              <label htmlFor="reg-phone" className="block text-xs font-semibold text-slate-700">
                Phone Number (Optional)
              </label>
              <input
                id="reg-phone"
                type="tel"
                autoComplete="tel"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                className="input-field mt-1"
                placeholder="+1 555 0199"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-role" className="block text-xs font-semibold text-slate-700">
                Account Role *
              </label>
              <select
                id="reg-role"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
                className="input-field mt-1"
              >
                <option value="user">Regular User</option>
                <option value="org_manager">Institution / Org Manager</option>
                <option value="recovery_agent">Recovery Agent</option>
              </select>
            </div>
            <div>
              <label htmlFor="reg-org" className="block text-xs font-semibold text-slate-700">
                Organization (Optional)
              </label>
              <select
                id="reg-org"
                value={form.organization_id}
                onChange={(e) => setForm({ ...form, organization_id: e.target.value })}
                className="input-field mt-1"
              >
                <option value="">None / Personal</option>
                {orgs.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.organization_name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-password" className="block text-xs font-semibold text-slate-700">
                Password *
              </label>
              <input
                id="reg-password"
                type="password"
                required
                minLength={8}
                autoComplete="new-password"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="reg-confirm" className="block text-xs font-semibold text-slate-700">
                Confirm Password *
              </label>
              <input
                id="reg-confirm"
                type="password"
                required
                minLength={8}
                autoComplete="new-password"
                value={form.confirm_password}
                onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
                className="input-field mt-1"
              />
            </div>
          </div>

          <button type="submit" disabled={loading} className="btn-primary w-full">
            {loading ? "Creating Account..." : "Create Account"}
          </button>
        </form>
      </div>
    </div>
  );
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [resetMsg, setResetMsg] = useState<string | null>(null);

  const handleForgot = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/api/auth/forgot-password", { email });
    setSent(true);
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.post<{ message: string }>("/api/auth/reset-password", {
        token,
        new_password: newPassword,
      });
      setResetMsg(res.data.message);
    } catch (err: unknown) {
      setResetMsg(getErrorMessage(err, "Reset failed."));
    }
  };

  return (
    <div className="mx-auto max-w-md px-4 py-14 space-y-6">
      <div className="card-surface p-7">
        <h1 className="flex items-center gap-2 text-navy-900 font-bold text-lg">
          <KeyRound className="h-5 w-5 text-blue-600" aria-hidden="true" />
          Forgot &amp; Reset Password
        </h1>
        <form onSubmit={handleForgot} className="mt-4 space-y-3">
          <label htmlFor="forgot-email" className="block text-xs font-semibold text-slate-700">
            Account Email
          </label>
          <input
            id="forgot-email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Enter your account email"
            className="input-field"
          />
          <button type="submit" className="btn-primary w-full">
            Send Reset Instructions
          </button>
          {sent && (
            <p className="text-xs text-emerald-700 font-medium" role="status">
              If an account exists, a reset token has been dispatched (check server email outbox in dev mode).
            </p>
          )}
        </form>

        <form onSubmit={handleReset} className="mt-6 border-t border-slate-100 pt-5 space-y-3">
          <p className="text-xs font-semibold text-slate-700">Already have a reset token?</p>
          <label htmlFor="reset-token" className="sr-only">
            Reset Token
          </label>
          <input
            id="reset-token"
            type="text"
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Paste reset token"
            className="input-field"
          />
          <label htmlFor="reset-new-password" className="sr-only">
            New Password
          </label>
          <input
            id="reset-new-password"
            type="password"
            required
            minLength={8}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="New password (min 8 chars)"
            className="input-field"
          />
          <button type="submit" className="btn-secondary w-full">
            Reset Password
          </button>
          {resetMsg && (
            <p className="text-xs font-medium text-blue-700" role="status">
              {resetMsg}
            </p>
          )}
        </form>
      </div>
    </div>
  );
}

export function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [phone, setPhone] = useState(user?.phone || "");
  const [verifyToken, setVerifyToken] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.put("/api/auth/me", { full_name: fullName, phone });
    await refreshUser();
    setStatusMsg("Profile updated successfully.");
  };

  const verifyEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/auth/verify-email", { token: verifyToken });
      await refreshUser();
      setStatusMsg("Email verified!");
    } catch (err: unknown) {
      setStatusMsg(getErrorMessage(err, "Invalid verification token."));
    }
  };

  const requestDeletion = async () => {
    const res = await api.post<{ message: string }>("/api/auth/request-deletion");
    await refreshUser();
    setStatusMsg(res.data.message);
  };

  return (
    <div className="mx-auto max-w-2xl px-4 py-10 space-y-6">
      <div className="card-surface p-7">
        <div className="flex items-center gap-2.5">
          <UserCheck className="h-5 w-5 text-blue-600" aria-hidden="true" />
          <h1 className="text-xl font-bold text-navy-900">Profile &amp; Privacy Settings</h1>
        </div>

        {statusMsg && (
          <div className="mt-4">
            <AlertBanner message={statusMsg} variant="info" />
          </div>
        )}

        <form onSubmit={saveProfile} className="mt-5 space-y-4">
          <div>
            <label htmlFor="profile-name" className="block text-xs font-semibold text-slate-700">
              Full Name
            </label>
            <input
              id="profile-name"
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="input-field mt-1"
            />
          </div>
          <div>
            <label htmlFor="profile-email" className="block text-xs font-semibold text-slate-700">
              Email
            </label>
            <input
              id="profile-email"
              type="text"
              disabled
              value={user?.email || ""}
              className="input-field mt-1 bg-slate-100"
            />
          </div>
          <div>
            <label htmlFor="profile-phone" className="block text-xs font-semibold text-slate-700">
              Phone
            </label>
            <input
              id="profile-phone"
              type="text"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="input-field mt-1"
            />
          </div>
          <button type="submit" className="btn-primary">
            Save Changes
          </button>
        </form>

        {!user?.email_verified && (
          <form onSubmit={verifyEmail} className="mt-6 border-t border-slate-100 pt-5 space-y-3">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-700">
              <Mail className="h-4 w-4" aria-hidden="true" />
              Email not verified yet
            </div>
            <div className="flex gap-2">
              <label htmlFor="verify-email-code" className="sr-only">
                Email verification code
              </label>
              <input
                id="verify-email-code"
                type="text"
                value={verifyToken}
                onChange={(e) => setVerifyToken(e.target.value)}
                placeholder="Enter email verification code"
                className="input-field"
              />
              <button type="submit" className="btn-secondary shrink-0">
                Verify
              </button>
            </div>
          </form>
        )}

        <div className="mt-8 border-t border-slate-100 pt-5 flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <p className="text-sm font-semibold text-slate-900">Data Privacy &amp; Account Deletion</p>
            <p className="text-xs text-slate-500">Request removal of your personal information subject to retention checks.</p>
          </div>
          <button
            type="button"
            disabled={user?.deletion_requested}
            onClick={requestDeletion}
            className="btn-secondary text-red-600 hover:bg-red-50 text-xs shrink-0"
          >
            {user?.deletion_requested ? "Deletion Requested" : "Request Deletion"}
          </button>
        </div>
      </div>
    </div>
  );
}
