import { CheckSquare, Package, PlusCircle, ShieldCheck, Users, Wallet } from "lucide-react";
import { Link } from "react-router-dom";
import { AiAssistantWidget } from "../../components/common/AiAssistantWidget";
import { useAuth } from "../../contexts/AuthContext";
import { useLanguage } from "../../contexts/LanguageContext";

export function SellerHomePage() {
  const { user } = useAuth();
  const { t } = useLanguage();

  const quickActions = [
    {
      label: t("sellProduct"),
      sub: "Speak or upload cloth photo",
      to: "/seller/products/new",
      icon: <PlusCircle className="h-7 w-7 text-[#722F37]" />,
    },
    {
      label: t("findBuyers"),
      sub: "See matched buyers directly",
      to: "/seller/buyers",
      icon: <Users className="h-7 w-7 text-[#722F37]" />,
    },
    {
      label: t("myOrders"),
      sub: "Track weaving & dispatch",
      to: "/seller/orders",
      icon: <Package className="h-7 w-7 text-[#722F37]" />,
    },
    {
      label: t("myMoney"),
      sub: "Yarn, progress & final pay",
      to: "/seller/money",
      icon: <Wallet className="h-7 w-7 text-[#722F37]" />,
    },
    {
      label: t("registerCloth"),
      sub: "Take swatch fingerprint photo",
      to: "/verify",
      icon: <ShieldCheck className="h-7 w-7 text-[#722F37]" />,
    },
    {
      label: t("approvals"),
      sub: "Approve prices & orders",
      to: "/seller/approvals",
      icon: <CheckSquare className="h-7 w-7 text-[#722F37]" />,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] px-5 py-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heritage text-2xl sm:text-3xl font-bold text-[#722F37]">
            Namaste, {user?.full_name}
          </h1>
          <p className="text-sm text-[#26231F]/80">
            Speak or type in your language below, or tap any big button for your business.
          </p>
        </div>
        <div className="flex gap-2 text-xs">
          <Link to="/seller/products" className="rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 font-semibold text-[#722F37]">
            My Listings
          </Link>
          <Link to="/seller/negotiations" className="rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 font-semibold text-[#722F37]">
            Offers
          </Link>
        </div>
      </div>

      {/* Primary Focus: Lyzr Voice & Photo Assistant */}
      <AiAssistantWidget
        currentPage="seller-home"
        contextSummaryLabel="Seller Business & Voice Workspace"
      />

      {/* 6 Large Touch Quick Action Buttons */}
      <section aria-label="Seller Quick Actions" className="grid grid-cols-2 sm:grid-cols-3 gap-3.5">
        {quickActions.map((a) => (
          <Link
            key={a.to}
            to={a.to}
            className="flex flex-col items-start justify-between rounded-2xl border-2 border-[#B68B45]/40 bg-[#FFFCF6] p-5 min-h-32 hover:border-[#722F37] hover:bg-[#EDE2D4]/40 transition-colors shadow-xs"
          >
            <div className="rounded-xl bg-[#F7F3EA] p-2.5 border border-[#EDE2D4]">{a.icon}</div>
            <div className="mt-3">
              <div className="font-heritage text-xl font-bold text-[#26231F] leading-tight">{a.label}</div>
              <div className="text-xs text-[#26231F]/70 mt-0.5">{a.sub}</div>
            </div>
          </Link>
        ))}
      </section>
    </div>
  );
}
