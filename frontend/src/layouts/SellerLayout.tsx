import { useQuery } from "@tanstack/react-query";
import { Bell, Camera, Home, LogOut, Mic, User } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { notificationsApi } from "../api/client";
import { LanguageSwitcher } from "../components/common/LanguageSwitcher";
import { useAuth } from "../contexts/AuthContext";
import { useLanguage } from "../contexts/LanguageContext";

export function SellerLayout() {
  const { user, logout } = useAuth();
  const { t } = useLanguage();

  const { data: notifs = [] } = useQuery({
    queryKey: ["seller-notifications"],
    queryFn: notificationsApi.list,
    enabled: Boolean(user),
  });
  const unread = notifs.filter((n) => !n.is_read).length;

  return (
    <div className="min-h-screen overflow-x-hidden bg-[#F7F3EA] text-[#26231F] flex flex-col pb-20 md:pb-6">
      <header className="weave-border-top sticky top-0 z-30 border-b border-[#EDE2D4] bg-[#FFFCF6]/95 backdrop-blur-xs">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link to="/seller" className="flex items-center gap-2.5">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#722F37] font-heritage text-xl font-bold text-[#F7F3EA]">
              W
            </span>
            <div>
              <span className="font-heritage text-2xl font-bold text-[#722F37]">WeaveID</span>
              <span className="block text-[10px] font-semibold uppercase tracking-widest text-[#B68B45]">
                Artisan Workspace
              </span>
            </div>
          </Link>

          <div className="flex items-center gap-2">
            <LanguageSwitcher compact />
            <Link
              to="/seller/approvals"
              title="Alerts & Approvals"
              className="relative inline-flex h-10 w-10 items-center justify-center rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] text-[#722F37]"
            >
              <Bell className="h-5 w-5" />
              {unread > 0 && (
                <span className="absolute -top-1 -right-1 rounded-full bg-red-700 px-1.5 text-[10px] font-bold text-white">
                  {unread}
                </span>
              )}
            </Link>
            <Link
              to="/seller/profile"
              className="hidden sm:inline-flex items-center gap-1.5 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-xs font-semibold text-[#26231F]"
            >
              <User className="h-4 w-4 text-[#722F37]" />
              {user?.full_name.split(" ")[0]}
            </Link>
            <button
              type="button"
              aria-label="Logout"
              onClick={() => void logout()}
              className="inline-flex h-10 items-center gap-1.5 rounded-xl border border-red-200 bg-red-50 px-3 text-xs font-semibold text-red-800 cursor-pointer"
            >
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">{t("logout")}</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-5 sm:px-6">
        <Outlet />
      </main>

      {/* Simple Mobile Bottom Navigation Bar */}
      <nav
        aria-label="Mobile Seller Navigation"
        className="fixed bottom-0 inset-x-0 z-30 border-t border-[#B68B45]/40 bg-[#FFFCF6] md:hidden grid grid-cols-4"
      >
        <NavLink
          to="/seller"
          end
          className={({ isActive }) =>
            `flex flex-col items-center py-2.5 text-xs font-semibold ${isActive ? "text-[#722F37] bg-[#F7F3EA]" : "text-[#26231F]/75"}`
          }
        >
          <Home className="h-5 w-5 mb-0.5" />
          {t("home")}
        </NavLink>
        <NavLink
          to="/seller/assistant"
          className={({ isActive }) =>
            `flex flex-col items-center py-2.5 text-xs font-semibold ${isActive ? "text-[#722F37] bg-[#F7F3EA]" : "text-[#26231F]/75"}`
          }
        >
          <Mic className="h-5 w-5 mb-0.5" />
          {t("talk")}
        </NavLink>
        <NavLink
          to="/seller/products/new"
          className={({ isActive }) =>
            `flex flex-col items-center py-2.5 text-xs font-semibold ${isActive ? "text-[#722F37] bg-[#F7F3EA]" : "text-[#26231F]/75"}`
          }
        >
          <Camera className="h-5 w-5 mb-0.5" />
          {t("upload")}
        </NavLink>
        <NavLink
          to="/seller/profile"
          className={({ isActive }) =>
            `flex flex-col items-center py-2.5 text-xs font-semibold ${isActive ? "text-[#722F37] bg-[#F7F3EA]" : "text-[#26231F]/75"}`
          }
        >
          <User className="h-5 w-5 mb-0.5" />
          {t("profile")}
        </NavLink>
      </nav>
    </div>
  );
}
