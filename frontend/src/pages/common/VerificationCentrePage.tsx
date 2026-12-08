import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  CopyCheck,
  HelpCircle,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import {
  aiApi,
  disputesApi,
  fetchAuthorizedBlobUrl,
  fingerprintsApi,
  ordersApi,
  productsApi,
  type VerificationResult,
} from "../../api/client";
import { AiAssistantWidget } from "../../components/common/AiAssistantWidget";
import { ImageUploadControl } from "../../components/common/ImageUploadControl";
import { getHomePathForRole, useAuth } from "../../contexts/AuthContext";
import { useLanguage } from "../../contexts/LanguageContext";

const OUTCOME_DISPLAY: Record<
  string,
  { title: string; subtitle: string; icon: React.ReactNode; boxClass: string }
> = {
  MATCH: {
    title: "Visual Match Confirmed (Consistent Weave Details)",
    subtitle:
      "The received cloth photograph visually matches the registered swatch pattern. This supports delivery confirmation—note that image matching alone does not prove handloom manufacturing or geographic origin.",
    icon: <CheckCircle2 className="h-7 w-7 text-emerald-700" />,
    boxClass: "border-emerald-400 bg-emerald-50 text-emerald-950",
  },
  MISMATCH: {
    title: "Visual Mismatch Detected",
    subtitle:
      "The uploaded photograph does not match the registered reference swatch. You may retake a clearer well-lit photo of the exact registered border/pallu area, request manual review, or open a dispute.",
    icon: <XCircle className="h-7 w-7 text-red-700" />,
    boxClass: "border-red-400 bg-red-50 text-red-950",
  },
  UNCERTAIN: {
    title: "Uncertain Verification — Closer Photo Recommended",
    subtitle:
      "Some visual similarity exists, but keypoint geometry was insufficient for a confident match. Place the cloth flat under natural light and retake a sharp close-up of the registered region.",
    icon: <HelpCircle className="h-7 w-7 text-amber-700" />,
    boxClass: "border-amber-400 bg-amber-50 text-amber-950",
  },
  INSUFFICIENT_IMAGE_QUALITY: {
    title: "Photo Too Blurry, Dark, or Small",
    subtitle:
      "Image quality failed pre-checks. Move closer in bright daylight, hold the camera steady so threads are crisp, and try again.",
    icon: <AlertTriangle className="h-7 w-7 text-amber-800" />,
    boxClass: "border-amber-400 bg-amber-50 text-amber-950",
  },
  POSSIBLE_REUSED_IMAGE: {
    title: "Exact Duplicate Photo Detected",
    subtitle:
      "This uploaded image has the exact same cryptographic file hash as the registered reference image. Please take a fresh live photograph of the delivered garment.",
    icon: <CopyCheck className="h-7 w-7 text-red-700" />,
    boxClass: "border-red-400 bg-red-50 text-red-950",
  },
};

