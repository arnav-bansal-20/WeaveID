import React, { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  Fingerprint,
  MessageSquare,
  Send,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { submitBuyerNegotiation } from '../services/api';

export default function ProductDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { products, addApprovalItem, createSimulatedOrder } = useApp();

  const product = products.find((p) => p.id === id) || products[0];
  const [activeImage, setActiveImage] = useState(product.gallery[0]);
  const [contactOpen, setContactOpen] = useState(false);
  const [contactSent, setContactSent] = useState(false);

  // Buyer Negotiation State
  const [quantity, setQuantity] = useState(20);
  const [requestedDiscount, setRequestedDiscount] = useState(20);
  const [buyerMessage, setBuyerMessage] = useState(
    'I want 20 pieces. Can you offer a 20% discount?'
  );
  const [negotiating, setNegotiating] = useState(false);
  const [negotiationResult, setNegotiationResult] = useState(null);
  const [queuedForArtisan, setQueuedForArtisan] = useState(false);

  const handleNegotiate = async (e) => {
    e.preventDefault();
    setNegotiating(true);
    setQueuedForArtisan(false);
    try {
      const res = await submitBuyerNegotiation({
        product,
        quantity: Number(quantity) || 1,
        requestedDiscountPercent: Number(requestedDiscount) || 0,
      });
      setNegotiationResult(res);
    } finally {
      setNegotiating(false);
    }
  };

  const handleSendToArtisanQueue = () => {
    if (!negotiationResult) return;
    addApprovalItem({
      type: 'Buyer Bulk Offer',
      title: `${negotiationResult.quantity}× ${product.name} — ${negotiationResult.counterofferDiscountPercent}% Counteroffer`,
      suggestedPrice: negotiationResult.finalProposedAmount,
      priceFloor: negotiationResult.artisanMinimumPrice,
      source: 'Buyer Negotiation Agent',
    });
    setQueuedForArtisan(true);
  };

  const handlePlaceOrder = () => {
    const qty = 1;
    const order = createSimulatedOrder({
      product,
      quantity: qty,
      totalAmount: product.price * qty,
    });
    navigate(`/orders?orderId=${order.id}`);
  };

  return (
    <div className="weave-bg min-h-screen py-10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        <Link
          to="/collections"
          className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#234638] hover:text-[#A85D42]"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Collections
        </Link>

        {/* Top Product Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
          {/* Gallery */}
          <div className="lg:col-span-6 space-y-4">
            <div className="aspect-[4/3] rounded-2xl overflow-hidden border border-[#B58A45]/30 bg-white shadow-sm">
              <img
                src={activeImage}
                alt={product.name}
                className="w-full h-full object-cover"
              />
            </div>
            <div className="flex items-center gap-3">
              {product.gallery.map((img, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => setActiveImage(img)}
                  className={`w-20 h-20 rounded-xl overflow-hidden border-2 transition-all ${
                    activeImage === img
                      ? 'border-[#234638] shadow-sm'
                      : 'border-transparent opacity-75 hover:opacity-100'
                  }`}
                >
                  <img src={img} alt="" className="w-full h-full object-cover" />
                </button>
              ))}
            </div>
          </div>

          {/* Product Info */}
          <div className="lg:col-span-6 bg-white rounded-2xl border border-[#B58A45]/25 p-6 sm:p-8 shadow-sm space-y-6">
            <div>
              <div className="flex flex-wrap items-center gap-2 mb-2">
                <span className="text-xs font-semibold uppercase tracking-[0.18em] text-[#A85D42]">
                  {product.region}
                </span>
                {product.verified && (
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#234638] text-[#F7F3E9] text-[11px] font-medium">
                    <ShieldCheck className="w-3.5 h-3.5 text-[#B58A45]" />
                    Fingerprint Verified ({product.fingerprintId})
                  </span>
                )}
              </div>

              <h1 className="font-serif text-3xl sm:text-4xl font-semibold text-[#234638]">
                {product.name}
              </h1>

              <div className="mt-4 flex items-baseline gap-3">
                <span className="text-3xl font-semibold text-[#234638]">
                  ₹{product.price.toLocaleString('en-IN')}
                </span>
                <span className="text-xs text-[#5C5B52]">
                  Demonstration price · Protected floor ₹
                  {product.priceFloor.toLocaleString('en-IN')}
                </span>
              </div>
            </div>

            {/* Specs */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 rounded-xl bg-[#F7F3E9]/70 border border-[#B58A45]/20 text-xs">
              <div>
                <span className="text-[#5C5B52] block">Artisan</span>
                <strong className="text-[#234638]">{product.artisanName}</strong>
                <span className="block text-[#5C5B52]">{product.artisanExperience}</span>
              </div>
              <div>
                <span className="text-[#5C5B52] block">Guild / Cluster</span>
                <strong className="text-[#292923]">{product.artisanGuild}</strong>
              </div>
              <div>
                <span className="text-[#5C5B52] block">Material &amp; Technique</span>
                <strong className="text-[#292923]">{product.material}</strong>
              </div>
              <div>
                <span className="text-[#5C5B52] block">Weave &amp; Loom Time</span>
                <strong className="text-[#292923]">
                  {product.weaveDensity} · {product.loomHours} hrs
                </strong>
              </div>
            </div>

            {/* Actions */}
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={handlePlaceOrder}
                className="flex-1 min-w-[180px] inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-[#234638] hover:bg-[#193329] text-white text-sm font-semibold shadow-sm transition-colors"
              >
                <ShoppingBag className="w-4 h-4 text-[#B58A45]" />
                Place Order (Simulated Escrow)
              </button>
              <button
                type="button"
                onClick={() => setContactOpen((v) => !v)}
                className="inline-flex items-center justify-center gap-2 px-5 py-3.5 rounded-xl bg-[#F7F3E9] hover:bg-[#EDE6D4] text-[#234638] text-sm font-semibold border border-[#234638]/20 transition-colors"
              >
                <MessageSquare className="w-4 h-4" />
                Contact Artisan
              </button>
              <Link
                to="/verify"
                className="inline-flex items-center justify-center gap-2 px-4 py-3.5 rounded-xl bg-white hover:bg-[#F7F3E9] text-[#A85D42] text-sm font-semibold border border-[#B58A45]/35 transition-colors"
              >
                <Fingerprint className="w-4 h-4" />
                Verify
              </Link>
            </div>

            {contactOpen && (
              <div className="p-4 rounded-xl bg-[#F7F3E9] border border-[#B58A45]/30 space-y-2">
                {contactSent ? (
                  <p className="text-xs font-medium text-[#234638]">
                    Message queued for {product.artisanName} via WeaveID Guild Relay (Demo).
                  </p>
                ) : (
                  <>
                    <p className="text-xs font-semibold text-[#234638]">
                      Send a direct note to {product.artisanName}
                    </p>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        defaultValue="Can you weave a matching blouse piece?"
                        className="flex-1 rounded-lg border border-[#B58A45]/35 bg-white px-3 py-1.5 text-xs"
                      />
                      <button
                        type="button"
                        onClick={() => setContactSent(true)}
                        className="px-3 py-1.5 rounded-lg bg-[#234638] text-white text-xs font-semibold"
                      >
                        Send
                      </button>
                    </div>
                  </>
                )}
              </div>
            )}
          </div>
        </div>

        {/* The Story Behind This Fabric */}
        <section className="bg-white rounded-2xl border border-[#B58A45]/25 p-6 sm:p-8 shadow-sm">
          <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[#A85D42]">
            Craft Provenance
          </span>
          <h2 className="font-serif text-3xl font-semibold text-[#234638] mt-1 mb-3">
            The Story Behind This Fabric
          </h2>
          <p className="text-sm sm:text-base text-[#5C5B52] leading-relaxed max-w-4xl">
            {product.story}
          </p>
        </section>

        {/* Buyer Negotiation Interface */}
        <section className="bg-white rounded-2xl border border-[#B58A45]/30 p-6 sm:p-8 shadow-sm">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 mb-6">
            <div>
              <span className="text-xs font-semibold uppercase tracking-[0.18em] text-[#A85D42]">
                Floor-Protected Negotiation
              </span>
              <h2 className="font-serif text-3xl font-semibold text-[#234638] mt-1">
                Bulk &amp; Custom Order Negotiation
              </h2>
            </div>
            <span className="text-xs text-[#5C5B52]">
              Agent enforces artisan&apos;s minimum price floor (₹
              {product.priceFloor.toLocaleString('en-IN')}/unit)
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
            <form onSubmit={handleNegotiate} className="lg:col-span-5 space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#5C5B52] mb-1">
                    Quantity (pieces)
                  </label>
                  <input
                    type="number"
                    min={1}
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    className="w-full rounded-xl border border-[#B58A45]/35 bg-[#F7F3E9]/50 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#5C5B52] mb-1">
                    Requested Discount (%)
                  </label>
                  <input
                    type="number"
                    min={0}
                    max={50}
                    value={requestedDiscount}
                    onChange={(e) => setRequestedDiscount(e.target.value)}
                    className="w-full rounded-xl border border-[#B58A45]/35 bg-[#F7F3E9]/50 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#5C5B52] mb-1">
                  Message to WeaveID Agent
                </label>
                <textarea
                  rows={2}
                  value={buyerMessage}
                  onChange={(e) => setBuyerMessage(e.target.value)}
                  className="w-full rounded-xl border border-[#B58A45]/35 bg-[#F7F3E9]/50 px-3 py-2 text-sm"
                />
              </div>

              <button
                type="submit"
                disabled={negotiating}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#234638] hover:bg-[#193329] text-white text-sm font-semibold transition-colors"
              >
                <Send className="w-4 h-4 text-[#B58A45]" />
                {negotiating ? 'Evaluating Offer...' : 'Submit Offer to AI Agent'}
              </button>
            </form>

            {/* Agent Response & Breakdown */}
            <div className="lg:col-span-7">
              {negotiationResult ? (
                <div className="rounded-2xl bg-[#F7F3E9] border border-[#B58A45]/35 p-6 space-y-5">
                  <div className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-lg bg-[#234638] text-[#B58A45] flex items-center justify-center shrink-0">
                      <Sparkles className="w-4 h-4" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-[#234638]">
                        WeaveID Negotiation Agent{' '}
                        {negotiationResult.isSimulated && '(Simulated)'}
                      </p>
                      <p className="text-sm font-medium text-[#292923] mt-1">
                        &ldquo;{negotiationResult.message}&rdquo;
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                    <div className="bg-white p-3 rounded-xl border border-[#EDE6D4]">
                      <span className="text-[#5C5B52] block">Original Price</span>
                      <strong className="text-sm text-[#292923]">
                        ₹{negotiationResult.originalPrice.toLocaleString('en-IN')}
                      </strong>
                    </div>
                    <div className="bg-white p-3 rounded-xl border border-[#EDE6D4]">
                      <span className="text-[#5C5B52] block">Requested Discount</span>
                      <strong className="text-sm text-[#A85D42]">
                        {negotiationResult.requestedDiscountPercent}%
                      </strong>
                    </div>
                    <div className="bg-white p-3 rounded-xl border border-[#EDE6D4]">
                      <span className="text-[#5C5B52] block">Counteroffer</span>
                      <strong className="text-sm text-[#234638]">
                        {negotiationResult.counterofferDiscountPercent}%
                      </strong>
                    </div>
                    <div className="bg-white p-3 rounded-xl border border-[#EDE6D4]">
                      <span className="text-[#5C5B52] block">Artisan Minimum Price</span>
                      <strong className="text-sm text-[#292923]">
                        ₹{negotiationResult.artisanMinimumPrice.toLocaleString('en-IN')}
                      </strong>
                    </div>
                    <div className="bg-[#234638] text-white p-3 rounded-xl col-span-2">
                      <span className="text-[#F7F3E9]/75 block">Final Proposed Amount</span>
                      <strong className="text-lg text-[#B58A45]">
                        ₹{negotiationResult.finalProposedAmount.toLocaleString('en-IN')}
                      </strong>
                    </div>
                  </div>

                  {queuedForArtisan ? (
                    <div className="flex items-center gap-2 text-xs font-semibold text-[#234638]">
                      <CheckCircle2 className="w-4 h-4" />
                      Sent to Artisan Approval Queue. View it in{' '}
                      <Link to="/artisan" className="underline text-[#A85D42]">
                        Artisan Dashboard
                      </Link>
                      .
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={handleSendToArtisanQueue}
                      className="px-4 py-2.5 rounded-xl bg-[#A85D42] hover:bg-[#914e36] text-white text-xs font-semibold transition-colors"
                    >
                      Send Commitment to Artisan Approval Queue
                    </button>
                  )}
                </div>
              ) : (
                <div className="h-full min-h-[200px] rounded-2xl border border-dashed border-[#B58A45]/40 bg-[#F7F3E9]/40 flex items-center justify-center p-6 text-center text-sm text-[#5C5B52]">
                  Submit a bulk inquiry on the left to see the floor-protected AI
                  counteroffer and artisan approval workflow.
                </div>
              )}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
