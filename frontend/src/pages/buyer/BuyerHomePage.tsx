import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Camera, ShieldCheck, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { catalogueApi, productsApi } from "../../api/client";
import { HeroSlideshow } from "../../components/common/HeroSlideshow";
import { SellerProductCard } from "../../components/common/SellerProductCard";

export function BuyerHomePage() {
  const { data: catalogueData } = useQuery({
    queryKey: ["buyer-home-catalogue"],
    queryFn: () => catalogueApi.list({ page: 1, page_size: 200 }),
  });

  const { data: liveProducts = [] } = useQuery({
    queryKey: ["buyer-home-products"],
    queryFn: () => productsApi.list(),
    refetchInterval: 4000,
    refetchOnWindowFocus: true,
  });

  const categoryCards = [
    { title: "Everyday Sarees", sub: "9 Breathable Daily Sarees", to: "/buyer/catalogue?collection=everyday_sarees" },
    { title: "Women's Collections", sub: "Signature & Everyday Sarees", to: "/buyer/catalogue?gender=women" },
    { title: "Men's Collections", sub: "Kurtas & Regional Attire", to: "/buyer/catalogue?gender=men" },
    { title: "28 States & 8 UTs", sub: "72 Regional Heritage Styles", to: "/buyer/catalogue?collection=regional" },
    { title: "Festive & Wedding", sub: "Celebration Weaves", to: "/buyer/catalogue?collection=festive" },
    { title: "Everyday Clothing", sub: "Sarees, Women's & Men's", to: "/buyer/catalogue?collection=everyday" },
  ];

  return (
    <div className="space-y-8">
      {/* Mandatory 2,000ms Automatic Clothing Slideshow */}
      <HeroSlideshow items={catalogueData?.items ?? []} />

      {/* Newly Listed Products — Directly Below Clothing Showcase (Newest First, Live-Synced) */}
      <section aria-label="Newly Listed Products" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-heritage text-3xl font-bold text-[#722F37]">Newly Listed Products</h2>
            <p className="text-sm text-[#26231F]/75">
              Live published seller advertisements (newest first) ready for direct purchase, cart, or negotiation.
            </p>
          </div>
          <Link
            to="/buyer/catalogue?tab=marketplace"
            className="inline-flex items-center gap-1 text-sm font-semibold text-[#722F37] hover:underline"
          >
            All Artisan Listings ({liveProducts.length}) <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        {liveProducts.length === 0 ? (
          <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-8 text-center space-y-2">
            <div className="font-heritage text-xl font-bold text-[#722F37]">No Published Artisan Listings Yet</div>
            <p className="text-sm text-[#26231F]/75">
              When sellers publish artisan products through approval, they appear here automatically with verified pricing and stock. Meanwhile, browse all 123 illustrated reference garments in the{" "}
              <Link to="/buyer/catalogue" className="font-semibold text-[#722F37] underline">
                Reference Catalogue
              </Link>
              .
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {liveProducts.map((p) => (
              <SellerProductCard key={p.id} product={p} />
            ))}
          </div>
        )}
      </section>

      {/* Quick Category Ribbons */}
      <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {categoryCards.map((c) => (
          <Link
            key={c.title}
            to={c.to}
            className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 hover:border-[#722F37]/50 transition-colors"
          >
            <div className="font-heritage text-lg font-bold text-[#722F37]">{c.title}</div>
            <div className="text-xs text-[#26231F]/75 mt-0.5">{c.sub}</div>
          </Link>
        ))}
      </section>

      {/* AI Shopping + Photo Upload CTA */}
      <section className="rounded-3xl border border-[#B68B45]/45 bg-[#FFFCF6] p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1 max-w-2xl">
          <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#722F37]">
            <Sparkles className="h-4 w-4 text-[#B68B45]" /> Voice, Text &amp; Photo Shopping Assistant
          </div>
          <h2 className="font-heritage text-2xl font-bold text-[#26231F]">
            Ask About Fabrics, Upload a Clothing Photo, or Negotiate Directly
          </h2>
          <p className="text-sm text-[#26231F]/80">
            Speak in your Indian regional language or upload any saree/kurta photo to find matching styles and published artisan batches.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/buyer/assistant"
            className="inline-flex items-center gap-2 rounded-xl bg-[#722F37] px-5 py-3 text-sm font-semibold text-[#FFFCF6] hover:bg-[#5A2229]"
          >
            <Camera className="h-4 w-4" /> Open AI &amp; Photo Assistant
          </Link>
          <Link
            to="/verify"
            className="inline-flex items-center gap-2 rounded-xl border border-[#722F37]/40 bg-[#F7F3EA] px-4 py-3 text-sm font-semibold text-[#722F37] hover:bg-[#EDE2D4]"
          >
            <ShieldCheck className="h-4 w-4" /> Verification Centre
          </Link>
        </div>
      </section>
    </div>
  );
}
