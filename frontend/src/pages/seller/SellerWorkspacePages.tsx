import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, Edit, ShieldCheck, Sparkles, Truck, Users, Wallet, XCircle } from "lucide-react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import {
  aiApi,
  approvalsApi,
  artisansApi,
  escrowApi,
  fingerprintsApi,
  matchesApi,
  negotiationsApi,
  ordersApi,
  productsApi,
} from "../../api/client";
import { AiAssistantWidget } from "../../components/common/AiAssistantWidget";
import { EscrowTimeline } from "../../components/common/EscrowTimeline";
import { formatINR } from "../../i18n/translations";
import { useLanguage } from "../../contexts/LanguageContext";

export function SellerAssistantPage() {
  return (
    <div className="space-y-4">
      <Link to="/seller" className="inline-flex items-center gap-1 text-sm font-semibold text-[#722F37]">
        <ArrowLeft className="h-4 w-4" /> Back to Home
      </Link>
      <AiAssistantWidget
        currentPage="seller-assistant"
        contextSummaryLabel="Seller Business & Financial Assistant"
      />
    </div>
  );
}

export function SellerProductsPage() {
  const { data: products = [], refetch } = useQuery({
    queryKey: ["seller-my-products"],
    queryFn: () => productsApi.list({ mine: true }),
    refetchInterval: 5000,
  });
  const [msg, setMsg] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editPriceInr, setEditPriceInr] = useState("");
  const [editStock, setEditStock] = useState("");
  const [editDesc, setEditDesc] = useState("");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Link to="/seller" className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] p-2 text-[#722F37]"><ArrowLeft className="h-4 w-4" /></Link>
          <h1 className="font-heritage text-3xl font-bold text-[#722F37]">My Artisan Listings</h1>
        </div>
        <Link to="/seller/products/new" className="rounded-xl bg-[#722F37] px-4 py-2.5 text-sm font-semibold text-[#FFFCF6]">
          + New Product (Voice / Photo)
        </Link>
      </div>
      {msg && <div className="rounded-xl bg-[#EDE2D4] px-4 py-2 text-xs font-semibold text-[#722F37]">{msg}</div>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {products.map((p) => (
          <div key={p.id} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 space-y-3">
            <div className="flex gap-3">
              {p.images[0] ? (
                <img src={p.images[0].image_url} alt={p.name} className="h-20 w-20 rounded-xl object-cover bg-[#EDE2D4]" />
              ) : (
                <div className="h-20 w-20 rounded-xl bg-[#EDE2D4] flex items-center justify-center text-xs text-[#722F37]">No photo</div>
              )}
              <div className="space-y-1">
                <div className="font-heritage text-xl font-bold">{p.name}</div>
                <div className="text-xs text-[#26231F]/80">
                  Ask: <strong>{formatINR(p.asking_price_paise)}</strong> • Min Permitted: {formatINR(p.minimum_permitted_price_paise)} • Stock: {p.available_stock}
                </div>
                <div className="text-xs font-semibold text-[#722F37]">Status: {p.listing_status}</div>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {p.listing_status === "draft" ? (
                <button
                  type="button"
                  onClick={async () => {
                    const card = await aiApi.voiceProposal({
                      proposed_action: "publish_listing",
                      product_id: p.id,
                      quantity: p.available_stock,
                      unit_price_paise: p.asking_price_paise,
                    });
                    await approvalsApi.approve(card.approval_id, "Artisan approved publication");
                    setMsg(`Published ${p.name}!`);
                    void refetch();
                  }}
                  className="rounded-lg bg-[#722F37] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
                >
                  Approve &amp; Publish
                </button>
              ) : p.listing_status === "published" ? (
                <button
                  type="button"
                  onClick={async () => {
                    await productsApi.update(p.id, { listing_status: "draft" });
                    setMsg(`Unpublished ${p.name} (moved back to draft).`);
                    void refetch();
                  }}
                  className="rounded-lg border border-amber-400 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-950 cursor-pointer"
                >
                  Unpublish
                </button>
              ) : null}
              <button
                type="button"
                onClick={() => {
                  if (editingId === p.id) {
                    setEditingId(null);
                  } else {
                    setEditingId(p.id);
                    setEditPriceInr(String(Math.round(p.asking_price_paise / 100)));
                    setEditStock(String(p.available_stock));
                    setEditDesc(p.description || "");
                  }
                }}
                className="inline-flex items-center gap-1 rounded-lg border border-[#722F37]/30 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] cursor-pointer"
              >
                <Edit className="h-3.5 w-3.5" /> Edit Price / Stock
              </button>
              <button
                type="button"
                onClick={async () => {
                  await productsApi.remove(p.id);
                  setMsg(`Archived ${p.name}.`);
                  void refetch();
                }}
                className="rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-900 cursor-pointer"
              >
                Archive
              </button>
              <Link to={`/verify?productId=${p.id}`} className="rounded-lg border border-[#B68B45]/50 bg-[#F7F3EA] px-3 py-1.5 text-xs font-semibold text-[#722F37]">
                Register Fingerprint
              </Link>
              <Link to={`/seller/buyers?productId=${p.id}`} className="rounded-lg border border-[#EDE2D4] px-3 py-1.5 text-xs font-semibold">
                Find Buyers
              </Link>
            </div>
            {editingId === p.id && (
              <div className="rounded-xl border border-[#B68B45]/40 bg-[#F7F3EA] p-3 space-y-2 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <label className="block">
                    <span className="font-semibold text-[#722F37]">Asking Price (INR)</span>
                    <input
                      type="number"
                      min={1}
                      value={editPriceInr}
                      onChange={(e) => setEditPriceInr(e.target.value)}
                      className="mt-0.5 w-full rounded-lg border border-[#EDE2D4] bg-white px-2.5 py-1.5"
                    />
                  </label>
                  <label className="block">
                    <span className="font-semibold text-[#722F37]">Available Stock</span>
                    <input
                      type="number"
                      min={0}
                      value={editStock}
                      onChange={(e) => setEditStock(e.target.value)}
                      className="mt-0.5 w-full rounded-lg border border-[#EDE2D4] bg-white px-2.5 py-1.5"
                    />
                  </label>
                </div>
                <label className="block">
                  <span className="font-semibold text-[#722F37]">Description</span>
                  <input
                    type="text"
                    value={editDesc}
                    onChange={(e) => setEditDesc(e.target.value)}
                    className="mt-0.5 w-full rounded-lg border border-[#EDE2D4] bg-white px-2.5 py-1.5"
                  />
                </label>
                <label className="block">
                  <span className="font-semibold text-[#722F37]">Add / Update Photograph</span>
                  <input
                    type="file"
                    accept="image/*"
                    onChange={async (e) => {
                      const f = e.target.files?.[0];
                      if (!f) return;
                      await productsApi.uploadImage(p.id, f);
                      setMsg(`Uploaded new photograph for ${p.name}!`);
                      void refetch();
                      e.target.value = "";
                    }}
                    className="mt-0.5 block w-full text-xs text-[#26231F]"
                  />
                </label>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={async () => {
                      await productsApi.update(p.id, {
                        asking_price_paise: Math.round(Number(editPriceInr) * 100),
                        available_stock: Number(editStock),
                        description: editDesc,
                      });
                      setEditingId(null);
                      setMsg(`Updated ${p.name} price/stock!`);
                      void refetch();
                    }}
                    className="rounded-lg bg-[#722F37] px-3 py-1.5 text-white font-semibold cursor-pointer"
                  >
                    Save Changes
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingId(null)}
                    className="rounded-lg border border-[#EDE2D4] bg-white px-3 py-1.5 font-semibold cursor-pointer"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export function SellerBuyersPage() {
  const [searchParams] = useSearchParams();
  const initialProductId = searchParams.get("productId") ? Number(searchParams.get("productId")) : null;
  const { data: products = [] } = useQuery({
    queryKey: ["seller-match-prods"],
    queryFn: () => productsApi.list({ mine: true }),
  });
  const [selectedProdId, setSelectedProdId] = useState<number | null>(initialProductId);
  const [matches, setMatches] = useState<Array<Record<string, unknown>>>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const pid = selectedProdId ?? products[0]?.id ?? null;

  const runMatch = async () => {
    if (!pid) return;
    setMsg(null);
    const res = await matchesApi.run(pid);
    setMatches(res);
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2">
        <Link to="/seller" className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] p-2 text-[#722F37]"><ArrowLeft className="h-4 w-4" /></Link>
        <h1 className="font-heritage text-3xl font-bold text-[#722F37]">Find Compatible Buyers</h1>
      </div>

      <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 flex flex-wrap items-center gap-3">
        <select
          value={pid ?? ""}
          onChange={(e) => setSelectedProdId(Number(e.target.value))}
          className="flex-1 min-w-52 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
        >
          {products.map((p) => (
            <option key={p.id} value={p.id}>#{p.id} — {p.name} ({formatINR(p.asking_price_paise)})</option>
          ))}
        </select>
        <button
          type="button"
          disabled={!pid}
          onClick={() => void runMatch()}
          className="inline-flex items-center gap-2 rounded-xl bg-[#722F37] px-5 py-2.5 text-sm font-semibold text-[#FFFCF6] cursor-pointer"
        >
          <Users className="h-4 w-4" /> Match Buyers Now
        </button>
      </div>

      {msg && <div className="rounded-xl bg-[#EDE2D4] px-4 py-2 text-xs font-semibold text-[#722F37]">{msg}</div>}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {matches.map((m) => (
          <div key={String(m.match_id)} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 space-y-2">
            <div className="flex justify-between items-start">
              <div>
                <div className="font-heritage text-xl font-bold">
                  {String(m.buyer_name)} {m.buyer_code ? `(${String(m.buyer_code)})` : ""}
                </div>
                <div className="text-xs text-[#26231F]/75">
                  {String(m.buyer_type)} • {String(m.location)} • {m.is_simulated ? "Simulated Buyer" : "Registered Buyer"}
                </div>
              </div>
              <span className="rounded-full bg-[#722F37] px-2.5 py-0.5 text-xs font-bold text-white">
                Score {String(m.compatibility_score)}
              </span>
            </div>
            <div className="text-xs text-[#26231F]/85">
              Status: <strong>{String(m.eligibility_status)}</strong> • Proposed Qty: {String(m.proposed_quantity)} • Est Value:{" "}
              <strong>{formatINR(Number(m.estimated_order_value_paise))}</strong>
            </div>
            <div className="text-xs text-[#26231F]/70">{String(m.explanation)}</div>
            <div className="flex gap-2 pt-1">
              <button
                type="button"
                onClick={async () => {
                  const ord = await ordersApi.create({
                    product_id: pid,
                    buyer_profile_id: Number(m.buyer_profile_id),
                    quantity: Math.max(1, Number(m.proposed_quantity || 1)),
                    unit_price_paise: Number(m.proposed_unit_price_paise || products.find((p) => p.id === pid)?.asking_price_paise),
                    simulated_buyer_accepted: Boolean(m.is_simulated),
                  });
                  setMsg(`Created order draft #${ord.order_code}. Go to Orders or Approvals to confirm.`);
                }}
                className="rounded-lg bg-[#722F37] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
              >
                Create Order Offer
              </button>
            </div>
          </div>
        ))}
      </div>

      {pid && (
        <AiAssistantWidget
          productId={pid}
          currentPage="seller-buyers"
          contextSummaryLabel={`Seller Product #${pid} — ${products.find((p) => p.id === pid)?.name || "Listing"}`}
          compact
        />
      )}
    </div>
  );
}

export function SellerNegotiationsPage() {
  const { data: negs = [], refetch } = useQuery({ queryKey: ["seller-negs"], queryFn: negotiationsApi.list });
  const [counterInr, setCounterInr] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState<string | null>(null);

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2">
        <Link to="/seller" className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] p-2 text-[#722F37]"><ArrowLeft className="h-4 w-4" /></Link>
        <h1 className="font-heritage text-3xl font-bold text-[#722F37]">Buyer Negotiations</h1>
      </div>
      {msg && <div className="rounded-xl bg-[#EDE2D4] px-4 py-2 text-xs font-semibold text-[#722F37]">{msg}</div>}
      <div className="space-y-4">
        {negs.map((n) => {
          const nid = Number(n.id);
          return (
            <div key={nid} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 space-y-3">
              <div className="flex flex-wrap justify-between gap-2">
                <div>
                  <div className="font-heritage text-xl font-bold">Negotiation #{nid} (Product #{String(n.product_id)})</div>
                  <div className="text-xs text-[#26231F]/75">
                    Qty: {String(n.requested_quantity)} • Current: {formatINR(Number(n.current_unit_price_paise))} • Status: <strong>{String(n.status)}</strong>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <input
                    type="number"
                    placeholder="Counter INR"
                    value={counterInr[nid] || ""}
                    onChange={(e) => setCounterInr({ ...counterInr, [nid]: e.target.value })}
                    className="w-28 rounded-lg border border-[#EDE2D4] bg-[#F7F3EA] px-2.5 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        await negotiationsApi.counter(nid, {
                          offered_quantity: Number(n.requested_quantity),
                          unit_price_paise: Math.round(Number(counterInr[nid]) * 100),
                        });
                        setMsg("Counteroffer recorded.");
                        void refetch();
                      } catch (e) {
                        setMsg(e instanceof Error ? e.message : "Counteroffer violates floor");
                      }
                    }}
                    className="rounded-lg border border-[#722F37]/40 bg-[#F7F3EA] px-3 py-1.5 text-xs font-semibold text-[#722F37] cursor-pointer"
                  >
                    Counteroffer
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        const card = await negotiationsApi.requestAcceptance(nid);
                        setMsg(`Approval card #${card.approval_id} created! Review it in Approvals.`);
                      } catch (e) {
                        setMsg(e instanceof Error ? e.message : "Cannot accept below floor");
                      }
                    }}
                    className="rounded-lg bg-[#722F37] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
                  >
                    Accept Offer (Approval Card)
                  </button>
                  {String(n.status) === "accepted" && (
                    <button
                      type="button"
                      onClick={async () => {
                        const ord = await ordersApi.create({
                          product_id: Number(n.product_id),
                          buyer_profile_id: Number(n.buyer_profile_id),
                          negotiation_id: nid,
                          quantity: Number(n.agreed_quantity || n.requested_quantity),
                          unit_price_paise: Number(n.agreed_unit_price_paise || n.current_unit_price_paise),
                          simulated_buyer_accepted: Boolean(n.is_simulated),
                        });
                        setMsg(`Created order draft #${ord.order_code} from agreed terms! Go to Orders to confirm.`);
                        void refetch();
                      }}
                      className="rounded-lg bg-emerald-800 px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
                    >
                      Create Order
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function SellerOrdersPage() {
  const { data: orders = [], refetch } = useQuery({
    queryKey: ["seller-orders"],
    queryFn: ordersApi.list,
    refetchInterval: 5000,
  });
  const { data: fps = [] } = useQuery({ queryKey: ["seller-fps"], queryFn: fingerprintsApi.list });
  const [awbById, setAwbById] = useState<Record<number, string>>({});
  const [fpById, setFpById] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState<string | null>(null);

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2">
        <Link to="/seller" className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] p-2 text-[#722F37]"><ArrowLeft className="h-4 w-4" /></Link>
        <h1 className="font-heritage text-3xl font-bold text-[#722F37]">My Orders &amp; Dispatch</h1>
      </div>
      {msg && <div className="rounded-xl bg-[#EDE2D4] px-4 py-2 text-xs font-semibold text-[#722F37]">{msg}</div>}
      <div className="space-y-4">
        {orders.map((o) => (
          <div key={o.id} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 space-y-3">
            <div className="flex flex-wrap justify-between gap-2">
              <div>
                <div className="font-heritage text-xl font-bold">
                  {o.product_name || `Product #${o.product_id}`} ({o.order_code})
                </div>
                <div className="text-xs text-[#26231F]/80">
                  Qty: {o.quantity} • Total: <strong>{formatINR(o.total_value_paise)}</strong> • Status: <strong>{o.status}</strong> • Escrow: <strong>{o.escrow_status || "NONE"}</strong>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {o.status === "DRAFT" && (
                  <button
                    type="button"
                    onClick={async () => {
                      if (o.is_simulated && !o.buyer_accepted) {
                        await ordersApi.acceptSimulated(o.id);
                      }
                      const card = await ordersApi.requestConfirmation(o.id);
                      await approvalsApi.approve(card.approval_id, "Artisan confirmed order");
                      setMsg(`Order ${o.order_code} confirmed!`);
                      void refetch();
                    }}
                    className="rounded-xl bg-[#722F37] px-3.5 py-2 text-xs font-semibold text-white cursor-pointer"
                  >
                    Confirm Order
                  </button>
                )}
                {o.escrow_id && (
                  <Link to={`/seller/escrow/${o.escrow_id}`} className="rounded-xl border border-[#722F37]/40 bg-[#F7F3EA] px-3.5 py-2 text-xs font-semibold text-[#722F37]">
                    Milestone Evidence &amp; Escrow
                  </Link>
                )}
              </div>
            </div>

            {o.escrow_id &&
              o.escrow_status !== "AWAITING_FUNDING" &&
              (!o.delivery_status || o.delivery_status === "PENDING" || o.delivery_status === "NOT_DISPATCHED") && (() => {
                const matchingFps = fps.filter((f) => Number(f.product_id) === o.product_id);
                const selectedFpVal = fpById[o.id] ?? (matchingFps[0] ? String(matchingFps[0].fingerprint_id) : "");
                return (
              <div className="border-t border-[#EDE2D4] pt-3 flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  placeholder="Tracking / AWB Ref"
                  value={awbById[o.id] || ""}
                  onChange={(e) => setAwbById({ ...awbById, [o.id]: e.target.value })}
                  className="rounded-lg border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-1.5 text-xs"
                />
                <select
                  aria-label="Attach Fabric Fingerprint"
                  value={selectedFpVal}
                  onChange={(e) => setFpById({ ...fpById, [o.id]: e.target.value })}
                  className="rounded-lg border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-1.5 text-xs"
                >
                  <option value="">Attach Fabric Fingerprint...</option>
                  {matchingFps.map((f) => (
                    <option key={String(f.fingerprint_id)} value={String(f.fingerprint_id)}>
                      FP #{String(f.fingerprint_id)} — {String(f.piece_code)}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await ordersApi.dispatch(o.id, {
                        shipping_reference: awbById[o.id] || `INDPOST-${o.id}`,
                        courier_name: "India Post Speed Post",
                        expected_delivery_date: "5-7 days",
                        final_product_evidence_note: "Dispatched by artisan",
                        fingerprint_id: selectedFpVal ? Number(selectedFpVal) : null,
                      });
                      setMsg(`Dispatched ${o.order_code}!`);
                      void refetch();
                    } catch (e) {
                      setMsg(e instanceof Error ? e.message : "Dispatch failed");
                    }
                  }}
                  className="inline-flex items-center gap-1 rounded-lg bg-[#722F37] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
                >
                  <Truck className="h-3.5 w-3.5" /> Dispatch Order
                </button>
              </div>
                );
              })()}
          </div>
        ))}
      </div>
    </div>
  );
}

export function SellerApprovalsPage() {
  const { language, languageName } = useLanguage();
  const { data: approvals = [], refetch } = useQuery({ queryKey: ["seller-approvals"], queryFn: approvalsApi.list });
  const [explanations, setExplanations] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState<string | null>(null);

  const explainInLanguage = async (card: (typeof approvals)[number]) => {
    try {
      const res = await aiApi.chat({
        message:
          `Explain this approval card simply in ${languageName} using short clear sentences: ` +
          `Action=${card.approval_type}, ProductID=${card.product_id}, Qty=${card.proposed_quantity}, ` +
          `UnitPrice=${formatINR(card.proposed_unit_price_paise)}, Total=${formatINR(card.proposed_total_value_paise)}, ` +
          `Conditions="${card.conditions}". Never invent changes.`,
        language,
        product_id: card.product_id,
      });
      setExplanations((p) => ({ ...p, [card.approval_id]: res.reply }));
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "AI explanation unavailable");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2">
        <Link to="/seller" className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] p-2 text-[#722F37]"><ArrowLeft className="h-4 w-4" /></Link>
        <h1 className="font-heritage text-3xl font-bold text-[#722F37]">My Pending &amp; Past Approvals</h1>
      </div>
      {msg && <div className="rounded-xl bg-[#EDE2D4] px-4 py-2 text-xs font-semibold text-[#722F37]">{msg}</div>}
      <div className="space-y-4">
        {approvals.map((c) => (
          <div key={c.approval_id} className="rounded-3xl border-2 border-[#B68B45]/45 bg-[#FFFCF6] p-5 space-y-3">
            <div className="flex flex-wrap justify-between gap-2">
              <div>
                <div className="text-xs font-bold uppercase text-[#B68B45]">{c.approval_type.replace(/_/g, " ")}</div>
                <h2 className="font-heritage text-2xl font-bold text-[#26231F]">{c.summary}</h2>
              </div>
              <span className="rounded-full bg-[#EDE2D4] px-3 py-1 text-xs font-bold text-[#722F37] self-start">
                {c.status}
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs bg-[#F7F3EA] rounded-xl p-3">
              <div><strong>Product:</strong> #{c.product_id ?? "-"}</div>
              <div><strong>Buyer Profile:</strong> #{c.buyer_profile_id ?? "-"}</div>
              <div><strong>Quantity:</strong> {c.proposed_quantity}</div>
              <div><strong>Total:</strong> {formatINR(c.proposed_total_value_paise)} ({formatINR(c.proposed_unit_price_paise)}/unit)</div>
              <div className="col-span-full text-[#26231F]/80"><strong>Conditions:</strong> {c.conditions || "Standard WeaveID terms"}</div>
            </div>

            {explanations[c.approval_id] && (
              <div className="rounded-xl border border-[#B68B45]/40 bg-[#EDE2D4]/40 p-3 text-xs text-[#26231F]">
                {explanations[c.approval_id]}
              </div>
            )}

            <div className="flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={() => void explainInLanguage(c)}
                className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-[#B68B45] bg-[#F7F3EA] px-4 text-xs font-semibold text-[#722F37] cursor-pointer"
              >
                <Sparkles className="h-4 w-4" /> Explain in My Language
              </button>

              {c.status === "PENDING_APPROVAL" && (
                <>
                  <button
                    type="button"
                    onClick={async () => {
                      await approvalsApi.approve(c.approval_id, "Artisan approved via UI");
                      setMsg(`Approval #${c.approval_id} executed cleanly.`);
                      void refetch();
                    }}
                    className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-emerald-800 px-5 text-sm font-semibold text-white cursor-pointer"
                  >
                    <CheckCircle2 className="h-4 w-4" /> Approve
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await approvalsApi.reject(c.approval_id, "Artisan rejected proposal");
                      void refetch();
                    }}
                    className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-red-800 px-5 text-sm font-semibold text-white cursor-pointer"
                  >
                    <XCircle className="h-4 w-4" /> Reject
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await approvalsApi.requestChanges(c.approval_id, "Artisan requested changes");
                      void refetch();
                    }}
                    className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-[#722F37] bg-[#FFFCF6] px-4 text-sm font-semibold text-[#722F37] cursor-pointer"
                  >
                    <Edit className="h-4 w-4" /> Change
                  </button>
                </>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function SellerMoneyPage() {
  const { language, languageName } = useLanguage();
  const { data: earnings } = useQuery({ queryKey: ["seller-earnings"], queryFn: artisansApi.earnings });
  const [aiNote, setAiNote] = useState<string | null>(null);

  const received = Number(earnings?.total_released_paise ?? 0);
  const pending = Number(earnings?.total_pending_held_paise ?? 0);
  const totalEnt = Number(earnings?.total_entitlement_paise ?? 0);
  const escrows = (earnings?.escrows as Array<Record<string, unknown>>) || [];

  const askAiMoney = async () => {
    const res = await aiApi.voiceFinancialQuery({
      question: `Explain how much money I have received, how much is waiting in escrow, and my next milestone in simple ${languageName}.`,
      language,
    });
    setAiNote(`${res.answer} (${res.disclaimer})`);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-2">
          <Link to="/seller" className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] p-2 text-[#722F37]"><ArrowLeft className="h-4 w-4" /></Link>
          <h1 className="font-heritage text-3xl font-bold text-[#722F37]">My Money (Simulated Escrow Earnings)</h1>
        </div>
        <button
          type="button"
          onClick={() => void askAiMoney()}
          className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-[#722F37] px-4 py-2 text-sm font-semibold text-[#FFFCF6] cursor-pointer"
        >
          <Wallet className="h-4 w-4" /> Ask AI About My Money
        </button>
      </div>

      <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-medium text-amber-950">
        All amounts shown below come directly from WeaveID&apos;s simulated milestone escrow database (`is_simulated=true`). No real bank payout has been sent.
      </div>

      {aiNote && (
        <div className="rounded-2xl border border-[#B68B45]/50 bg-[#FFFCF6] p-4 text-sm text-[#26231F]">
          <div className="text-xs font-bold text-[#722F37] mb-1">WeaveID AI Money Explanation</div>
          {aiNote}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="rounded-2xl border border-emerald-300 bg-[#FFFCF6] p-5">
          <div className="text-xs font-semibold text-emerald-800 uppercase">Money Received</div>
          <div className="mt-1 text-3xl font-bold text-emerald-900">{formatINR(received)}</div>
        </div>
        <div className="rounded-2xl border border-[#B68B45]/50 bg-[#FFFCF6] p-5">
          <div className="text-xs font-semibold text-[#722F37] uppercase">Money Still Held in Escrow</div>
          <div className="mt-1 text-3xl font-bold text-[#722F37]">{formatINR(pending)}</div>
        </div>
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5">
          <div className="text-xs font-semibold text-[#26231F]/70 uppercase">Total Artisan Entitlement (Net)</div>
          <div className="mt-1 text-3xl font-bold text-[#26231F]">{formatINR(totalEnt)}</div>
          <div className="text-xs text-[#26231F]/65 mt-1">Active Escrows: {String(earnings?.total_orders_with_escrow ?? 0)}</div>
        </div>
      </div>

      {/* Simple Milestone Progress Bars */}
      <div className="space-y-3">
        {escrows.map((e) => {
          const ms = (e.milestones as Array<Record<string, unknown>>) || [];
          return (
            <div key={String(e.id)} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 space-y-3">
              <div className="flex justify-between items-center">
                <div className="font-heritage text-xl font-bold text-[#722F37]">
                  Escrow #{String(e.id)} (Order #{String(e.order_id)}) — {String(e.status)}
                </div>
                <Link to={`/seller/escrow/${String(e.id)}`} className="text-xs font-semibold text-[#722F37] underline">
                  Open Timeline
                </Link>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {ms.map((m) => (
                  <div
                    key={String(m.id)}
                    className={`rounded-xl border p-3 text-xs ${
                      m.release_status === "RELEASED" ? "border-emerald-300 bg-emerald-50" : "border-[#EDE2D4] bg-[#F7F3EA]"
                    }`}
                  >
                    <div className="font-bold">{String(m.milestone_name)}</div>
                    <div className="text-sm font-bold text-[#722F37] mt-0.5">{formatINR(Number(m.amount_paise))}</div>
                    <div className="mt-1 text-[11px]">{String(m.status)}</div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function SellerEscrowPage() {
  const { id } = useParams();
  const escrowId = Number(id);
  const { data: escrow, refetch } = useQuery({
    queryKey: ["seller-escrow", escrowId],
    queryFn: () => escrowApi.get(escrowId),
    enabled: Number.isFinite(escrowId),
  });
  if (!escrow) return <div className="p-6 text-sm text-[#722F37]">Loading escrow timeline...</div>;
  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2">
        <Link to="/seller/money" className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] p-2 text-[#722F37]"><ArrowLeft className="h-4 w-4" /></Link>
        <h1 className="font-heritage text-3xl font-bold text-[#722F37]">Escrow #{escrow.id} (Order #{escrow.order_id})</h1>
      </div>
      <EscrowTimeline escrow={escrow} userRole="artisan" onRefresh={() => void refetch()} />
      <AiAssistantWidget
        orderId={escrow.order_id}
        escrowId={escrow.id}
        currentPage="seller-escrow-detail"
        contextSummaryLabel={`Seller Escrow #${escrow.id} · Order #${escrow.order_id}`}
        compact
      />
    </div>
  );
}

export function SellerProfilePage() {
  const { data: me, refetch } = useQuery({ queryKey: ["seller-profile"], queryFn: artisansApi.me });
  const [spec, setSpec] = useState("");
  const [village, setVillage] = useState("");
  const [saved, setSaved] = useState(false);

  if (!me) return <div className="p-6 text-sm text-[#722F37]">Loading artisan profile...</div>;

  return (
    <div className="max-w-2xl mx-auto rounded-3xl border border-[#EDE2D4] bg-[#FFFCF6] p-6 space-y-4">
      <div className="flex items-center gap-2">
        <ShieldCheck className="h-6 w-6 text-[#722F37]" />
        <h1 className="font-heritage text-3xl font-bold text-[#722F37]">Artisan Profile</h1>
      </div>
      <div className="text-sm space-y-1">
        <div><strong>Weaver Name:</strong> {String(me.display_name)}</div>
        <div><strong>Specialization:</strong> {String(me.textile_specialization)} | <strong>Village/Town:</strong> {String(me.village_or_town)}, {String(me.state)}</div>
      </div>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          await artisansApi.updateMe({ ...(spec ? { textile_specialization: spec } : {}), ...(village ? { village_or_town: village } : {}) });
          setSaved(true);
          void refetch();
        }}
        className="space-y-3 border-t border-[#EDE2D4] pt-4"
      >
        <input value={spec} onChange={(e) => setSpec(e.target.value)} placeholder="Update textile specialization (e.g. Sambalpuri Ikat)" className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" />
        <input value={village} onChange={(e) => setVillage(e.target.value)} placeholder="Update village or cluster town" className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" />
        <button type="submit" className="rounded-xl bg-[#722F37] px-5 py-2 text-sm font-semibold text-[#FFFCF6] cursor-pointer">
          Save Artisan Profile
        </button>
        {saved && <span className="ml-3 text-xs font-semibold text-emerald-800">Saved cleanly</span>}
      </form>
    </div>
  );
}
