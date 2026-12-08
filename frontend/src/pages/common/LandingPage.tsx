import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, Mic, ShieldCheck, Sparkles, Store, ShoppingBag } from "lucide-react";
import { Link } from "react-router-dom";
import { catalogueApi } from "../../api/client";
import { LanguageSwitcher } from "../../components/common/LanguageSwitcher";
import { getHomePathForRole, useAuth } from "../../contexts/AuthContext";
import { formatINR } from "../../i18n/translations";
import { useLanguage } from "../../contexts/LanguageContext";

export function LandingPage() {
  const { user } = useAuth();
  const { t } = useLanguage();

  const { data: featured } = useQuery({
    queryKey: ["landing-featured"],
    queryFn: () => catalogueApi.list({ page: 1, page_size: 8 }),
  });

  return (
    <div className="min-h-screen bg-[#F7F3EA] text-[#26231F]">
      {/* Top Bar */}
      <header className="weave-border-top border-b border-[#EDE2D4] bg-[#FFFCF6]/95 sticky top-0 z-30">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#722F37] font-heritage text-xl font-bold text-[#F7F3EA]">
              W
            </span>
            <div>
              <span className="font-heritage text-2xl font-bold tracking-tight text-[#722F37]">WeaveID</span>
              <span className="block text-[11px] uppercase tracking-widest text-[#B68B45] font-semibold">
                Heritage Loom Commerce
              </span>
            </div>
          </Link>

          <div className="flex flex-wrap items-center gap-2.5">
            <LanguageSwitcher compact />
            {user ? (
              <Link
                to={getHomePathForRole(user.role)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#722F37] px-4 py-2 text-sm font-semibold text-[#FFFCF6] hover:bg-[#5A2229]"
              >
                Open {user.role === "buyer" ? "Buyer Marketplace" : "Seller Workspace"}
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-xl border border-[#722F37]/40 bg-[#F7F3EA] px-4 py-2 text-sm font-semibold text-[#722F37] hover:bg-[#EDE2D4]"
                >
                  {t("login")}
                </Link>
                <Link
                  to="/register"
                  className="rounded-xl bg-[#722F37] px-4 py-2 text-sm font-semibold text-[#FFFCF6] hover:bg-[#5A2229]"
                >
                  {t("register")}
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <main>
        <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:py-16">
          <div className="grid grid-cols-1 gap-10 lg:grid-cols-12 items-center">
            <div className="lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#B68B45]/50 bg-[#FFFCF6] px-3.5 py-1 text-xs font-semibold text-[#722F37]">
                <Mic className="h-3.5 w-3.5 text-[#B68B45]" />
                Voice-First Indian Textile &amp; Artisan Marketplace
              </div>
              <h1 className="font-heritage text-4xl sm:text-5xl lg:text-6xl font-bold text-[#26231F] leading-[1.1]">
                Direct Commerce Between Indian Weavers &amp; Thoughtful Buyers
              </h1>
              <p className="text-base sm:text-lg text-[#26231F]/80 max-w-2xl leading-relaxed">
                {t("brandTagline")}. Artisans speak naturally in regional Indian languages to list garments, match directly with buyers, protect fair margins, verify cloth photos visually, and track milestone-backed escrow without middlemen.
              </p>

              <div className="flex flex-wrap gap-3.5 pt-2">
                <Link
                  to={user?.role === "buyer" ? "/buyer" : "/register?role=buyer"}
                  className="inline-flex min-h-13 items-center gap-2.5 rounded-2xl bg-[#722F37] px-6 py-3.5 text-base font-semibold text-[#FFFCF6] shadow-md hover:bg-[#5A2229]"
                >
                  <ShoppingBag className="h-5 w-5" />
                  {t("shopAsBuyer")}
                </Link>
                <Link
                  to={user?.role === "artisan" ? "/seller" : "/register?role=artisan"}
                  className="inline-flex min-h-13 items-center gap-2.5 rounded-2xl border-2 border-[#722F37] bg-[#FFFCF6] px-6 py-3.5 text-base font-semibold text-[#722F37] hover:bg-[#EDE2D4]"
                >
                  <Store className="h-5 w-5" />
                  {t("sellAsArtisan")}
                </Link>
              </div>
            </div>

            {/* Featured Catalogue Preview */}
            <div className="lg:col-span-5 grid grid-cols-2 gap-3.5">
              {(featured?.items ?? []).slice(0, 4).map((item) => (
                <Link
                  key={item.id}
                  to={user?.role === "buyer" ? `/buyer/catalogue/${item.id}` : "/register?role=buyer"}
                  className="rounded-2xl border border-[#B68B45]/40 bg-[#FFFCF6] p-2.5 shadow-xs hover:border-[#722F37] transition-colors block"
                >
                  <img
                    src={item.image_url}
                    alt={item.name}
                    loading="lazy"
                    className="h-44 w-full rounded-xl object-cover bg-[#EDE2D4]"
                  />
                  <div className="mt-2 px-1">
                    <div className="truncate text-sm font-semibold text-[#26231F]">{item.name}</div>
                    <div className="flex items-center justify-between text-xs text-[#722F37] font-medium">
                      <span className="truncate">{item.region}</span>
                      <span className="font-bold shrink-0">{formatINR(item.reference_price_paise)}</span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          </div>
        </section>

        {/* Three Pillars */}
        <section className="border-t border-[#EDE2D4] bg-[#FFFCF6] py-12">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 grid grid-cols-1 gap-6 md:grid-cols-3">
            <div className="rounded-2xl border border-[#EDE2D4] bg-[#F7F3EA]/70 p-6">
              <Sparkles className="h-7 w-7 text-[#722F37]" />
              <h2 className="mt-3 font-heritage text-2xl font-bold text-[#26231F]">Multilingual Voice AI</h2>
              <p className="mt-2 text-sm text-[#26231F]/80">
                Powered by Lyzr Core &amp; Realtime Voice Agents across Hindi, Kannada, Tamil, Telugu, Odia, Bengali, and more—with explicit human approval before any order or payout.
              </p>
            </div>
            <div className="rounded-2xl border border-[#EDE2D4] bg-[#F7F3EA]/70 p-6">
              <ShieldCheck className="h-7 w-7 text-[#722F37]" />
              <h2 className="mt-3 font-heritage text-2xl font-bold text-[#26231F]">Visual Fabric Fingerprinting</h2>
              <p className="mt-2 text-sm text-[#26231F]/80">
                Hybrid SIFT, ORB, RANSAC, and DINOv2 similarity checks compare delivered cloth photographs against artisan-registered photos. Visual consistency supports delivery review without making unverified handloom origin claims.
              </p>
            </div>
            <div className="rounded-2xl border border-[#EDE2D4] bg-[#F7F3EA]/70 p-6">
              <CheckCircle2 className="h-7 w-7 text-[#722F37]" />
              <h2 className="mt-3 font-heritage text-2xl font-bold text-[#26231F]">Milestone Escrow Protection</h2>
              <p className="mt-2 text-sm text-[#26231F]/80">
                Simulated milestone releases (yarn, weaving progress, final delivery verification) keep both weavers and buyers protected inside an append-only SHA-256 hash-chained ledger.
              </p>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
