import { useState } from "react";
import { AlertTriangle, CheckCircle2, Clock, Lock, ShieldCheck } from "lucide-react";
import { type EscrowAccount, escrowApi } from "../../api/client";
import { formatINR } from "../../i18n/translations";

interface EscrowTimelineProps {
  escrow: EscrowAccount;
  userRole: "buyer" | "artisan" | "admin";
  onRefresh: () => void;
}

export function EscrowTimeline({ escrow, userRole, onRefresh }: EscrowTimelineProps) {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [noteById, setNoteById] = useState<Record<number, string>>({});
  const [fileById, setFileById] = useState<Record<number, File | null>>({});
  const [feedback, setFeedback] = useState<string | null>(null);

  const runAction = async (key: string, fn: () => Promise<unknown>) => {
    setBusyId(key);
    setFeedback(null);
    try {
      await fn();
      onRefresh();
    } catch (e) {
      setFeedback(e instanceof Error ? e.message : "Escrow action could not be completed");
    } finally {
      setBusyId(null);
    }
  };

  const milestones = [...escrow.milestones].sort((a, b) => a.sequence_order - b.sequence_order);

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-medium text-amber-950">
        Simulated Payment Protection Mode (`is_simulated=true`): Amounts shown in INR reflect integer paise held inside WeaveID&apos;s simulated ledger. No real bank transfer occurs.
      </div>

      {/* Balance Summary Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-3.5">
          <div className="text-xs text-[#26231F]/70">Gross Order Value</div>
          <div className="mt-1 text-lg font-bold text-[#26231F]">{formatINR(escrow.total_order_amount_paise)}</div>
        </div>
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-3.5">
          <div className="text-xs text-[#26231F]/70">Funded / Held Balance</div>
          <div className="mt-1 text-lg font-bold text-[#722F37]">{formatINR(escrow.remaining_balance_paise)}</div>
        </div>
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-3.5">
          <div className="text-xs text-[#26231F]/70">Released to Artisan</div>
          <div className="mt-1 text-lg font-bold text-emerald-800">{formatINR(escrow.total_released_artisan_paise)}</div>
        </div>
        <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-3.5">
          <div className="text-xs text-[#26231F]/70">Escrow Status</div>
          <div className="mt-1 text-sm font-bold uppercase tracking-wide text-[#722F37]">{escrow.status}</div>
          <div className="text-[11px] text-[#26231F]/65">
            Fee ({escrow.commission_rate_bps / 100}%): {formatINR(escrow.platform_commission_paise)}
          </div>
        </div>
      </div>

      {escrow.status === "AWAITING_FUNDING" && userRole === "buyer" && (
        <div className="rounded-2xl border border-[#722F37]/30 bg-[#EDE2D4]/60 p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="font-semibold text-[#722F37]">Step 1: Confirm Simulated Escrow Funding</div>
            <div className="text-xs text-[#26231F]/80">
              Lock full {formatINR(escrow.total_order_amount_paise)} in simulated escrow before Milestone 1 starts.
            </div>
          </div>
          <button
            type="button"
            disabled={busyId === "fund"}
            onClick={() =>
              void runAction("fund", () =>
                escrowApi.fund(escrow.id, escrow.total_order_amount_paise, `fund-ui-${escrow.id}-${Date.now()}`),
              )
            }
            className="rounded-xl bg-[#722F37] px-5 py-2.5 text-sm font-semibold text-[#FFFCF6] hover:bg-[#5A2229] cursor-pointer"
          >
            {busyId === "fund" ? "Funding..." : `Simulate Fund ${formatINR(escrow.total_order_amount_paise)}`}
          </button>
        </div>
      )}

      {feedback && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-800">
          {feedback}
        </div>
      )}

      {/* Dynamic Backend Milestones */}
      <div className="space-y-3">
        {milestones.map((m) => {
          const isReleased = m.release_status === "RELEASED";
          const isFrozen = m.status === "FROZEN" || escrow.status === "DISPUTED";
          const isRejected = m.status === "REJECTED";
          const isLocked = m.status === "LOCKED";

          return (
            <div
              key={m.id}
              className={`rounded-2xl border p-4 ${
                isReleased
                  ? "border-emerald-300 bg-emerald-50/40"
                  : isFrozen
                    ? "border-red-300 bg-red-50/50"
                    : isRejected
                      ? "border-amber-300 bg-amber-50/50"
                      : "border-[#EDE2D4] bg-[#FFFCF6]"
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex items-start gap-3">
                  <div className="mt-0.5">
                    {isReleased ? (
                      <CheckCircle2 className="h-5 w-5 text-emerald-700" />
                    ) : isFrozen || isRejected ? (
                      <AlertTriangle className="h-5 w-5 text-red-700" />
                    ) : isLocked ? (
                      <Lock className="h-5 w-5 text-stone-400" />
                    ) : (
                      <Clock className="h-5 w-5 text-[#B68B45]" />
                    )}
                  </div>
                  <div>
                    <div className="font-semibold text-[#26231F]">
                      Milestone {m.sequence_order}: {m.milestone_name} ({m.percentage_allocation}%)
                    </div>
                    <div className="text-xs text-[#26231F]/75">
                      Amount: <span className="font-bold text-[#722F37]">{formatINR(m.amount_paise)}</span> • Status:{" "}
                      <span className="font-semibold">{m.status}</span> • Evidence: {m.evidence_submission_status}
                    </div>
                    {m.decision_reason && (
                      <div className="mt-1 text-xs text-red-800">Note: {m.decision_reason}</div>
                    )}
                  </div>
                </div>

                {/* Role-specific actionable controls */}
                {!isReleased && !isFrozen && !isLocked && (
                  <div className="flex flex-wrap items-center gap-2">
                    {userRole === "artisan" && (
                      <>
                        <input
                          type="text"
                          placeholder="Progress note..."
                          value={noteById[m.id] || ""}
                          onChange={(e) => setNoteById((prev) => ({ ...prev, [m.id]: e.target.value }))}
                          className="rounded-lg border border-[#EDE2D4] bg-[#F7F3EA] px-2.5 py-1.5 text-xs"
                        />
                        <input
                          type="file"
                          accept="image/*"
                          onChange={(e) =>
                            setFileById((prev) => ({ ...prev, [m.id]: e.target.files?.[0] ?? null }))
                          }
                          className="text-xs max-w-44"
                        />
                        <button
                          type="button"
                          disabled={busyId === `ev-${m.id}`}
                          onClick={() =>
                            void runAction(`ev-${m.id}`, async () => {
                              const fd = new FormData();
                              fd.append("evidence_type", m.required_evidence_type);
                              fd.append(
                                "description",
                                noteById[m.id] || `Evidence submitted for ${m.milestone_name}`,
                              );
                              const f = fileById[m.id];
                              if (f) fd.append("file", f);
                              await escrowApi.uploadEvidence(escrow.id, m.id, fd);
                            })
                          }
                          className="rounded-lg border border-[#722F37]/40 bg-[#F7F3EA] px-3 py-1.5 text-xs font-semibold text-[#722F37] cursor-pointer"
                        >
                          Upload Evidence
                        </button>
                        <button
                          type="button"
                          disabled={busyId === `req-${m.id}`}
                          onClick={() =>
                            void runAction(`req-${m.id}`, () => escrowApi.requestMilestoneApproval(escrow.id, m.id))
                          }
                          className="rounded-lg bg-[#722F37] px-3 py-1.5 text-xs font-semibold text-[#FFFCF6] cursor-pointer"
                        >
                          Request Payout Approval
                        </button>
                      </>
                    )}

                    {userRole === "buyer" && (
                      <>
                        {m.evidence_submission_status === "SUBMITTED" && (
                          <>
                            <button
                              type="button"
                              disabled={busyId === `rev-${m.id}`}
                              onClick={() =>
                                void runAction(`rev-${m.id}`, () =>
                                  escrowApi.reviewMilestone(escrow.id, m.id, true, "Reviewed and accepted by buyer"),
                                )
                              }
                              className="rounded-lg border border-emerald-700/40 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-900 cursor-pointer"
                            >
                              Accept Evidence
                            </button>
                            <button
                              type="button"
                              disabled={busyId === `rej-${m.id}`}
                              onClick={() =>
                                void runAction(`rej-${m.id}`, () =>
                                  escrowApi.reviewMilestone(
                                    escrow.id,
                                    m.id,
                                    false,
                                    noteById[m.id] || "Buyer requested clearer milestone evidence",
                                  ),
                                )
                              }
                              className="rounded-lg border border-red-300 bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-800 cursor-pointer"
                            >
                              Reject Evidence
                            </button>
                          </>
                        )}
                        {m.approval_request_id !== null && (
                          <button
                            type="button"
                            disabled={busyId === `rel-${m.id}`}
                            onClick={() =>
                              void runAction(`rel-${m.id}`, () =>
                                escrowApi.releaseMilestone(escrow.id, m.id, `rel-ui-${escrow.id}-${m.id}-${Date.now()}`),
                              )
                            }
                            className="inline-flex items-center gap-1 rounded-lg bg-[#722F37] px-3.5 py-1.5 text-xs font-semibold text-[#FFFCF6] cursor-pointer"
                          >
                            <ShieldCheck className="h-3.5 w-3.5" /> Approve &amp; Release {formatINR(m.amount_paise)}
                          </button>
                        )}
                      </>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
