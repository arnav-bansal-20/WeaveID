import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  LogOut,
  Mic,
  PackageCheck,
  Search,
  ShieldCheck,
  ShoppingCart,
  Sparkles,
  User,
} from "lucide-react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { notificationsApi } from "../api/client";
import { LanguageSwitcher } from "../components/common/LanguageSwitcher";
import { useAuth } from "../contexts/AuthContext";
import { useCart } from "../contexts/CartContext";
import { useLanguage } from "../contexts/LanguageContext";

export function BuyerLayout() {
  const { user, logout } = useAuth();
  const { totalCount } = useCart();
  const { t } = useLanguage();
  const navigate = useNavigate();
  const [searchTerm, setSearchTerm] = useState("");
  const [showNotifs, setShowNotifs] = useState(false);

  const { data: notifs = [], refetch: refetchNotifs } = useQuery({
    queryKey: ["buyer-notifications"],
    queryFn: notificationsApi.list,
    enabled: Boolean(user),
  });
  const unreadCount = notifs.filter((n) => !n.is_read).length;

  const onSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchTerm.trim();
    navigate(q ? `/buyer/catalogue?q=${encodeURIComponent(q)}` : "/buyer/catalogue");
  };

  return (
    <div className="min-h-screen overflow-x-hidden bg-[#F7F3EA] text-[#26231F] flex flex-col">
      <header className="weave-border-top sticky top-0 z-30 border-b border-[#EDE2D4] bg-[#FFFCF6]/95 backdrop-blur-xs">
        <div className="mx-auto max-w-7xl px-4 py-3 sm:px-6 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Link to="/buyer" className="flex items-center gap-2.5 shrink-0">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-[#722F37] font-heritage text-lg font-bold text-[#F7F3EA]">
                W
              </span>
              <div>
                <span className="font-heritage text-2xl font-bold text-[#722F37]">WeaveID</span>
                <span className="block text-[10px] font-semibold uppercase tracking-widest text-[#B68B45]">
                  Buyer Marketplace
                </span>
              </div>
            </Link>

            {/* Search + Voice Search */}
            <form onSubmit={onSearchSubmit} className="flex flex-1 min-w-0 w-full sm:w-auto max-w-xl items-center gap-1.5">
              <div className="relative flex-1 min-w-0">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-[#722F37]/70" />
                <input
                  type="search"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Search sarees, kurtas, Sambalpuri, Odisha..."
                  className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] py-2 pl-9 pr-3 text-sm focus:border-[#722F37] focus:outline-none"
                />
              </div>
              <button
                type="button"
                aria-label="Voice Search Assistant"
                onClick={() => navigate("/buyer/assistant")}
                title="Search using voice & photo AI"
                className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[#B68B45]/50 bg-[#F7F3EA] text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
              >
                <Mic className="h-4 w-4" />
              </button>
              <button
                type="submit"
                className="rounded-xl bg-[#722F37] px-3.5 py-2 text-xs font-semibold text-[#FFFCF6] hover:bg-[#5A2229] cursor-pointer"
              >
                Search
              </button>
            </form>

            {/* Right Controls */}
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/buyer/assistant"
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#722F37]/10 border border-[#722F37]/30 px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4]"
              >
                <Sparkles className="h-4 w-4" /> {t("assistant")}
              </Link>

              <Link
                to="/buyer/cart"
                className="relative inline-flex items-center gap-1 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-1.5 text-xs font-semibold text-[#26231F] hover:bg-[#EDE2D4]"
              >
                <ShoppingCart className="h-4 w-4 text-[#722F37]" />
                <span>{t("cart")}</span>
                {totalCount > 0 && (
                  <span className="rounded-full bg-[#722F37] px-1.5 text-[10px] font-bold text-white">
                    {totalCount}
                  </span>
                )}
              </Link>

              <Link
                to="/buyer/orders"
                className="inline-flex items-center gap-1 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-1.5 text-xs font-semibold text-[#26231F] hover:bg-[#EDE2D4]"
              >
                <PackageCheck className="h-4 w-4 text-[#722F37]" /> {t("myOrders")}
              </Link>

              <div className="relative">
                <button
                  type="button"
                  aria-label="Notifications"
                  onClick={() => setShowNotifs((v) => !v)}
                  className="relative inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] text-[#722F37] cursor-pointer"
                >
                  <Bell className="h-4 w-4" />
                  {unreadCount > 0 && (
                    <span className="absolute -top-1 -right-1 rounded-full bg-red-700 px-1.5 text-[10px] text-white">
                      {unreadCount}
                    </span>
                  )}
                </button>
                {showNotifs && (
                  <div className="absolute right-0 mt-2 w-72 rounded-2xl border border-[#B68B45]/40 bg-[#FFFCF6] p-3 shadow-lg z-40">
                    <div className="text-xs font-bold text-[#722F37] mb-2">Notifications</div>
                    {notifs.length === 0 ? (
                      <div className="text-xs text-[#26231F]/65">No alerts yet.</div>
                    ) : (
                      <div className="space-y-2 max-h-60 overflow-y-auto">
                        {notifs.map((n) => (
                          <div key={String(n.id)} className="rounded-lg bg-[#F7F3EA] p-2 text-xs">
                            <div className="font-semibold">{String(n.title)}</div>
                            <div className="text-[#26231F]/75">{String(n.message)}</div>
                            {!n.is_read && (
                              <button
                                type="button"
                                onClick={async () => {
                                  await notificationsApi.markRead(Number(n.id));
                                  void refetchNotifs();
                                }}
                                className="mt-1 text-[11px] font-semibold text-[#722F37] underline cursor-pointer"
                              >
                                Mark read
                              </button>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              <LanguageSwitcher compact />

              <Link
                to="/buyer/profile"
                className="inline-flex items-center gap-1 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-2.5 py-1.5 text-xs font-semibold text-[#26231F]"
              >
                <User className="h-4 w-4 text-[#722F37]" />
                <span className="hidden md:inline">{user?.full_name.split(" ")[0]}</span>
              </Link>

              <button
                type="button"
                aria-label="Logout"
                onClick={() => void logout()}
                className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-semibold text-red-800 hover:bg-red-100 cursor-pointer"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Category Navigation Bar */}
          <nav aria-label="Buyer Marketplace Categories" className="flex flex-wrap items-center gap-2 text-xs font-semibold">
            <NavLink to="/buyer" end className={({ isActive }) => `rounded-lg px-3 py-1.5 ${isActive ? "bg-[#722F37] text-[#FFFCF6]" : "text-[#722F37] hover:bg-[#EDE2D4]"}`}>
              Marketplace Home
            </NavLink>
            <NavLink to="/buyer/catalogue?gender=women" className="rounded-lg px-3 py-1.5 text-[#26231F] hover:bg-[#EDE2D4]">
              Women
            </NavLink>
            <NavLink to="/buyer/catalogue?collection=everyday_sarees" className="rounded-lg px-3 py-1.5 text-[#722F37] hover:bg-[#EDE2D4]">
              Everyday Sarees
            </NavLink>
            <NavLink to="/buyer/catalogue?gender=men" className="rounded-lg px-3 py-1.5 text-[#26231F] hover:bg-[#EDE2D4]">
              Men
            </NavLink>
            <NavLink to="/buyer/catalogue?collection=regional" className="rounded-lg px-3 py-1.5 text-[#26231F] hover:bg-[#EDE2D4]">
              Regional
            </NavLink>
            <NavLink to="/buyer/catalogue?collection=everyday" className="rounded-lg px-3 py-1.5 text-[#26231F] hover:bg-[#EDE2D4]">
              Everyday
            </NavLink>
            <NavLink to="/buyer/catalogue?collection=festive" className="rounded-lg px-3 py-1.5 text-[#26231F] hover:bg-[#EDE2D4]">
              Festive
            </NavLink>
            <NavLink to="/buyer/negotiations" className={({ isActive }) => `rounded-lg px-3 py-1.5 ${isActive ? "bg-[#722F37] text-[#FFFCF6]" : "text-[#26231F] hover:bg-[#EDE2D4]"}`}>
              Negotiations
            </NavLink>
            <NavLink to="/buyer/requirements" className={({ isActive }) => `rounded-lg px-3 py-1.5 ${isActive ? "bg-[#722F37] text-[#FFFCF6]" : "text-[#26231F] hover:bg-[#EDE2D4]"}`}>
              Bulk Requests
            </NavLink>
            <NavLink to="/buyer/disputes" className={({ isActive }) => `rounded-lg px-3 py-1.5 ${isActive ? "bg-[#722F37] text-[#FFFCF6]" : "text-[#26231F] hover:bg-[#EDE2D4]"}`}>
              Disputes
            </NavLink>
            <Link to="/verify" className="ml-auto inline-flex items-center gap-1 rounded-lg border border-[#B68B45]/50 bg-[#F7F3EA] px-3 py-1.5 text-[#722F37] hover:bg-[#EDE2D4]">
              <ShieldCheck className="h-3.5 w-3.5" /> {t("verifyCloth")}
            </Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        <Outlet />
      </main>
    </div>
  );
}
