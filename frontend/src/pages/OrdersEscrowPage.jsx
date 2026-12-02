import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  Circle,
  Clock,
  FileCheck2,
  ShieldAlert,
  Wallet,
} from 'lucide-react';
import { useApp } from '../context/AppContext';

export default function OrdersEscrowPage() {
  const { orders, advanceSimulatedMilestone } = useApp();
  const [searchParams] = useSearchParams();
  const initialId = searchParams.get('orderId') || orders[0]?.id;
  const [selectedOrderId, setSelectedOrderId] = useState(initialId);

  const order = orders.find((o) => o.id === selectedOrderId) || orders[0];

  if (!order) {
    return (
      <div className="weave-bg min-h-screen py-16 text-center">
        <p className="text-[#5C5B52]">No orders found.</p>
      </div>
    );
  }

  const currentMilestone =
    order.milestones.find((m) => m.status === 'current')?.title ||
    'All milestones completed';

  return (
    <div className="weave-bg min-h-screen py-12">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        {/* Header + Simulated Payment Notice */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[#A85D42]">
              Buyer Orders &amp; Milestone Escrow
            </span>
            <h1 className="font-serif text-4xl font-semibold text-[#234638] mt-1">
              Order &amp; Escrow Tracker
            </h1>
          </div>

          <div className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-[#B58A45]/40 text-xs font-medium text-[#A85D42]">
            <ShieldAlert className="w-4 h-4 shrink-0" />
            All payments and escrow releases in this prototype are simulated.
          </div>
        </div>

        {/* Order Selector */}
        {orders.length > 1 && (
          <div className="flex flex-wrap gap-2">
            {orders.map((o) => (
              <button
                key={o.id}
                type="button"
                onClick={() => setSelectedOrderId(o.id)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                  o.id === order.id
                    ? 'bg-[#234638] text-white border-[#234638]'
                    : 'bg-white text-[#234638] border-[#B58A45]/30 hover:bg-[#EDE6D4]'
                }`}
              >
                {o.id} — {o.productName}
              </button>
            ))}
          </div>
        )}

        {/* Summary Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white rounded-2xl p-5 border border-[#B58A45]/25">
            <span className="text-xs uppercase tracking-wider text-[#5C5B52]">Order ID</span>
            <p className="font-mono text-lg font-semibold text-[#234638] mt-1">{order.id}</p>
            <p className="text-xs text-[#5C5B52] mt-1">
              {order.productName} (×{order.quantity})
            </p>
          </div>

          <div className="bg-white rounded-2xl p-5 border border-[#B58A45]/25">
            <span className="text-xs uppercase tracking-wider text-[#5C5B52]">
              Buyer &amp; Artisan
            </span>
            <p className="text-sm font-semibold text-[#292923] mt-1">
              Buyer: {order.buyerName}
            </p>
            <p className="text-xs text-[#5C5B52] mt-0.5">
              Artisan: {order.artisanName} ({order.artisanLocation})
            </p>
          </div>

          <div className="bg-white rounded-2xl p-5 border border-[#B58A45]/25">
            <span className="text-xs uppercase tracking-wider text-[#5C5B52]">
              Order Value &amp; Escrow
            </span>
            <p className="text-2xl font-semibold text-[#234638] mt-1">
              ₹{order.orderValue.toLocaleString('en-IN')}
            </p>
            <p className="text-xs text-[#A85D42] mt-0.5">
              Escrow: ₹{order.escrowAmount.toLocaleString('en-IN')} (Simulated)
            </p>
          </div>

          <div className="bg-[#234638] text-white rounded-2xl p-5 border border-[#B58A45]/40">
            <span className="text-xs uppercase tracking-wider text-[#B58A45]">
              Current Milestone
            </span>
            <p className="text-sm font-semibold mt-1">{currentMilestone}</p>
            <p className="text-xs text-[#F7F3E9]/80 mt-1">
              Released: ₹{order.releasedAmount.toLocaleString('en-IN')}
            </p>
          </div>
        </div>

        {/* Main Content: Vertical Milestone Timeline + Evidence & Transaction History */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          {/* Vertical Timeline */}
          <section className="lg:col-span-7 bg-white rounded-2xl border border-[#B58A45]/25 p-6 sm:p-8 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
              <h2 className="font-serif text-2xl font-semibold text-[#234638]">
                Escrow Milestone Timeline
              </h2>
              {currentMilestone !== 'All milestones completed' && (
                <button
                  type="button"
                  onClick={() => advanceSimulatedMilestone(order.id)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#B58A45] hover:bg-[#a07839] text-white text-xs font-semibold transition-colors"
                >
                  Simulate Next Milestone
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            <div className="relative pl-6 space-y-6 before:content-[''] before:absolute before:left-[11px] before:top-2 before:bottom-2 before:w-0.5 before:bg-[#EDE6D4]">
              {order.milestones.map((m, idx) => {
                const isDone = m.status === 'completed';
                const isCurrent = m.status === 'current';
                return (
                  <div key={m.id} className="relative flex items-start gap-4">
                    <div
                      className={`-ml-6 w-6 h-6 rounded-full flex items-center justify-center shrink-0 z-10 ${
                        isDone
                          ? 'bg-[#234638] text-white'
                          : isCurrent
                          ? 'bg-[#B58A45] text-white ring-4 ring-[#B58A45]/20'
                          : 'bg-white border-2 border-[#EDE6D4] text-[#5C5B52]'
                      }`}
                    >
                      {isDone ? (
                        <CheckCircle2 className="w-3.5 h-3.5" />
                      ) : isCurrent ? (
                        <Clock className="w-3.5 h-3.5" />
                      ) : (
                        <Circle className="w-3 h-3" />
                      )}
                    </div>

                    <div className="flex-1 bg-[#F7F3E9]/60 rounded-xl p-4 border border-[#B58A45]/20">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="text-sm font-semibold text-[#234638]">
                          {idx + 1}. {m.title}
                        </h3>
                        <span className="text-xs font-medium text-[#A85D42]">
                          {m.amount}
                        </span>
                      </div>
                      <p className="text-xs text-[#5C5B52] mt-1">{m.description}</p>
                      <p className="text-[11px] text-[#5C5B52]/80 mt-2">{m.date}</p>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="mt-6 pt-5 border-t border-[#EDE6D4] flex items-center justify-between">
              <span className="text-xs text-[#5C5B52]">
                Need to verify delivery with the fabric&apos;s macro weave?
              </span>
              <Link
                to="/verify"
                className="text-xs font-semibold text-[#234638] hover:text-[#A85D42] underline"
              >
                Open Fabric Verification →
              </Link>
            </div>
          </section>

          {/* Right: Evidence Uploaded & Transaction History */}
          <aside className="lg:col-span-5 space-y-6">
            <div className="bg-white rounded-2xl border border-[#B58A45]/25 p-6 shadow-xs">
              <div className="flex items-center gap-2 mb-4">
                <FileCheck2 className="w-5 h-5 text-[#234638]" />
                <h2 className="font-serif text-2xl font-semibold text-[#234638]">
                  Evidence Uploaded
                </h2>
              </div>
              <div className="space-y-3">
                {order.evidence.map((ev, i) => (
                  <div
                    key={i}
                    className="p-3.5 rounded-xl bg-[#F7F3E9]/60 border border-[#B58A45]/20 flex items-center justify-between gap-3"
                  >
                    <div>
                      <p className="text-xs font-semibold text-[#292923]">{ev.label}</p>
                      <p className="text-[11px] text-[#5C5B52] mt-0.5">{ev.timestamp}</p>
                    </div>
                    <span className="px-2.5 py-0.5 rounded-full bg-[#234638]/10 text-[#234638] text-[11px] font-semibold">
                      {ev.status}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-[#B58A45]/25 p-6 shadow-xs">
              <div className="flex items-center justify-between gap-2 mb-4">
                <div className="flex items-center gap-2">
                  <Wallet className="w-5 h-5 text-[#B58A45]" />
                  <h2 className="font-serif text-2xl font-semibold text-[#234638]">
                    Transaction History
                  </h2>
                </div>
                <span className="text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded bg-[#F7F3E9] text-[#A85D42]">
                  Simulated
                </span>
              </div>

              <div className="divide-y divide-[#EDE6D4]">
                {order.transactions.map((tx) => (
                  <div
                    key={tx.id}
                    className="py-3 flex items-center justify-between gap-3 text-xs"
                  >
                    <div>
                      <p className="font-medium text-[#292923]">{tx.label}</p>
                      <p className="text-[11px] text-[#5C5B52]">
                        {tx.id} · {tx.date}
                      </p>
                    </div>
                    <div className="text-right">
                      <span className="font-semibold text-[#234638] block">
                        {tx.amount}
                      </span>
                      <span className="text-[10px] text-[#A85D42]">{tx.status}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
}
