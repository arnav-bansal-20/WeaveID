import React, { useState } from "react";
import { Eye, EyeOff, Lock, Mail, ShoppingBag, Store, User } from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { LanguageSwitcher } from "../../components/common/LanguageSwitcher";
import { getHomePathForRole, useAuth } from "../../contexts/AuthContext";
import { useLanguage } from "../../contexts/LanguageContext";
import { SUPPORTED_LANGUAGES } from "../../i18n/translations";

export function LoginPage() {
  const { login } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const verified = await login(email.trim(), password);
      navigate(getHomePathForRole(verified.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid email or password");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F7F3EA] flex flex-col justify-center px-4 py-10">
      <div className="mx-auto w-full max-w-md rounded-3xl border border-[#B68B45]/45 bg-[#FFFCF6] p-7 shadow-md">
        <div className="flex items-center justify-between mb-6">
          <Link to="/" className="font-heritage text-3xl font-bold text-[#722F37]">
            WeaveID
          </Link>
          <LanguageSwitcher compact />
        </div>

        <h1 className="font-heritage text-3xl font-bold text-[#26231F]">{t("login")}</h1>
        <p className="mt-1 text-sm text-[#26231F]/75">
          Sign in to access your Buyer Marketplace or Artisan Seller Workspace.
        </p>

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="login-email" className="block text-sm font-semibold text-[#26231F]">
              Email Address
            </label>
            <div className="relative mt-1">
              <Mail className="absolute left-3 top-3 h-4 w-4 text-[#722F37]/70" />
              <input
                id="login-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@example.com"
                className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 py-2.5 pl-10 pr-3 text-sm focus:border-[#722F37] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="login-password" className="block text-sm font-semibold text-[#26231F]">
              Password
            </label>
            <div className="relative mt-1">
              <Lock className="absolute left-3 top-3 h-4 w-4 text-[#722F37]/70" />
              <input
                id="login-password"
                type={showPw ? "text" : "password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 py-2.5 pl-10 pr-10 text-sm focus:border-[#722F37] focus:outline-none"
              />
              <button
                type="button"
                aria-label={showPw ? "Hide password" : "Show password"}
                onClick={() => setShowPw((s) => !s)}
                className="absolute right-3 top-2.5 text-[#722F37] cursor-pointer"
              >
                {showPw ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
              </button>
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full min-h-12 rounded-xl bg-[#722F37] text-base font-semibold text-[#FFFCF6] hover:bg-[#5A2229] disabled:opacity-50 cursor-pointer"
          >
            {submitting ? "Signing in..." : t("login")}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-[#26231F]/80">
          New to WeaveID?{" "}
          <Link to="/register" className="font-semibold text-[#722F37] underline">
            Create a Buyer or Seller account
          </Link>
        </p>
      </div>
    </div>
  );
}

export function RegisterPage() {
  const [params] = useSearchParams();
  const initialRole = params.get("role") === "buyer" ? "buyer" : "artisan";
  const { register } = useAuth();
  const { language, setLanguage, t } = useLanguage();
  const navigate = useNavigate();

  const [role, setRole] = useState<"buyer" | "artisan">(initialRole);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [stateName, setStateName] = useState("");
  const [cityOrVillage, setCityOrVillage] = useState("");
  const [buyerType, setBuyerType] = useState("individual");
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const payload: Record<string, unknown> = {
        email: email.trim(),
        password,
        full_name: fullName.trim(),
        role,
        state: stateName.trim(),
        preferred_language: language,
      };
      if (role === "artisan") {
        payload.village_or_town = cityOrVillage.trim();
      } else {
        payload.city = cityOrVillage.trim();
        payload.buyer_type = buyerType;
      }
      const verified = await register(payload);
      navigate(getHomePathForRole(verified.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F7F3EA] flex flex-col justify-center px-4 py-10">
      <div className="mx-auto w-full max-w-lg rounded-3xl border border-[#B68B45]/45 bg-[#FFFCF6] p-7 shadow-md">
        <div className="flex items-center justify-between mb-5">
          <Link to="/" className="font-heritage text-3xl font-bold text-[#722F37]">
            WeaveID
          </Link>
          <LanguageSwitcher compact />
        </div>

        <h1 className="font-heritage text-3xl font-bold text-[#26231F]">{t("register")}</h1>
        <p className="mt-1 text-sm text-[#26231F]/75">
          Choose how you want to use WeaveID. Your portal opens automatically.
        </p>

        {/* Accessible Role Picker (Seller maps to backend role "artisan") */}
        <div className="mt-5 grid grid-cols-2 gap-3" role="radiogroup" aria-label="Account role">
          <button
            type="button"
            onClick={() => setRole("buyer")}
            className={`flex flex-col items-center gap-1.5 rounded-2xl border-2 p-4 text-sm font-semibold cursor-pointer ${
              role === "buyer"
                ? "border-[#722F37] bg-[#722F37] text-[#FFFCF6]"
                : "border-[#EDE2D4] bg-[#F7F3EA] text-[#26231F]"
            }`}
          >
            <ShoppingBag className="h-6 w-6" />
            <span>Buyer</span>
            <span className="text-[11px] font-normal opacity-85">Shop, verify &amp; order</span>
          </button>

          <button
            type="button"
            onClick={() => setRole("artisan")}
            className={`flex flex-col items-center gap-1.5 rounded-2xl border-2 p-4 text-sm font-semibold cursor-pointer ${
              role === "artisan"
                ? "border-[#722F37] bg-[#722F37] text-[#FFFCF6]"
                : "border-[#EDE2D4] bg-[#F7F3EA] text-[#26231F]"
            }`}
          >
            <Store className="h-6 w-6" />
            <span>Seller / Artisan</span>
            <span className="text-[11px] font-normal opacity-85">Voice listing &amp; direct sales</span>
          </button>
        </div>

        <form onSubmit={onSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="reg-name" className="block text-sm font-semibold text-[#26231F]">
              Full Name
            </label>
            <div className="relative mt-1">
              <User className="absolute left-3 top-3 h-4 w-4 text-[#722F37]/70" />
              <input
                id="reg-name"
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g. Ramesh Meher or Priya Boutique"
                className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 py-2.5 pl-10 pr-3 text-sm focus:border-[#722F37] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="reg-email" className="block text-sm font-semibold text-[#26231F]">
              Email Address
            </label>
            <input
              id="reg-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 px-3.5 py-2.5 text-sm focus:border-[#722F37] focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="reg-pw" className="block text-sm font-semibold text-[#26231F]">
              Password (minimum 8 characters)
            </label>
            <div className="relative mt-1">
              <input
                id="reg-pw"
                type={showPw ? "text" : "password"}
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 8 characters"
                className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 px-3.5 py-2.5 pr-10 text-sm focus:border-[#722F37] focus:outline-none"
              />
              <button
                type="button"
                aria-label={showPw ? "Hide password" : "Show password"}
                onClick={() => setShowPw((s) => !s)}
                className="absolute right-3 top-2.5 text-[#722F37] cursor-pointer"
              >
                {showPw ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label htmlFor="reg-state" className="block text-sm font-semibold text-[#26231F]">
                State / Union Territory
              </label>
              <input
                id="reg-state"
                type="text"
                value={stateName}
                onChange={(e) => setStateName(e.target.value)}
                placeholder="e.g. Odisha, Karnataka"
                className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label htmlFor="reg-place" className="block text-sm font-semibold text-[#26231F]">
                {role === "artisan" ? "Village / Cluster Town" : "City"}
              </label>
              <input
                id="reg-place"
                type="text"
                value={cityOrVillage}
                onChange={(e) => setCityOrVillage(e.target.value)}
                placeholder={role === "artisan" ? "e.g. Bargarh" : "e.g. Bengaluru"}
                className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label htmlFor="reg-lang" className="block text-sm font-semibold text-[#26231F]">
                Preferred Language
              </label>
              <select
                id="reg-lang"
                value={language}
                onChange={(e) => setLanguage(e.target.value as typeof language)}
                className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 px-3 py-2.5 text-sm"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.nativeLabel} ({l.label})
                  </option>
                ))}
              </select>
            </div>

            {role === "buyer" && (
              <div>
                <label htmlFor="reg-btype" className="block text-sm font-semibold text-[#26231F]">
                  Buyer Type
                </label>
                <select
                  id="reg-btype"
                  value={buyerType}
                  onChange={(e) => setBuyerType(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 px-3 py-2.5 text-sm"
                >
                  <option value="individual">Individual Buyer</option>
                  <option value="retailer">Boutique / Retailer</option>
                  <option value="wholesaler">Wholesaler</option>
                </select>
              </div>
            )}
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full min-h-12 rounded-xl bg-[#722F37] text-base font-semibold text-[#FFFCF6] hover:bg-[#5A2229] disabled:opacity-50 cursor-pointer"
          >
            {submitting ? "Creating account..." : `Register as ${role === "buyer" ? "Buyer" : "Seller / Artisan"}`}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-[#26231F]/80">
          Already registered?{" "}
          <Link to="/login" className="font-semibold text-[#722F37] underline">
            {t("login")}
          </Link>
        </p>
      </div>
    </div>
  );
}
