import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Info, ShoppingBag, Sparkles, Store } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { catalogueApi } from "../../api/client";
import { AiAssistantWidget } from "../../components/common/AiAssistantWidget";
import { ZoomableGallery } from "../../components/common/ZoomableGallery";
import { formatINR } from "../../i18n/translations";

function formatRangeINR(minPaise: number, maxPaise: number, refPaise: number): string {
  if (minPaise > 0 && maxPaise > minPaise) {
    return `${formatINR(minPaise)} – ${formatINR(maxPaise)}`;
  }
  return formatINR(refPaise || minPaise || maxPaise);
}

export function BuyerCatalogueDetailPage() {
  const { catalogueId } = useParams();
  const navigate = useNavigate();
  const cleanId = (catalogueId || "").trim().toUpperCase();

  const { data: item, isLoading, isError } = useQuery({
    queryKey: ["buyer-catalogue-detail", cleanId],
    queryFn: () => catalogueApi.get(cleanId),
    enabled: Boolean(cleanId),
  });

  if (isLoading) {
    return <div className="p-8 text-center text-sm text-[#722F37]">Loading clothing style details...</div>;
  }

  if (isError || !item) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-[#EDE2D4] bg-[#FFFCF6] p-8 text-center space-y-4">
        <h1 className="font-heritage text-2xl font-bold text-[#722F37]">Catalogue Item Not Found</h1>
        <p className="text-sm text-[#26231F]/80">We could not find style reference "{cleanId}".</p>
        <Link to="/buyer/catalogue" className="inline-block rounded-xl bg-[#722F37] px-5 py-2.5 text-sm font-semibold text-[#FFFCF6]">
          Back to Catalogue
        </Link>
      </div>
    );
  }

  const gallery = [
    { id: item.id, url: item.image_url, alt: item.name },
    ...item.matching_artisan_products
      .filter((p) => Boolean(p.image_url))
      .map((p) => ({ id: `art-${p.id}`, url: String(p.image_url), alt: `${p.name} (Artisan sample)` })),
  ];

  const isRefRate = item.pricing_status === "REFERENCE_MARKET_RATE";

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#722F37] hover:underline cursor-pointer"
        >
          <ArrowLeft className="h-4 w-4" /> Back
        </button>
        <Link to="/buyer/catalogue" className="text-xs font-semibold text-[#722F37] hover:underline">
          Browse Full 123-Style Catalogue
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Main Product Card */}
        <div className="lg:col-span-7 space-y-6">
          <div className="rounded-3xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 sm:p-6 space-y-5 shadow-xs">
            <ZoomableGallery
              images={gallery}
              badgeText={`Reference Style • ${item.id}`}
            />

            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h1 className="font-heritage text-3xl sm:text-4xl font-bold text-[#26231F]">{item.name}</h1>
                <div className="mt-1 text-sm font-medium text-[#722F37]">
                  {item.region} • {item.gender} • {item.category.replace(/_/g, " ")}
                </div>
              </div>
              <div className="text-left sm:text-right">
                <div className="text-2xl font-bold text-[#722F37]">
                  {formatRangeINR(item.min_reference_price_paise, item.max_reference_price_paise, item.reference_price_paise)}
                </div>
                <div className="text-xs text-[#26231F]/70">
                  Typical Indicative Price: <strong>{formatINR(item.reference_price_paise)}</strong> ({item.currency})
                </div>
              </div>
            </div>

            {/* Pricing Provenance Badge */}
            <div className="rounded-2xl border border-[#B68B45]/40 bg-[#F7F3EA] p-3.5 text-xs text-[#26231F]/85 space-y-1">
              <div className="flex items-center gap-1.5 font-semibold text-[#722F37]">
                <Info className="h-4 w-4 shrink-0" />
                <span>
                  {isRefRate ? "Market Reference Guide" : "Simulated Demonstration Price Range"}
                </span>
              </div>
              <div>{item.pricing_source}</div>
            </div>

            <p className="text-sm text-[#26231F]/85 leading-relaxed">{item.description}</p>

            {/* Metadata Details Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              <div className="rounded-xl bg-[#F7F3EA] p-3">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Fabric Material</div>
                <div className="mt-0.5 font-semibold text-[#26231F]">{item.fabric_material}</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-3">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Textile Style</div>
                <div className="mt-0.5 font-semibold text-[#26231F]">{item.textile_style}</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-3">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">State / Region</div>
                <div className="mt-0.5 font-semibold text-[#26231F]">{item.region}</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-3">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Gender</div>
                <div className="mt-0.5 font-semibold capitalize text-[#26231F]">{item.gender}</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-3">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Category</div>
                <div className="mt-0.5 font-semibold capitalize text-[#26231F]">
                  {item.category.replace(/_/g, " ")}
                </div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-3">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Manufacturing Info</div>
                <div className="mt-0.5 font-semibold text-[#26231F]">
                  {item.origin_verified
                    ? "Verified origin"
                    : `Illustrative guide (${item.manufacturing_method})`}
                </div>
              </div>
            </div>

            {/* Matching Live Artisan Listings or Direct Custom Request */}
            <div className="border-t border-[#EDE2D4] pt-4 space-y-3">
              <div className="font-heritage text-xl font-bold text-[#722F37] flex items-center gap-2">
                <Store className="h-5 w-5" /> Available Artisan Listings Matching This Style
              </div>
              {item.matching_artisan_products.length > 0 ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {item.matching_artisan_products.map((prod) => (
                    <Link
                      key={prod.id}
                      to={`/buyer/products/${prod.id}`}
                      className="rounded-2xl border border-[#B68B45]/50 bg-[#F7F3EA] p-3.5 hover:border-[#722F37] flex items-center justify-between gap-3"
                    >
                      <div>
                        <div className="font-semibold text-sm text-[#26231F]">{prod.name}</div>
                        <div className="text-xs text-[#26231F]/70">
                          Seller: {prod.seller_name} • Stock: {prod.available_stock}
                        </div>
                      </div>
                      <div className="text-right shrink-0">
                        <div className="font-bold text-sm text-[#722F37]">{formatINR(prod.asking_price_paise)}</div>
                        <span className="text-[11px] font-semibold text-[#722F37] underline">Buy / Negotiate</span>
                      </div>
                    </Link>
                  ))}
                </div>
              ) : (
                <div className="rounded-2xl border border-[#EDE2D4] bg-[#F7F3EA] p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
                  <span>
                    This is an illustrative catalogue style reference. Post a requirement or check live artisan batches to order physical pieces.
                  </span>
                  <div className="flex flex-wrap gap-2">
                    <Link
                      to="/buyer/requirements"
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#722F37] px-4 py-2 font-semibold text-[#FFFCF6]"
                    >
                      <ShoppingBag className="h-3.5 w-3.5" /> Request Custom Order
                    </Link>
                    <Link
                      to="/buyer/catalogue?tab=marketplace"
                      className="inline-flex items-center gap-1.5 rounded-xl border border-[#722F37]/40 bg-[#FFFCF6] px-4 py-2 font-semibold text-[#722F37]"
                    >
                      View Artisan Listings
                    </Link>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right Column: Contextual AI Style Assistant */}
        <div className="lg:col-span-5">
          <AiAssistantWidget
            catalogueId={item.id}
            currentPage="buyer-catalogue-detail"
            contextSummaryLabel={`${item.id} — ${item.name} (${item.region})`}
          />
        </div>
      </div>

      {/* Related Clothing Recommendations */}
      {item.related_items.length > 0 && (
        <section className="space-y-4">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-[#B68B45]" />
            <h2 className="font-heritage text-2xl font-bold text-[#722F37]">Related Clothing Styles</h2>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3.5">
            {item.related_items.map((rel) => (
              <Link
                key={rel.id}
                to={`/buyer/catalogue/${rel.id}`}
                className="group rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] overflow-hidden hover:border-[#722F37]/60 transition-all shadow-xs flex flex-col"
              >
                <div className="h-40 bg-[#EDE2D4] overflow-hidden">
                  <img
                    src={rel.image_url}
                    alt={rel.name}
                    loading="lazy"
                    decoding="async"
                    className="h-full w-full object-contain p-1.5 group-hover:scale-[1.03] transition-transform"
                  />
                </div>
                <div className="p-2.5 flex-1 flex flex-col justify-between space-y-1">
                  <div className="font-heritage text-sm font-bold text-[#26231F] line-clamp-2">{rel.name}</div>
                  <div className="text-[11px] text-[#722F37] font-bold">
                    {formatINR(rel.reference_price_paise)}
                  </div>
                  <div className="text-[10px] text-[#26231F]/70 truncate">{rel.region}</div>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