export function VerificationCentrePage({ historyOnly = false }: { historyOnly?: boolean }) {
  const { user } = useAuth();
  const { language, languageName } = useLanguage();
  const [params] = useSearchParams();
  const initialOrderId = params.get("orderId") ? Number(params.get("orderId")) : null;
  const initialFpId = params.get("fingerprintId") ? Number(params.get("fingerprintId")) : null;
  const initialProductId = params.get("productId") || "";

  const [selectedFpId, setSelectedFpId] = useState<number | null>(initialFpId);
  const [selectedOrderId, setSelectedOrderId] = useState<number | null>(initialOrderId);
  const [refBlobUrl, setRefBlobUrl] = useState<string | null>(null);
  const [verifyFiles, setVerifyFiles] = useState<File[]>([]);
  const [verifying, setVerifying] = useState(false);
  const [verifyResult, setVerifyResult] = useState<VerificationResult | null>(null);
  const [aiExplanation, setAiExplanation] = useState<string | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  // Seller registration form state
  const [regProductId, setRegProductId] = useState<string>(initialProductId);
  const [regPieceCode, setRegPieceCode] = useState("");
  const [regRegionLabel, setRegRegionLabel] = useState("pallu_border");
  const [regNotes, setRegNotes] = useState("");
  const [regFiles, setRegFiles] = useState<File[]>([]);
  const [regResult, setRegResult] = useState<Record<string, unknown> | null>(null);

  const { data: fingerprints = [], refetch: refetchFps } = useQuery({
    queryKey: ["my-fingerprints"],
    queryFn: fingerprintsApi.list,
    enabled: Boolean(user),
  });

  const { data: orders = [], refetch: refetchOrders } = useQuery({
    queryKey: ["verify-orders"],
    queryFn: ordersApi.list,
    enabled: Boolean(user),
  });

  const { data: sellerProducts = [] } = useQuery({
    queryKey: ["verify-seller-products"],
    queryFn: () => productsApi.list({ mine: true }),
    enabled: user?.role === "artisan" || user?.role === "admin",
  });

  const { data: fpHistory = [], refetch: refetchHistory } = useQuery({
    queryKey: ["fp-history", selectedFpId],
    queryFn: () => (selectedFpId ? fingerprintsApi.history(selectedFpId) : Promise.resolve([])),
    enabled: Boolean(selectedFpId),
  });

  // Automatically resolve fingerprint from orderId if not directly passed
  useEffect(() => {
    if (selectedOrderId && !selectedFpId && orders.length > 0) {
      const ord = orders.find((o) => o.id === selectedOrderId);
      if (ord?.registered_fingerprint_id) {
        setSelectedFpId(ord.registered_fingerprint_id);
      }
    }
  }, [selectedOrderId, selectedFpId, orders]);

  // Fetch authorized reference swatch image cleanly without exposing static folder
  useEffect(() => {
    let activeUrl: string | null = null;
    if (!selectedFpId) {
      setRefBlobUrl(null);
      return;
    }
    void fetchAuthorizedBlobUrl(`/api/fingerprints/${selectedFpId}/image`)
      .then((url) => {
        activeUrl = url;
        setRefBlobUrl(url);
      })
      .catch(() => setRefBlobUrl(null));
    return () => {
      if (activeUrl) URL.revokeObjectURL(activeUrl);
    };
  }, [selectedFpId]);

  const handleRegisterFingerprint = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!regProductId || regFiles.length === 0) return;
    setActionMessage(null);
    const fd = new FormData();
    fd.append("product_id", regProductId);
    fd.append("piece_code", regPieceCode || `PIECE-${Date.now()}`);
    fd.append("region_label", regRegionLabel);
    fd.append("notes", regNotes);
    fd.append("file", regFiles[0]);
    try {
      const res = await fingerprintsApi.register(fd);
      setRegResult(res);
      setSelectedFpId(Number(res.fingerprint_id));
      await refetchFps();
      setActionMessage(`Registered fabric fingerprint #${String(res.fingerprint_id)} cleanly.`);
    } catch (err) {
      setActionMessage(err instanceof Error ? err.message : "Failed to register fingerprint");
    }
  };

  const handleRunVerification = async () => {
    if (verifyFiles.length === 0) return;
    setVerifying(true);
    setActionMessage(null);
    setAiExplanation(null);
    try {
      let result: VerificationResult;
      if (selectedOrderId && user?.role === "buyer") {
        const res = await ordersApi.verifyDelivery(selectedOrderId, verifyFiles[0]);
        result = res as unknown as VerificationResult;
        await refetchOrders();
      } else if (selectedFpId) {
        result = await fingerprintsApi.verify(selectedFpId, verifyFiles[0]);
      } else {
        throw new Error("Select an order or fingerprint reference first.");
      }
      setVerifyResult(result);
      await refetchHistory();

      // Request factual Core Agent explanation grounded ONLY in real verification outcome
      const outcome = result.verification_status || result.outcome || "UNCERTAIN";
      try {
        const chatRes = await aiApi.chat({
          message:
            `The backend CV fabric verification just completed with outcome=${outcome}, quality_status=${result.image_quality_status || result.quality_status}, ` +
            `exact_duplicate=${result.exact_duplicate}, recommended_next_action="${result.recommended_next_action}". ` +
            `Explain this actual result clearly in simple short sentences in ${languageName} and guide the user on what to do next. ` +
            `Do NOT invent scores or claim handloom authenticity.`,
          language,
          order_id: selectedOrderId,
        });
        setAiExplanation(chatRes.reply);
      } catch {
        setAiExplanation(result.decision_explanation);
      }
    } catch (err) {
      setActionMessage(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setVerifying(false);
    }
  };

  const handleAcceptDelivery = async (manualOverride: boolean) => {
    if (!selectedOrderId) return;
    setActionMessage(null);
    try {
      await ordersApi.confirmReceipt(selectedOrderId).catch(() => undefined);
      await ordersApi.acceptDelivery(
        selectedOrderId,
        manualOverride,
        manualOverride ? "Buyer reviewed cloth photo and explicitly approved delivery" : "",
      );
      await refetchOrders();
      setActionMessage("Delivery accepted! You can now complete the final escrow milestone approval on your order.");
    } catch (err) {
      setActionMessage(err instanceof Error ? err.message : "Could not accept delivery");
    }
  };

  const handleRaiseDispute = async () => {
    if (!selectedOrderId) return;
    setActionMessage(null);
    try {
      await disputesApi.createForOrder(
        selectedOrderId,
        "Delivery fabric verification concern",
        `Buyer opened dispute from Verification Centre after outcome=${verifyResult?.outcome || verifyResult?.verification_status || "unknown"}.`,
      );
      setActionMessage("Dispute opened and remaining unreleased escrow milestones have been frozen safely.");
      await refetchOrders();
    } catch (err) {
      setActionMessage(err instanceof Error ? err.message : "Could not open dispute");
    }
  };

  const outcomeKey = verifyResult?.verification_status || verifyResult?.outcome || "UNCERTAIN";
  const outcomeCard = OUTCOME_DISPLAY[outcomeKey] || OUTCOME_DISPLAY.UNCERTAIN;

  return (
    <div className="min-h-screen bg-[#F7F3EA] text-[#26231F]">
      <header className="weave-border-top border-b border-[#EDE2D4] bg-[#FFFCF6] px-4 py-3.5 sm:px-6">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <div className="flex items-center gap-3">
            <Link
              to={getHomePathForRole(user?.role || "")}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-1.5 text-sm font-semibold text-[#722F37] hover:bg-[#EDE2D4]"
            >
              <ArrowLeft className="h-4 w-4" /> Back to {user?.role === "buyer" ? "Buyer Portal" : "Seller Portal"}
            </Link>
            <h1 className="font-heritage text-2xl sm:text-3xl font-bold text-[#722F37]">
              Shared Fabric Verification Centre
            </h1>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <Link to="/verify" className="rounded-lg px-2.5 py-1 font-semibold text-[#722F37] hover:bg-[#EDE2D4]">
              Verify
            </Link>
            <Link to="/verify/history" className="rounded-lg px-2.5 py-1 font-semibold text-[#722F37] hover:bg-[#EDE2D4]">
              History
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 space-y-6">
        <div className="rounded-2xl border border-[#B68B45]/40 bg-[#FFFCF6] px-4 py-3 text-xs text-[#26231F]/85 flex items-start gap-2.5">
          <ShieldAlert className="h-4 w-4 shrink-0 text-[#722F37] mt-0.5" />
          <span>
            <strong>Important Verification Boundary:</strong> Local computer vision (SIFT, ORB, RANSAC &amp; DINOv2) checks whether a cloth photograph visually matches the registered swatch. A match does <strong>not</strong> certify handloom manufacture, geographic origin, or pure fibre composition, and never automatically releases escrow funds without buyer acceptance and approval.
          </span>
        </div>

        {actionMessage && (
          <div className="rounded-xl border border-[#722F37]/30 bg-[#EDE2D4] px-4 py-3 text-sm font-semibold text-[#722F37]">
            {actionMessage}
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Column: Seller Registration or Buyer Order Verification */}
          <div className="lg:col-span-7 space-y-6">
            {!historyOnly && (user?.role === "artisan" || user?.role === "admin") && (
              <section className="rounded-3xl border border-[#B68B45]/40 bg-[#FFFCF6] p-6 shadow-xs space-y-4">
                <h2 className="font-heritage text-2xl font-bold text-[#722F37]">
                  Register Fabric Fingerprint (For Sellers)
                </h2>
                <p className="text-sm text-[#26231F]/80">
                  Photograph the distinctive border, pallu, or weave motif in bright natural light before dispatching.
                </p>

                <form onSubmit={(e) => void handleRegisterFingerprint(e)} className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-[#26231F]">Product</label>
                      <select
                        required
                        value={regProductId}
                        onChange={(e) => setRegProductId(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
                      >
                        <option value="">Select product...</option>
                        {sellerProducts.map((p) => (
                          <option key={p.id} value={p.id}>
                            #{p.id} — {p.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-[#26231F]">Piece Code</label>
                      <input
                        type="text"
                        value={regPieceCode}
                        onChange={(e) => setRegPieceCode(e.target.value)}
                        placeholder="e.g. SAMB-01"
                        className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-[#26231F]">Cloth Region</label>
                      <select
                        value={regRegionLabel}
                        onChange={(e) => setRegRegionLabel(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
                      >
                        <option value="overall">Overall Garment</option>
                        <option value="close_up_texture">Close-up Weave Texture</option>
                        <option value="pallu_border">Distinctive Border / Pallu / Motif</option>
                      </select>
                    </div>
                  </div>

                  <input
                    type="text"
                    value={regNotes}
                    onChange={(e) => setRegNotes(e.target.value)}
                    placeholder="Capture notes (e.g. morning sunlight on cotton pallu)"
                    className="w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
                  />

                  <ImageUploadControl
                    label="Reference Cloth Photograph"
                    helperText="Avoid flash glare and blurry motion."
                    preserveFingerprintQuality
                    onFilesSelected={setRegFiles}
                    buttonSize="large"
                  />

                  <button
                    type="submit"
                    disabled={!regProductId || regFiles.length === 0}
                    className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-[#722F37] px-6 py-2.5 text-sm font-semibold text-[#FFFCF6] hover:bg-[#5A2229] disabled:opacity-50 cursor-pointer"
                  >
                    <Camera className="h-5 w-5" /> Register Fabric Fingerprint
                  </button>
                </form>

                {regResult && (
                  <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-xs text-emerald-950">
                    Registered Fingerprint ID: <strong>#{String(regResult.fingerprint_id)}</strong> • Piece:{" "}
                    <strong>{String(regResult.piece_code)}</strong> • Quality: {String(regResult.quality_status)}
                  </div>
                )}
              </section>
            )}

            {!historyOnly && (
              <section className="rounded-3xl border border-[#B68B45]/40 bg-[#FFFCF6] p-6 shadow-xs space-y-4">
                <h2 className="font-heritage text-2xl font-bold text-[#722F37]">
                  Verify Received Cloth Against Registered Reference
                </h2>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-[#26231F]">Authorized Order</label>
                    <select
                      aria-label="Authorized Order"
                      value={selectedOrderId ?? ""}
                      onChange={(e) => {
                        const oid = e.target.value ? Number(e.target.value) : null;
                        setSelectedOrderId(oid);
                        const matchOrd = orders.find((o) => o.id === oid);
                        if (matchOrd?.registered_fingerprint_id) {
                          setSelectedFpId(matchOrd.registered_fingerprint_id);
                        }
                      }}
                      className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
                    >
                      <option value="">Select order (optional for buyers)...</option>
                      {orders.map((o) => (
                        <option key={o.id} value={o.id}>
                          #{o.id} ({o.order_code}) — {o.product_name || `Product #${o.product_id}`}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#26231F]">Registered Fingerprint</label>
                    <select
                      value={selectedFpId ?? ""}
                      onChange={(e) => setSelectedFpId(e.target.value ? Number(e.target.value) : null)}
                      className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
                    >
                      <option value="">Select fingerprint reference...</option>
                      {fingerprints.map((fp) => (
                        <option key={String(fp.fingerprint_id)} value={String(fp.fingerprint_id)}>
                          FP #{String(fp.fingerprint_id)} — {String(fp.piece_code)} ({String(fp.region_label)})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {refBlobUrl && (
                  <div className="rounded-2xl border border-[#EDE2D4] bg-[#F7F3EA] p-3">
                    <div className="text-xs font-semibold text-[#722F37] mb-2">
                      Registered Reference Swatch Photo (FP #{selectedFpId})
                    </div>
                    <img
                      src={refBlobUrl}
                      alt="Registered cloth reference"
                      className="max-h-56 w-auto rounded-xl object-contain border border-[#B68B45]/40"
                    />
                  </div>
                )}

                <ImageUploadControl
                  label="Capture or Upload Received Cloth Photo"
                  helperText="Match the same corner/motif shown in the registered reference photo above."
                  preserveFingerprintQuality
                  onFilesSelected={setVerifyFiles}
                  buttonSize="large"
                />

                <button
                  type="button"
                  disabled={verifying || verifyFiles.length === 0 || (!selectedFpId && !selectedOrderId)}
                  onClick={() => void handleRunVerification()}
                  className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-[#722F37] px-6 py-3 text-base font-semibold text-[#FFFCF6] hover:bg-[#5A2229] disabled:opacity-50 cursor-pointer"
                >
                  <ShieldCheck className="h-5 w-5" />
                  {verifying ? "Running Hybrid CV Verification..." : "Verify Fabric Photo"}
                </button>

                {verifyResult && (
                  <div className={`rounded-2xl border-2 p-5 space-y-3 ${outcomeCard.boxClass}`}>
                    <div className="flex items-start gap-3">
                      {outcomeCard.icon}
                      <div>
                        <div className="text-xs font-bold uppercase tracking-wider">{outcomeKey}</div>
                        <h3 className="font-heritage text-2xl font-bold">{outcomeCard.title}</h3>
                        <p className="mt-1 text-sm">{outcomeCard.subtitle}</p>
                      </div>
                    </div>

                    {aiExplanation && (
                      <div className="rounded-xl bg-white/80 p-3 text-sm text-[#26231F] border border-black/10">
                        <div className="text-xs font-bold text-[#722F37] mb-1">WeaveID AI Explanation</div>
                        {aiExplanation}
                      </div>
                    )}

                    {/* Buyer Post-Verification Decision Controls (Never Auto-Releases) */}
                    {user?.role === "buyer" && selectedOrderId && (
                      <div className="flex flex-wrap gap-2.5 pt-2">
                        {outcomeKey === "MATCH" ? (
                          <button
                            type="button"
                            onClick={() => void handleAcceptDelivery(false)}
                            className="rounded-xl bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900 cursor-pointer"
                          >
                            Confirm Receipt &amp; Accept Delivery
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => void handleAcceptDelivery(true)}
                            className="rounded-xl border border-[#722F37] bg-white px-4 py-2 text-sm font-semibold text-[#722F37] cursor-pointer"
                          >
                            Manual Review: Accept Delivery Anyway
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => void handleRaiseDispute()}
                          className="rounded-xl bg-red-800 px-4 py-2 text-sm font-semibold text-white hover:bg-red-900 cursor-pointer"
                        >
                          Raise Dispute &amp; Freeze Escrow
                        </button>
                      </div>
                    )}

                    {/* Collapsible Technical Metrics */}
                    <div>
                      <button
                        type="button"
                        onClick={() => setShowAdvanced((s) => !s)}
                        className="inline-flex items-center gap-1 text-xs font-semibold underline cursor-pointer"
                      >
                        {showAdvanced ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                        {showAdvanced ? "Hide Advanced Technical Metrics" : "Show Advanced Details (SIFT / ORB / RANSAC / DINOv2)"}
                      </button>
                      {showAdvanced && (
                        <div className="mt-2.5 rounded-xl bg-white/90 p-3 text-xs text-[#26231F] space-y-1.5 border border-black/10">
                          <div>Image Quality Gate: {verifyResult.image_quality_status || verifyResult.quality_status}</div>
                          <div>SIFT Matches: {verifyResult.sift_match_count ?? "N/A"} | ORB Matches: {verifyResult.orb_match_count ?? "N/A"}</div>
                          <div>RANSAC Inliers: {verifyResult.ransac_inlier_count ?? "N/A"} | Spatial Coverage: {verifyResult.spatial_coverage ?? "N/A"}</div>
                          <div>DINOv2 Cosine Similarity (uncalibrated visual similarity): {verifyResult.dinov2_similarity ?? "N/A"}</div>
                          <div>Backend Explanation: {verifyResult.decision_explanation}</div>
                          {verifyResult.matching_visualization_url && (
                            <img
                              src={verifyResult.matching_visualization_url}
                              alt="Keypoint match visualization"
                              className="mt-2 max-h-48 rounded-lg border"
                            />
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </section>
            )}

            {/* Verification History */}
            <section className="rounded-3xl border border-[#EDE2D4] bg-[#FFFCF6] p-6 space-y-3">
              <h2 className="font-heritage text-xl font-bold text-[#722F37]">
                Verification History {selectedFpId ? `(Fingerprint #${selectedFpId})` : ""}
              </h2>
              {fpHistory.length === 0 ? (
                <p className="text-sm text-[#26231F]/70">
                  Select a registered fingerprint above to inspect historical verification attempts.
                </p>
              ) : (
                <div className="space-y-2">
                  {fpHistory.map((rec) => (
                    <div key={rec.verification_id} className="rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/70 p-3 text-xs flex justify-between gap-2">
                      <div>
                        <span className="font-bold text-[#722F37]">#{rec.verification_id} {rec.verification_status}</span>
                        <div className="text-[#26231F]/80">{rec.decision_explanation}</div>
                      </div>
                      <div className="text-right shrink-0 text-[#26231F]/65">
                        SIFT: {rec.sift_match_count ?? "-"} / Inliers: {rec.ransac_inlier_count ?? "-"}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          {/* Right Column: AI Photography & Verification Guide */}
          <div className="lg:col-span-5">
            <AiAssistantWidget
              orderId={selectedOrderId}
              fingerprintId={selectedFpId}
              verificationId={verifyResult?.verification_id ?? null}
              verificationOutcome={verifyResult?.verification_status ?? null}
              verificationQuality={verifyResult?.image_quality_status ?? null}
              onRetakeVerificationPhoto={() => {
                setVerifyFiles([]);
                setVerifyResult(null);
                setAiExplanation(null);
              }}
              currentPage="fabric-verification"
              contextSummaryLabel={
                verifyResult
                  ? `Verification #${verifyResult.verification_id} (${verifyResult.verification_status})`
                  : selectedFpId
                    ? `Fabric Fingerprint #${selectedFpId}`
                    : "Fabric Verification Centre"
              }
            />
          </div>
        </div>
      </main>
    </div>
  );
}
