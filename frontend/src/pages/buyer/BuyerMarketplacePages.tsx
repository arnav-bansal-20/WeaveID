import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, ShieldCheck, ShoppingBag, Trash2 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  buyersApi,
  disputesApi,
  escrowApi,
  negotiationsApi,
  ordersApi,
} from "../../api/client";
import { AiAssistantWidget } from "../../components/common/AiAssistantWidget";
import { EscrowTimeline } from "../../components/common/EscrowTimeline";
import { ImageUploadControl } from "../../components/common/ImageUploadControl";
import { useCart } from "../../contexts/CartContext";
import { formatINR } from "../../i18n/translations";

export function BuyerAssistantPage() {
  return (
    <div className="max-w-4xl mx-auto space-y-4">
      <div>
        <h1 className="font-heritage text-3xl font-bold text-[#722F37]">
          Buyer AI Shopping &amp; Fabric Photo Assistant
        </h1>
        <p className="text-sm text-[#26231F]/80">
          Speak in Indian languages, upload clothing photographs, compare styles, check order/escrow status, or ask about verification steps.
        </p>
      </div>
      <AiAssistantWidget
        currentPage="buyer-assistant"
        contextSummaryLabel="Buyer Shopping & Order Assistant"
      />
    </div>
  );
}

export function BuyerCartPage() {
  const { items, updateQty, removeItem, clearCart, totalPaise } = useCart();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const checkoutAll = async () => {
    if (!items.length) return;
    setBusy(true);
    setErr(null);
    try {
      let lastOrderId: number | null = null;
      for (const item of [...items]) {
        const ord = await ordersApi.create({
          product_id: item.product.id,
          quantity: item.quantity,
          unit_price_paise: item.product.asking_price_paise,
        });
        removeItem(item.product.id);
        lastOrderId = ord.id;
      }
      if (items.length === 1 && lastOrderId !== null) {
        navigate(`/buyer/orders/${lastOrderId}`);
      } else {
        navigate("/buyer/orders");
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not initiate order");
    } finally {
      setBusy(false);
    }
  };

  const checkoutSingle = async (item: (typeof items)[number]) => {
    setBusy(true);
    setErr(null);
    try {
      const ord = await ordersApi.create({
        product_id: item.product.id,
        quantity: item.quantity,
        unit_price_paise: item.product.asking_price_paise,
      });
      removeItem(item.product.id);
      navigate(`/buyer/orders/${ord.id}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not initiate order");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="font-heritage text-3xl font-bold text-[#722F37]">Shopping Cart</h1>
        {items.length > 0 && (
          <button type="button" onClick={clearCart} className="text-xs font-semibold text-red-800 underline cursor-pointer">
            Clear Cart
          </button>
        )}
      </div>

      {items.length === 0 ? (
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-8 text-center space-y-3">
          <div className="text-sm text-[#26231F]/80">Your cart is empty.</div>
          <Link to="/buyer/catalogue" className="inline-block rounded-xl bg-[#722F37] px-5 py-2.5 text-sm font-semibold text-[#FFFCF6]">
            Browse Marketplace
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((it) => (
            <div key={it.product.id} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 flex flex-wrap items-center justify-between gap-4">
              <div>
                <Link to={`/buyer/products/${it.product.id}`} className="font-heritage text-xl font-bold text-[#26231F] hover:text-[#722F37]">
                  {it.product.name}
                </Link>
                <div className="text-xs text-[#26231F]/70">{formatINR(it.product.asking_price_paise)} each</div>
              </div>
              <div className="flex items-center gap-3">
                <input
                  type="number"
                  min={1}
                  max={Math.max(1, it.product.available_stock)}
                  value={it.quantity}
                  onChange={(e) => updateQty(it.product.id, Number(e.target.value))}
                  className="w-16 rounded-lg border border-[#EDE2D4] bg-[#F7F3EA] px-2 py-1 text-sm"
                />
                <span className="font-bold text-[#722F37]">{formatINR(it.quantity * it.product.asking_price_paise)}</span>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void checkoutSingle(it)}
                  className="rounded-lg border border-[#722F37]/40 bg-[#F7F3EA] px-2.5 py-1 text-xs font-semibold text-[#722F37] cursor-pointer"
                >
                  Order Item
                </button>
                <button type="button" aria-label={`Remove ${it.product.name}`} onClick={() => removeItem(it.product.id)} className="text-red-700 cursor-pointer">
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
          {err && <div className="rounded-xl bg-red-50 p-3 text-xs text-red-800">{err}</div>}
          <div className="rounded-2xl border border-[#B68B45]/40 bg-[#FFFCF6] p-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs text-[#26231F]/70">Total Estimated Order Value</div>
              <div className="text-2xl font-bold text-[#722F37]">{formatINR(totalPaise)}</div>
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => void checkoutAll()}
              className="inline-flex items-center gap-2 rounded-xl bg-[#722F37] px-6 py-3 text-sm font-semibold text-[#FFFCF6] cursor-pointer"
            >
              <ShoppingBag className="h-4 w-4" /> Initiate Order Checkout ({items.length})
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export function BuyerRequirementsPage() {
  const { data: reqs = [], refetch } = useQuery({ queryKey: ["buyer-reqs"], queryFn: buyersApi.requirements });
  const [cat, setCat] = useState("Sambalpuri Ikat Saree");
  const [style, setStyle] = useState("Sambalpuri Ikat");
  const [fabric, setFabric] = useState("Cotton");
  const [bMin, setBMin] = useState("3000");
  const [bMax, setBMax] = useState("4500");
  const [qMin, setQMin] = useState("5");
  const [qMax, setQMax] = useState("20");

  const addReq = async (e: React.FormEvent) => {
    e.preventDefault();
    await buyersApi.createRequirement({
      product_category: cat,
      textile_style: style,
      fabric_preference: fabric,
      budget_min_paise: Number(bMin) * 100,
      budget_max_paise: Number(bMax) * 100,
      quantity_min: Number(qMin),
      quantity_max: Number(qMax),
    });
    await refetch();
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <h1 className="font-heritage text-3xl font-bold text-[#722F37]">Bulk &amp; Custom Textile Requirements</h1>
      <form onSubmit={(e) => void addReq(e)} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <input value={cat} onChange={(e) => setCat(e.target.value)} placeholder="Category" className="rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" required />
        <input value={style} onChange={(e) => setStyle(e.target.value)} placeholder="Style" className="rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" />
        <input value={fabric} onChange={(e) => setFabric(e.target.value)} placeholder="Fabric" className="rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" />
        <input type="number" value={bMin} onChange={(e) => setBMin(e.target.value)} placeholder="Min Budget INR" className="rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" />
        <input type="number" value={bMax} onChange={(e) => setBMax(e.target.value)} placeholder="Max Budget INR" className="rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" />
        <div className="flex gap-2">
          <input type="number" value={qMin} onChange={(e) => setQMin(e.target.value)} className="w-20 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-2 py-2 text-sm" />
          <input type="number" value={qMax} onChange={(e) => setQMax(e.target.value)} className="w-20 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-2 py-2 text-sm" />
          <button type="submit" className="flex-1 rounded-xl bg-[#722F37] px-3 py-2 text-xs font-semibold text-[#FFFCF6] cursor-pointer">
            Save Request
          </button>
        </div>
      </form>

      <div className="space-y-3">
        {reqs.map((r) => (
          <div key={String(r.id)} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 flex items-center justify-between">
            <div>
              <div className="font-semibold text-[#26231F]">{String(r.product_category)} ({String(r.textile_style)})</div>
              <div className="text-xs text-[#26231F]/75">
                {formatINR(Number(r.budget_min_paise))}–{formatINR(Number(r.budget_max_paise))} • Qty {String(r.quantity_min)}–{String(r.quantity_max)}
              </div>
            </div>
            <button
              type="button"
              onClick={async () => {
                await buyersApi.deleteRequirement(Number(r.id));
                void refetch();
              }}
              className="text-xs font-semibold text-red-700 underline cursor-pointer"
            >
              Delete
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

export function BuyerNegotiationsPage() {
  const navigate = useNavigate();
  const { data: negs = [], refetch } = useQuery({ queryKey: ["buyer-negs"], queryFn: negotiationsApi.list });
  const [priceById, setPriceById] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState<string | null>(null);

  return (
    <div className="max-w-5xl mx-auto space-y-5">
      <h1 className="font-heritage text-3xl font-bold text-[#722F37]">My Negotiations &amp; Offers</h1>
      {msg && <div className="rounded-xl bg-[#EDE2D4] px-4 py-2 text-xs font-semibold text-[#722F37]">{msg}</div>}
      {negs.length === 0 ? (
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-8 text-center text-sm text-[#26231F]/75">
          No negotiations started yet. Visit any Artisan Product page to submit an offer.
        </div>
      ) : (
        <div className="space-y-4">
          {negs.map((n) => {
            const nid = Number(n.id);
            const offers = (n.offers as Array<Record<string, unknown>>) || [];
            const negStatus = String(n.status);
            return (
              <div key={nid} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 space-y-3">
                <div className="flex flex-wrap justify-between gap-2">
                  <div>
                    <div className="font-heritage text-xl font-bold">
                      Negotiation #{nid} (Product #{String(n.product_id)})
                    </div>
                    <div className="text-xs text-[#26231F]/75">
                      Qty: {String(n.agreed_quantity || n.requested_quantity)} • Current: {formatINR(Number(n.agreed_unit_price_paise || n.current_unit_price_paise))} • Status: <strong>{negStatus}</strong>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {(negStatus === "open" || negStatus === "countered") && (
                      <>
                        <input
                          type="number"
                          placeholder="New offer INR"
                          value={priceById[nid] || ""}
                          onChange={(e) => setPriceById({ ...priceById, [nid]: e.target.value })}
                          className="w-32 rounded-lg border border-[#EDE2D4] bg-[#F7F3EA] px-2.5 py-1.5 text-xs"
                        />
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              const paise = Math.round(Number(priceById[nid]) * 100);
                              const res = await negotiationsApi.offer(nid, {
                                offered_quantity: Number(n.requested_quantity),
                                unit_price_paise: paise,
                              });
                              setMsg(`Offer submitted: ${String(res.offer_status)}`);
                              void refetch();
                            } catch (e) {
                              setMsg(e instanceof Error ? e.message : "Offer rejected");
                            }
                          }}
                          className="rounded-lg bg-[#722F37] px-3 py-1.5 text-xs font-semibold text-[#FFFCF6] cursor-pointer"
                        >
                          Send Offer
                        </button>
                      </>
                    )}
                    {negStatus === "accepted" && (
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            const ord = await ordersApi.create({
                              product_id: Number(n.product_id),
                              negotiation_id: nid,
                              quantity: Number(n.agreed_quantity || n.requested_quantity),
                              unit_price_paise: Number(n.agreed_unit_price_paise || n.current_unit_price_paise),
                            });
                            navigate(`/buyer/orders/${ord.id}`);
                          } catch (e) {
                            setMsg(e instanceof Error ? e.message : "Could not create order from negotiation");
                          }
                        }}
                        className="rounded-lg bg-emerald-800 px-3.5 py-1.5 text-xs font-semibold text-white cursor-pointer"
                      >
                        Create Order from Agreed Offer
                      </button>
                    )}
                  </div>
                </div>
                <div className="space-y-1 text-xs border-t border-[#EDE2D4] pt-2">
                  {offers.map((o) => (
                    <div key={String(o.offer_id)} className="flex justify-between text-[#26231F]/80">
                      <span>{String(o.offering_party)} • {formatINR(Number(o.unit_price_paise))}</span>
                      <span className="font-semibold">{String(o.offer_status)}</span>
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function BuyerOrdersPage() {
  const { data: orders = [], refetch } = useQuery({ queryKey: ["buyer-orders"], queryFn: ordersApi.list });
  const [msg, setMsg] = useState<string | null>(null);

  return (
    <div className="space-y-5">
      <h1 className="font-heritage text-3xl font-bold text-[#722F37]">My Orders &amp; Delivery Protection</h1>
      {msg && <div className="rounded-xl bg-[#EDE2D4] px-4 py-2 text-xs font-semibold text-[#722F37]">{msg}</div>}
      {orders.length === 0 ? (
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-8 text-center text-sm text-[#26231F]/75">
          No orders yet.
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((o) => (
            <div key={o.id} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-4">
                {o.product_image_url ? (
                  <img src={o.product_image_url} alt={o.product_name || ""} className="h-20 w-20 rounded-xl object-cover bg-[#EDE2D4]" />
                ) : (
                  <div className="h-20 w-20 rounded-xl bg-[#EDE2D4] flex items-center justify-center text-xs text-[#722F37]">
                    Order #{o.id}
                  </div>
                )}
                <div className="space-y-1">
                  <div className="font-heritage text-xl font-bold text-[#26231F]">
                    {o.product_name || `Product #${o.product_id}`} <span className="text-xs font-mono text-[#722F37]">({o.order_code})</span>
                  </div>
                  <div className="text-xs text-[#26231F]/80">
                    Qty: {o.quantity} • Total: <strong>{formatINR(o.total_value_paise)}</strong> • Order: <strong>{o.status}</strong>
                  </div>
                  <div className="text-xs text-[#26231F]/70">
                    Escrow: <strong>{o.escrow_status || "NOT CREATED"}</strong> • Delivery: <strong>{o.delivery_status || "PENDING"}</strong> • Fabric Verification: <strong>{o.verification_status || "PENDING"}</strong>
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {o.status === "CONFIRMED" && !o.escrow_id && (
                  <button
                    type="button"
                    onClick={async () => {
                      await escrowApi.createForOrder(o.id);
                      setMsg(`Simulated escrow created for ${o.order_code}.`);
                      void refetch();
                    }}
                    className="rounded-xl bg-[#722F37] px-3.5 py-2 text-xs font-semibold text-[#FFFCF6] cursor-pointer"
                  >
                    Create Escrow
                  </button>
                )}

                {o.escrow_id && (
                  <Link
                    to={`/buyer/escrow/${o.escrow_id}`}
                    className="rounded-xl border border-[#722F37]/40 bg-[#F7F3EA] px-3.5 py-2 text-xs font-semibold text-[#722F37]"
                  >
                    Escrow Timeline
                  </Link>
                )}

                {(o.delivery_status === "DISPATCHED" || o.delivery_status === "RECEIPT_CONFIRMED" || o.registered_fingerprint_id) && (
                  <Link
                    to={`/verify?orderId=${o.id}${o.registered_fingerprint_id ? `&fingerprintId=${o.registered_fingerprint_id}` : ""}`}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#722F37] px-4 py-2 text-xs font-semibold text-[#FFFCF6] hover:bg-[#5A2229]"
                  >
                    <ShieldCheck className="h-4 w-4" /> Verify Received Cloth
                  </Link>
                )}

                <Link
                  to={`/buyer/orders/${o.id}`}
                  className="rounded-xl border border-[#EDE2D4] px-3 py-2 text-xs font-semibold text-[#26231F]"
                >
                  Details
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function BuyerOrderDetailPage() {
  const { id } = useParams();
  const orderId = Number(id);
  const [actionFeedback, setActionFeedback] = useState<string | null>(null);
  const { data: order, refetch: refetchOrder } = useQuery({
    queryKey: ["buyer-order", orderId],
    queryFn: () => ordersApi.get(orderId),
    enabled: Number.isFinite(orderId),
  });
  const { data: escrow, refetch: refetchEscrow } = useQuery({
    queryKey: ["buyer-order-escrow", orderId],
    queryFn: () => escrowApi.getForOrder(orderId).catch(() => null),
    enabled: Number.isFinite(orderId) && Boolean(order?.escrow_id),
  });
  const { data: delivery, refetch: refetchDelivery } = useQuery({
    queryKey: ["buyer-order-delivery", orderId],
    queryFn: () => ordersApi.delivery(orderId).catch(() => null),
    enabled:
      Number.isFinite(orderId) &&
      Boolean(order?.delivery_status && order.delivery_status !== "PENDING" && order.delivery_status !== "NOT_DISPATCHED"),
  });

  if (!order) return <div className="p-6 text-sm text-[#722F37]">Loading order...</div>;

  const receiptConfirmed = Boolean(delivery?.receipt_confirmed);
  const deliveryAccepted = Boolean(delivery?.delivery_accepted);
  const hasDispatched = Boolean(delivery?.dispatch_date) || order.delivery_status === "DISPATCHED" || order.delivery_status === "RECEIPT_CONFIRMED";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heritage text-3xl font-bold text-[#722F37]">
            Order {order.order_code} — {order.product_name || `Product #${order.product_id}`}
          </h1>
          <div className="text-sm text-[#26231F]/80">
            Status: <strong>{order.status}</strong> • Total: <strong>{formatINR(order.total_value_paise)}</strong> • Delivery:{" "}
            <strong>{order.delivery_status || "PENDING"}</strong>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {hasDispatched && !receiptConfirmed && (
            <button
              type="button"
              onClick={async () => {
                try {
                  await ordersApi.confirmReceipt(order.id);
                  setActionFeedback("Parcel receipt confirmed. Please verify the cloth photograph before final payout.");
                  void refetchDelivery();
                  void refetchOrder();
                } catch (e) {
                  setActionFeedback(e instanceof Error ? e.message : "Could not confirm receipt");
                }
              }}
              className="inline-flex items-center gap-2 rounded-xl border border-[#722F37] bg-[#FFFCF6] px-4 py-2.5 text-sm font-semibold text-[#722F37] cursor-pointer"
            >
              <CheckCircle2 className="h-4 w-4" /> Confirm Receipt of Cloth
            </button>
          )}
          {(hasDispatched || order.registered_fingerprint_id) && (
            <Link
              to={`/verify?orderId=${order.id}${order.registered_fingerprint_id ? `&fingerprintId=${order.registered_fingerprint_id}` : ""}`}
              className="inline-flex items-center gap-2 rounded-xl bg-[#722F37] px-4 py-2.5 text-sm font-semibold text-[#FFFCF6]"
            >
              <ShieldCheck className="h-4 w-4" /> Verify Received Cloth
            </Link>
          )}
        </div>
      </div>

      {actionFeedback && (
        <div className="rounded-xl bg-[#EDE2D4] px-4 py-2.5 text-xs font-semibold text-[#722F37]">
          {actionFeedback}
        </div>
      )}

      {delivery && (
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="space-y-1">
            <div>
              <strong>Courier:</strong> {String(delivery.courier_name || "Pending")} •{" "}
              <strong>Tracking Ref:</strong> {String(delivery.shipping_reference || "Pending")}
            </div>
            <div>
              <strong>Receipt Confirmed:</strong> {receiptConfirmed ? "Yes" : "No"} •{" "}
              <strong>Verification Status:</strong> {String(delivery.verification_status || "PENDING")} •{" "}
              <strong>Delivery Accepted:</strong> {deliveryAccepted ? "Yes" : "No"}
            </div>
          </div>
          {receiptConfirmed && String(delivery.verification_status) === "MATCH" && !deliveryAccepted && (
            <button
              type="button"
              onClick={async () => {
                await ordersApi.acceptDelivery(order.id, false, "");
                setActionFeedback("Delivery accepted! Milestone 3 can now be approved.");
                void refetchDelivery();
                void refetchEscrow();
                void refetchOrder();
              }}
              className="rounded-xl bg-emerald-800 px-4 py-2 text-xs font-semibold text-white cursor-pointer"
            >
              Accept Delivery
            </button>
          )}
        </div>
      )}

      {escrow ? (
        <EscrowTimeline escrow={escrow} userRole="buyer" onRefresh={() => { void refetchEscrow(); void refetchOrder(); }} />
      ) : order.status === "CONFIRMED" ? (
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 flex items-center justify-between">
          <div className="text-sm">Order confirmed! Initialize simulated escrow to lock funds &amp; unlock Milestone 1.</div>
          <button
            type="button"
            onClick={async () => {
              await escrowApi.createForOrder(order.id);
              void refetchEscrow();
              void refetchOrder();
            }}
            className="rounded-xl bg-[#722F37] px-5 py-2.5 text-sm font-semibold text-[#FFFCF6] cursor-pointer"
          >
            Create Simulated Escrow
          </button>
        </div>
      ) : (
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 text-sm text-[#26231F]/80">
          Escrow unlocks once the artisan confirms this order.
        </div>
      )}

      <AiAssistantWidget
        orderId={order.id}
        escrowId={escrow?.id ?? null}
        currentPage="buyer-order-detail"
        contextSummaryLabel={`Order ${order.order_code} (${order.status})`}
        compact
      />
    </div>
  );
}

export function BuyerEscrowPage() {
  const { id } = useParams();
  const escrowId = Number(id);
  const { data: escrow, refetch } = useQuery({
    queryKey: ["buyer-escrow", escrowId],
    queryFn: () => escrowApi.get(escrowId),
    enabled: Number.isFinite(escrowId),
  });
  const { data: ledger = [] } = useQuery({
    queryKey: ["buyer-escrow-ledger", escrowId],
    queryFn: () => escrowApi.ledger(escrowId),
    enabled: Number.isFinite(escrowId),
  });

  if (!escrow) return <div className="p-6 text-sm text-[#722F37]">Loading escrow...</div>;

  return (
    <div className="space-y-6">
      <h1 className="font-heritage text-3xl font-bold text-[#722F37]">Escrow #{escrow.id} (Order #{escrow.order_id})</h1>
      <EscrowTimeline escrow={escrow} userRole="buyer" onRefresh={() => void refetch()} />
      <AiAssistantWidget
        orderId={escrow.order_id}
        escrowId={escrow.id}
        currentPage="buyer-escrow-detail"
        contextSummaryLabel={`Escrow #${escrow.id} · Order #${escrow.order_id}`}
        compact
      />
      <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 space-y-2">
        <h2 className="font-heritage text-xl font-bold text-[#722F37]">Append-Only Transaction Ledger ({ledger.length} events)</h2>
        <div className="space-y-1.5 text-xs">
          {ledger.map((ev) => (
            <div key={String(ev.id)} className="flex justify-between border-b border-[#EDE2D4]/70 pb-1">
              <span>#{String(ev.event_sequence)} <strong>{String(ev.event_type)}</strong> ({String(ev.actor_role)})</span>
              <span>Bal: {formatINR(Number(ev.new_balance_paise))}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function BuyerDisputesPage() {
  const { data: disputes = [], refetch } = useQuery({ queryKey: ["buyer-disputes"], queryFn: disputesApi.list });
  const { data: orders = [] } = useQuery({ queryKey: ["buyer-disp-orders"], queryFn: ordersApi.list });
  const [oid, setOid] = useState("");
  const [reason, setReason] = useState("");
  const [desc, setDesc] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const raise = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const d = await disputesApi.createForOrder(Number(oid), reason, desc);
      if (files[0]) {
        await disputesApi.uploadEvidence(Number(d.id), desc, files[0]);
      }
      setReason("");
      setDesc("");
      setMsg("Dispute raised and unreleased escrow funds frozen.");
      void refetch();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Could not open dispute");
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <h1 className="font-heritage text-3xl font-bold text-[#722F37]">Buyer Disputes &amp; Escrow Protection</h1>
      <form onSubmit={(e) => void raise(e)} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-5 space-y-3">
        <div className="font-semibold text-sm text-[#722F37]">Raise New Dispute</div>
        <select required value={oid} onChange={(e) => setOid(e.target.value)} className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm">
          <option value="">Select active order...</option>
          {orders.map((o) => (
            <option key={o.id} value={o.id}>#{o.id} ({o.order_code}) — Escrow {o.escrow_status || "None"}</option>
          ))}
        </select>
        <input required value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Short reason (e.g. Mismatch / weave defect)" className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" />
        <textarea required value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Explain clearly in your words..." className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" rows={3} />
        <ImageUploadControl label="Supporting Dispute Photo (Optional)" onFilesSelected={setFiles} />
        <button type="submit" className="rounded-xl bg-red-800 px-5 py-2.5 text-sm font-semibold text-white cursor-pointer">
          Submit Dispute &amp; Freeze Escrow
        </button>
        {msg && <div className="text-xs font-semibold text-[#722F37]">{msg}</div>}
      </form>

      <div className="space-y-3">
        {disputes.map((d) => (
          <div key={String(d.id)} className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 space-y-1">
            <div className="flex justify-between items-center">
              <div className="font-semibold text-[#722F37] flex items-center gap-1.5">
                <AlertTriangle className="h-4 w-4" /> Dispute #{String(d.id)} (Order #{String(d.order_id)})
              </div>
              <span className="rounded-full bg-[#EDE2D4] px-2.5 py-0.5 text-xs font-bold">{String(d.status)}</span>
            </div>
            <div className="text-sm font-medium">{String(d.reason)}</div>
            <div className="text-xs text-[#26231F]/80">{String(d.description)}</div>
            {Boolean(d.resolution_outcome) && (
              <div className="text-xs font-semibold text-emerald-800">
                Resolution: {String(d.resolution_outcome)} — {String(d.resolution_notes)}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export function BuyerProfilePage() {
  const { data: me, refetch } = useQuery({ queryKey: ["buyer-profile-me"], queryFn: buyersApi.me });
  const [city, setCity] = useState("");
  const [phone, setPhone] = useState("");
  const [saved, setSaved] = useState(false);

  if (!me) return <div className="p-6 text-sm text-[#722F37]">Loading profile...</div>;

  return (
    <div className="max-w-2xl mx-auto rounded-3xl border border-[#EDE2D4] bg-[#FFFCF6] p-6 space-y-4">
      <h1 className="font-heritage text-3xl font-bold text-[#722F37]">My Buyer Profile</h1>
      <div className="text-sm space-y-1">
        <div><strong>Name / Business:</strong> {String(me.business_or_buyer_name)}</div>
        <div><strong>Type:</strong> {String(me.buyer_type)} | <strong>Location:</strong> {String(me.city)}, {String(me.state)}</div>
      </div>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          await buyersApi.updateMe({ ...(city ? { city } : {}), ...(phone ? { contact_phone: phone } : {}) });
          setSaved(true);
          void refetch();
        }}
        className="space-y-3 border-t border-[#EDE2D4] pt-4"
      >
        <input value={city} onChange={(e) => setCity(e.target.value)} placeholder="Update city" className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" />
        <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Update contact phone" className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm" />
        <button type="submit" className="rounded-xl bg-[#722F37] px-5 py-2 text-sm font-semibold text-[#FFFCF6] cursor-pointer">
          Save Profile
        </button>
        {saved && (
          <div className="inline-flex items-center gap-1 ml-3 text-xs text-emerald-800 font-semibold">
            <CheckCircle2 className="h-4 w-4" /> Saved
          </div>
        )}
      </form>
    </div>
  );
}
