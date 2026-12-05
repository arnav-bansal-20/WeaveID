import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Bookmark, CheckCircle2, Handshake, ShoppingBag, ShoppingCart, Sparkles, Store } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { buyersApi, catalogueApi, negotiationsApi, ordersApi, productsApi } from "../../api/client";
import { AiAssistantWidget } from "../../components/common/AiAssistantWidget";
import { ZoomableGallery } from "../../components/common/ZoomableGallery";
import { useCart } from "../../contexts/CartContext";
import { formatINR } from "../../i18n/translations";

export function BuyerProductDetailPage() {
  const { id } = useParams();
  const productId = Number(id);
  const navigate = useNavigate();
  const { addItem } = useCart();

  const { data: prod, isLoading, isError } = useQuery({
    queryKey: ["buyer-product", productId],
    queryFn: () => productsApi.get(productId),
    enabled: Number.isFinite(productId),
    refetchInterval: 4000,
    refetchOnWindowFocus: true,
    retry: false,
  });

  const { data: allProducts = [] } = useQuery({
    queryKey: ["buyer-related-products"],
    queryFn: () => productsApi.list(),
    refetchInterval: 4000,
  });

  const { data: relatedCatData } = useQuery({
    queryKey: ["buyer-product-related-cat", prod?.clothing_category],
    queryFn: () =>
      catalogueApi.list({
        category: prod?.clothing_category || "",
        page: 1,
        page_size: 8,
      }),
    enabled: Boolean(prod?.clothing_category),
  });

  const [qty, setQty] = useState(1);
  const [offerInr, setOfferInr] = useState("");
  const [saved, setSaved] = useState(() => {
    try {
      const list = JSON.parse(localStorage.getItem("weaveid_saved_products") || "[]") as number[];
      return list.includes(productId);
    } catch {
      return false;
    }
  });
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (isLoading) {
    return <div className="p-8 text-center text-[#722F37]">Loading artisan listing details...</div>;
  }

  if (isError || !prod) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-[#EDE2D4] bg-[#FFFCF6] p-8 text-center space-y-3">
        <h1 className="font-heritage text-2xl font-bold text-[#722F37]">Listing Unavailable</h1>
        <p className="text-sm text-[#26231F]/80">
          This artisan listing is unpublished, archived, or no longer available.
        </p>
        <Link to="/buyer/catalogue?tab=marketplace" className="inline-block rounded-xl bg-[#722F37] px-5 py-2.5 text-sm font-semibold text-[#FFFCF6]">
          Browse Available Listings
        </Link>
      </div>
    );
  }

  const toggleSave = () => {
    const list = new Set<number>(JSON.parse(localStorage.getItem("weaveid_saved_products") || "[]") as number[]);
    if (list.has(prod.id)) list.delete(prod.id);
    else list.add(prod.id);
    localStorage.setItem("weaveid_saved_products", JSON.stringify(Array.from(list)));
    setSaved(list.has(prod.id));
  };

  const handleSubmitOffer = async () => {
    const unitPaise = Math.round(Number(offerInr || prod.asking_price_paise / 100) * 100);
    if (!Number.isFinite(unitPaise) || unitPaise <= 0) return;
    setBusy(true);
    setStatusMsg(null);
    try {
      const neg = await negotiationsApi.create({ product_id: prod.id, requested_quantity: qty });
      const off = await negotiationsApi.offer(Number(neg.id), {
        offered_quantity: qty,
        unit_price_paise: unitPaise,
        note: `Buyer offered ${formatINR(unitPaise)} per unit for ${qty} units`,
      });
      setStatusMsg(
        `Offer recorded (${String(off.offer_status)}). View all updates in Negotiations.`,
      );
    } catch (e) {
      setStatusMsg(e instanceof Error ? e.message : "Could not submit offer");
    } finally {
      setBusy(false);
    }
  };

  const handleBulkRequest = async () => {
    setBusy(true);
    setStatusMsg(null);
    try {
      await buyersApi.createRequirement({
        product_category: prod.clothing_category,
        textile_style: prod.textile_style,
        fabric_preference: prod.fabric_material,
        budget_min_paise: Math.max(100, Math.round(prod.asking_price_paise * 0.85)),
        budget_max_paise: prod.asking_price_paise,
        quantity_min: Math.max(1, qty),
        quantity_max: Math.max(qty + 5, 10),
        manufacturing_preference: "any",
      });
      setStatusMsg("Bulk purchase requirement saved to your Buyer Requirements profile.");
    } catch (e) {
      setStatusMsg(e instanceof Error ? e.message : "Could not record bulk request");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateDirectOrder = async () => {
    setBusy(true);
    setStatusMsg(null);
    try {
      const ord = await ordersApi.create({
        product_id: prod.id,
        quantity: qty,
        unit_price_paise: prod.asking_price_paise,
      });
      navigate(`/buyer/orders/${ord.id}`);
    } catch (e) {
      setStatusMsg(e instanceof Error ? e.message : "Could not initiate order");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <Link to="/buyer/catalogue" className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#722F37] hover:underline">
        <ArrowLeft className="h-4 w-4" /> Back to Listings
      </Link>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 space-y-6">
          <div className="rounded-3xl border border-[#EDE2D4] bg-[#FFFCF6] overflow-hidden p-5 space-y-5">
            <ZoomableGallery
              images={prod.images.map((im) => ({ id: im.id, url: im.image_url, alt: prod.name }))}
              badgeText={`Artisan Listing • #${prod.id}`}
            />

            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h1 className="font-heritage text-3xl font-bold text-[#26231F]">{prod.name}</h1>
                <div className="text-sm text-[#722F37] font-medium">
                  {prod.clothing_category} • {prod.textile_style} • {prod.region}
                </div>
                {prod.seller_name && (
                  <div className="mt-1 inline-flex items-center gap-1.5 text-xs font-semibold text-[#26231F]/80">
                    <Store className="h-3.5 w-3.5 text-[#722F37]" />
                    Seller: {prod.seller_name}{prod.seller_location ? ` (${prod.seller_location})` : ""}
                  </div>
                )}
              </div>
              <div className="text-right">
                <div className="text-2xl font-bold text-[#722F37]">{formatINR(prod.asking_price_paise)}</div>
                <div className="text-xs text-[#26231F]/70">Actual Artisan Selling Price / unit</div>
              </div>
            </div>

            <p className="text-sm text-[#26231F]/85 leading-relaxed">{prod.description || "Direct artisan textile batch."}</p>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs">
              <div className="rounded-xl bg-[#F7F3EA] p-2.5">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Fabric Material</div>
                <div className="font-semibold">{prod.fabric_material}</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-2.5">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Textile Style</div>
                <div className="font-semibold">{prod.textile_style}</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-2.5">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Region</div>
                <div className="font-semibold">{prod.region}</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-2.5">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Available Stock</div>
                <div className="font-semibold">{prod.available_stock} units</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-2.5">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Dispatch Lead Time</div>
                <div className="font-semibold">{prod.production_time_days} days</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-2.5">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Available Stock</div>
                <div className="font-semibold">Available Stock: {prod.available_stock}</div>
              </div>
              <div className="rounded-xl bg-[#F7F3EA] p-2.5">
                <div className="text-[10px] font-bold uppercase text-[#722F37]">Manufacturing Info</div>
                <div className="font-semibold">
                  {prod.manufacturing_claim} ({prod.manufacturing_verification_status})
                </div>
              </div>
            </div>

            {/* Purchase, Cart & Offer Controls */}
            <div className="border-t border-[#EDE2D4] pt-4 space-y-4">
              <div className="flex flex-wrap items-center gap-3">
                <label className="text-sm font-semibold">
                  Quantity:
                  <input
                    type="number"
                    min={1}
                    max={Math.max(1, prod.available_stock)}
                    value={qty}
                    onChange={(e) => setQty(Math.max(1, Number(e.target.value)))}
                    className="ml-2 w-20 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-1.5 text-sm"
                  />
                </label>

                <button
                  type="button"
                  onClick={() => {
                    addItem(prod, qty);
                    setStatusMsg(`Added ${qty} unit(s) to Cart.`);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#722F37] bg-[#F7F3EA] px-4 py-2 text-sm font-semibold text-[#722F37] cursor-pointer"
                >
                  <ShoppingCart className="h-4 w-4" /> Add to Cart
                </button>

                <button
                  type="button"
                  disabled={busy || prod.available_stock < qty}
                  onClick={() => void handleCreateDirectOrder()}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#722F37] px-5 py-2 text-sm font-semibold text-[#FFFCF6] hover:bg-[#5A2229] disabled:opacity-50 cursor-pointer"
                >
                  <ShoppingBag className="h-4 w-4" /> Request Order ({formatINR(qty * prod.asking_price_paise)})
                </button>

                <button
                  type="button"
                  onClick={toggleSave}
                  className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold cursor-pointer ${
                    saved ? "border-[#B68B45] bg-[#EDE2D4] text-[#722F37]" : "border-[#EDE2D4] bg-[#FFFCF6]"
                  }`}
                >
                  <Bookmark className="h-4 w-4" /> {saved ? "Saved" : "Save"}
                </button>
              </div>

              <div className="rounded-2xl bg-[#F7F3EA] p-4 flex flex-wrap items-center gap-2.5">
                <Handshake className="h-5 w-5 text-[#722F37]" />
                <input
                  type="number"
                  min={1}
                  placeholder={`Offer INR / unit (e.g. ${Math.round(prod.asking_price_paise / 100)})`}
                  value={offerInr}
                  onChange={(e) => setOfferInr(e.target.value)}
                  className="flex-1 min-w-44 rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] px-3 py-2 text-sm"
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleSubmitOffer()}
                  className="rounded-xl bg-[#722F37] px-4 py-2 text-xs font-semibold text-[#FFFCF6] cursor-pointer"
                >
                  Submit Offer
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleBulkRequest()}
                  className="rounded-xl border border-[#722F37]/40 bg-[#FFFCF6] px-4 py-2 text-xs font-semibold text-[#722F37] cursor-pointer"
                >
                  Request Bulk Purchase
                </button>
              </div>

              {statusMsg && (
                <div className="rounded-xl border border-[#B68B45]/50 bg-[#EDE2D4]/70 px-4 py-2.5 text-xs font-semibold text-[#26231F] flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-[#722F37]" />
                  <span>{statusMsg}</span>
                </div>
              )}
            </div>
          </div>
        </div>

        <div id="ai-assistant" className="lg:col-span-5">
          <AiAssistantWidget
            productId={prod.id}
            catalogueId={prod.catalogue_reference_id}
            currentPage="buyer-product-detail"
            contextSummaryLabel={`Product #${prod.id} — ${prod.name} (${prod.region})`}
          />
        </div>
      </div>

      {/* Related Recommendations */}
      {(allProducts.some((p) => p.id !== prod.id) || (relatedCatData?.items?.length ?? 0) > 0) && (
        <section className="space-y-4">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-[#B68B45]" />
            <h2 className="font-heritage text-2xl font-bold text-[#722F37]">Related Clothing Recommendations</h2>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
            {allProducts
              .filter((p) => p.id !== prod.id)
              .slice(0, 3)
              .map((relP) => (
                <Link
                  key={`rel-p-${relP.id}`}
                  to={`/buyer/products/${relP.id}`}
                  className="rounded-2xl border border-[#B68B45]/45 bg-[#FFFCF6] overflow-hidden hover:border-[#722F37] transition-all flex flex-col"
                >
                  <div className="h-40 bg-[#EDE2D4]">
                    {relP.images[0] ? (
                      <img src={relP.images[0].image_url} alt={relP.name} loading="lazy" className="h-full w-full object-cover" />
                    ) : (
                      <div className="h-full flex items-center justify-center text-xs text-[#722F37]">Artisan #{relP.id}</div>
                    )}
                  </div>
                  <div className="p-3 space-y-1">
                    <div className="font-heritage text-base font-bold text-[#26231F] line-clamp-1">{relP.name}</div>
                    <div className="text-xs font-bold text-[#722F37]">{formatINR(relP.asking_price_paise)}</div>
                    <div className="text-[11px] text-[#26231F]/70">{relP.region}</div>
                  </div>
                </Link>
              ))}
            {(relatedCatData?.items ?? []).slice(0, 4).map((relC) => (
              <Link
                key={`rel-c-${relC.id}`}
                to={`/buyer/catalogue/${relC.id}`}
                className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] overflow-hidden hover:border-[#722F37] transition-all flex flex-col"
              >
                <div className="h-40 bg-[#EDE2D4]">
                  <img src={relC.image_url} alt={relC.name} loading="lazy" className="h-full w-full object-contain p-1.5" />
                </div>
                <div className="p-3 space-y-1">
                  <div className="font-heritage text-base font-bold text-[#26231F] line-clamp-1">{relC.name}</div>
                  <div className="text-xs font-bold text-[#722F37]">{formatINR(relC.reference_price_paise)}</div>
                  <div className="text-[11px] text-[#26231F]/70">{relC.region}</div>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
