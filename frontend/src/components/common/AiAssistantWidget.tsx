import { Fragment, type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Room } from "livekit-client";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  Camera,
  CheckCircle2,
  History,
  IndianRupee,
  Mic,
  MicOff,
  Package,
  PhoneOff,
  RotateCcw,
  Search,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Users,
  Volume2,
  Wallet,
} from "lucide-react";
import { aiApi, apiUrl, type DiagnosticTraceEntry, getStoredToken, voiceApi } from "../../api/client";
import { useAuth } from "../../contexts/AuthContext";
import { useLanguage } from "../../contexts/LanguageContext";
import { LanguageSwitcher } from "./LanguageSwitcher";

function renderInlineMarkdown(line: string): ReactNode[] {
  const parts = line.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={idx}>{part.slice(1, -1)}</em>;
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

function renderFormattedMessage(text: string): ReactNode {
  const lines = text.split("\n");
  return lines.map((rawLine, lineIdx) => {
    const line = rawLine.replace(/^\s*[-*]\s+/, "• ");
    return (
      <Fragment key={lineIdx}>
        {renderInlineMarkdown(line)}
        {lineIdx < lines.length - 1 ? "\n" : null}
      </Fragment>
    );
  });
}

export interface AiChatEntry {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  imagePreview?: string;
}

interface AiAssistantWidgetProps {
  catalogueId?: string | null;
  productId?: number | null;
  orderId?: number | null;
  escrowId?: number | null;
  negotiationId?: number | null;
  fingerprintId?: number | null;
  verificationId?: number | null;
  currentPage?: string;
  contextSummaryLabel?: string;
  verificationOutcome?: string | null;
  verificationQuality?: string | null;
  onRetakeVerificationPhoto?: () => void;
  compact?: boolean;
  onVoiceTranscript?: (text: string) => void;
  initialPrompt?: string;
}

export function AiAssistantWidget({
  catalogueId = null,
  productId = null,
  orderId = null,
  escrowId = null,
  negotiationId = null,
  fingerprintId = null,
  verificationId = null,
  currentPage = "",
  contextSummaryLabel = "",
  verificationOutcome = null,
  verificationQuality = null,
  onRetakeVerificationPhoto,
  compact = false,
  onVoiceTranscript,
  initialPrompt = "",
}: AiAssistantWidgetProps) {
  const { user, registerVoiceCleanup } = useAuth();
  const { language, languageName, t } = useLanguage();
  const navigate = useNavigate();

  const [messages, setMessages] = useState<AiChatEntry[]>([]);
  const [input, setInput] = useState(initialPrompt);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Voice WebRTC state
  const [voiceStatus, setVoiceStatus] = useState<"idle" | "connecting" | "listening" | "speaking" | "ended">("idle");
  const [muted, setMuted] = useState(false);
  const [volume, setVolume] = useState(1);
  const [micState, setMicState] = useState<string>("Ready (click Start Voice)");
  const [transcriptLines, setTranscriptLines] = useState<string[]>([]);
  const [voiceLimitNote, setVoiceLimitNote] = useState<string | null>(null);
  const [voiceContextNote, setVoiceContextNote] = useState<string | null>(null);
  const [voiceSecondsLeft, setVoiceSecondsLeft] = useState<number | null>(null);
  const [savedSessions, setSavedSessions] = useState<Array<{ session_key: string; created_at: string }>>([]);
  const [showHistory, setShowHistory] = useState(false);

  // Integration Diagnostics state
  const [showDiagnostics, setShowDiagnostics] = useState(false);
  const [diagEntries, setDiagEntries] = useState<DiagnosticTraceEntry[]>([]);
  const [lastTraceSummary, setLastTraceSummary] = useState<{
    correlationId: string;
    contextFields: string[];
    toolsCalled: string[];
    httpStatus?: number;
    latencyMs?: number;
  } | null>(null);

  const roomRef = useRef<Room | null>(null);
  const activeRoomNameRef = useRef<string | null>(null);
  const audioContainerRef = useRef<HTMLDivElement>(null);
  const photoInputRef = useRef<HTMLInputElement>(null);
  const lastAssistantTextRef = useRef<string>("");

  const roleTitle = user?.role === "buyer" ? t("buyerAssistantRole") : t("sellerAssistantRole");

  const contextPayload = useMemo(
    () => ({
      current_page: currentPage || null,
      catalogue_id: catalogueId || null,
      product_id: productId ?? null,
      negotiation_id: negotiationId ?? null,
      order_id: orderId ?? null,
      escrow_id: escrowId ?? null,
      fingerprint_id: fingerprintId ?? null,
      verification_id: verificationId ?? null,
    }),
    [currentPage, catalogueId, productId, negotiationId, orderId, escrowId, fingerprintId, verificationId],
  );

  // Reset AI conversation session whenever the user switches entity/page context (e.g., W003 -> W001) or logs out
  const contextKey = useMemo(
    () =>
      JSON.stringify([
        user?.id ?? 0,
        user?.role ?? "",
        currentPage,
        catalogueId ?? "",
        productId ?? "",
        orderId ?? "",
        escrowId ?? "",
        negotiationId ?? "",
        fingerprintId ?? "",
        verificationId ?? "",
      ]),
    [user?.id, user?.role, currentPage, catalogueId, productId, orderId, escrowId, negotiationId, fingerprintId, verificationId],
  );

  useEffect(() => {
    setSessionId(null);
    setMessages([]);
    setInput(initialPrompt);
    setError(null);
    setVoiceContextNote(null);
    lastAssistantTextRef.current = "";
  }, [contextKey, initialPrompt]);

  const activeContextChip = useMemo(() => {
    if (contextSummaryLabel) return contextSummaryLabel;
    if (catalogueId) return `Catalogue Reference ${catalogueId}`;
    if (productId) return `Product #${productId}`;
    if (escrowId) return `Escrow #${escrowId}`;
    if (orderId) return `Order #${orderId}`;
    if (verificationId) return `Verification #${verificationId}`;
    if (fingerprintId) return `Fingerprint #${fingerprintId}`;
    if (currentPage) return currentPage;
    return "General Workspace";
  }, [contextSummaryLabel, catalogueId, productId, escrowId, orderId, verificationId, fingerprintId, currentPage]);

  const cleanupVoice = useCallback(async () => {
    const rName = activeRoomNameRef.current;
    activeRoomNameRef.current = null;
    if (roomRef.current) {
      try {
        await roomRef.current.disconnect();
      } catch {
        // ignore disconnect errors
      }
      roomRef.current = null;
    }
    if (audioContainerRef.current) {
      audioContainerRef.current.innerHTML = "";
    }
    if (rName) {
      await voiceApi.end(rName).catch(() => undefined);
    }
    registerVoiceCleanup(null, null);
    setVoiceStatus("idle");
    setVoiceSecondsLeft(null);
    setMuted(false);
    setMicState("Inactive");
  }, [registerVoiceCleanup]);

  useEffect(() => {
    const onBeforeUnload = () => {
      const rName = activeRoomNameRef.current;
      const tok = getStoredToken();
      if (rName && tok) {
        void fetch(apiUrl("/api/voice/end"), {
          method: "POST",
          keepalive: true,
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${tok}`,
          },
          body: JSON.stringify({ room_name: rName }),
        }).catch(() => undefined);
      }
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    window.addEventListener("pagehide", onBeforeUnload);
    return () => {
      window.removeEventListener("beforeunload", onBeforeUnload);
      window.removeEventListener("pagehide", onBeforeUnload);
      if (activeRoomNameRef.current) {
        void cleanupVoice();
      }
    };
  }, [cleanupVoice]);

  useEffect(() => {
    if (voiceSecondsLeft === null) return;
    if (voiceSecondsLeft <= 0) {
      setVoiceLimitNote("Voice session automatically ended after the maximum duration limit cleanly.");
      void cleanupVoice();
      return;
    }
    const timer = window.setInterval(() => {
      setVoiceSecondsLeft((prev) => (prev !== null ? prev - 1 : null));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [voiceSecondsLeft, cleanupVoice]);

  useEffect(() => {
    if (audioContainerRef.current) {
      audioContainerRef.current.querySelectorAll("audio").forEach((el) => {
        el.volume = volume;
      });
    }
  }, [volume]);

  const refreshDiagnostics = useCallback(async () => {
    if (!user) return;
    try {
      const rows = await aiApi.diagnostics(8);
      setDiagEntries(rows);
    } catch {
      // non-fatal
    }
  }, [user]);

  const sendTextMessage = async (textOverride?: string) => {
    const msg = (textOverride ?? input).trim();
    if (!msg || sending) return;
    setError(null);
    if (!textOverride) setInput("");
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", content: msg }]);
    setSending(true);
    try {
      const res = await aiApi.chat({
        message: msg,
        session_id: sessionId,
        language,
        ...contextPayload,
      });
      setSessionId(res.session_id);
      lastAssistantTextRef.current = res.reply;
      setLastTraceSummary({
        correlationId: res.correlation_id,
        contextFields: res.context_fields,
        toolsCalled: res.tools_called,
        httpStatus: res.http_status,
        latencyMs: res.latency_ms,
      });
      setMessages((prev) => [...prev, { id: `a-${Date.now()}`, role: "assistant", content: res.reply }]);
      if (showDiagnostics) void refreshDiagnostics();
    } catch (e) {
      const reason = e instanceof Error ? e.message : "Network or Lyzr unavailable";
      setError(
        `AI assistant requires active internet & Lyzr service (${reason}). You can retry, use local catalogue/orders/verification offline, or continue manually.`,
      );
    } finally {
      setSending(false);
    }
  };

  const runToolAction = async (action: string, displayLabel: string, question: string) => {
    if (sending) return;
    setError(null);
    setMessages((prev) => [...prev, { id: `u-tool-${Date.now()}`, role: "user", content: displayLabel }]);
    setSending(true);
    try {
      const res = await aiApi.toolAction({
        action,
        question,
        language,
        ...contextPayload,
      });
      lastAssistantTextRef.current = res.answer;
      setLastTraceSummary({
        correlationId: res.correlation_id,
        contextFields: res.context_fields,
        toolsCalled: res.tools_called,
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-tool-${Date.now()}`,
          role: "assistant",
          content: `${res.answer}\n(${res.disclaimer})`,
        },
      ]);
      if (showDiagnostics) void refreshDiagnostics();
    } catch (e) {
      setError(e instanceof Error ? e.message : `Unable to run ${action}`);
    } finally {
      setSending(false);
    }
  };

  const askEscrowFinancialStatus = async () => {
    setError(null);
    setSending(true);
    try {
      const res = await aiApi.voiceFinancialQuery({
        order_id: orderId,
        escrow_id: escrowId,
        question: `Explain my real escrow balances, milestones, and pending actions simply in ${languageName}.`,
        language,
      });
      lastAssistantTextRef.current = res.answer;
      setMessages((prev) => [
        ...prev,
        { id: `u-${Date.now()}`, role: "user", content: "Check my live payment & milestone status" },
        { id: `a-${Date.now()}`, role: "assistant", content: `${res.answer}\n(${res.disclaimer})` },
      ]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to load escrow financial answer");
    } finally {
      setSending(false);
    }
  };

  const handlePhotoUpload = async (file: File | undefined) => {
    if (!file) return;
    setError(null);
    const previewUrl = URL.createObjectURL(file);
    setMessages((prev) => [
      ...prev,
      {
        id: `img-${Date.now()}`,
        role: "user",
        content: `Uploaded photo: ${file.name}`,
        imagePreview: previewUrl,
      },
    ]);
    setSending(true);
    try {
      const res = await aiApi.analyzeImage(
        file,
        user?.role === "buyer"
          ? `What textile characteristics or matching catalogue/artisan garments match this photo? Answer simply in ${languageName}.`
          : `Help describe this garment photo clearly for an artisan listing in ${languageName}.`,
        language,
        contextPayload,
      );
      lastAssistantTextRef.current = res.reply;
      if (res.correlation_id) {
        setLastTraceSummary({
          correlationId: res.correlation_id,
          contextFields: res.context_fields ?? [],
          toolsCalled: ["pillow_image_inspection"],
        });
      }
      const suggestions = [
        ...res.suggested_products.map((p) => `• Artisan Listing: ${p.name} (${p.textile_style})`),
        ...res.suggested_catalogue_items.map((c) => `• Reference Catalogue: ${c.name} (${c.region})`),
      ].join("\n");
      setMessages((prev) => [
        ...prev,
        {
          id: `a-img-${Date.now()}`,
          role: "assistant",
          content: `${res.reply}\n\n${suggestions ? suggestions + "\n\n" : ""}[Note: ${res.vision_note}]`,
        },
      ]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to inspect uploaded photo");
    } finally {
      setSending(false);
    }
  };

  const startVoiceCall = async () => {
    if (voiceStatus === "connecting" || voiceStatus === "listening" || voiceStatus === "speaking") return;
    setError(null);
    setVoiceLimitNote(null);
    setVoiceContextNote(null);
    setVoiceStatus("connecting");
    setMicState("Requesting microphone & secure LiveKit room...");

    if (user?.role === "buyer") {
      setVoiceLimitNote(
        "Notice: Lyzr Voice connects directly to your LiveKit room and attempts text-stream context sync; " +
          "for exact SQLite prices, inventory, and tool actions, use the text/photo chat or contextual quick buttons below.",
      );
    }

    try {
      const start = await voiceApi.start(language, contextPayload);
      activeRoomNameRef.current = start.room_name;
      registerVoiceCleanup(cleanupVoice, start.room_name);
      if (start.voice_context_prompt) {
        setVoiceContextNote(
          `Synced context (${start.context_label || activeContextChip}): ${start.voice_context_prompt}`,
        );
      }

      const { Room, RoomEvent, Track } = await import("livekit-client");
      const room = new Room({ adaptiveStream: true, dynacast: true });
      roomRef.current = room;

      room.on(RoomEvent.TrackSubscribed, (track) => {
        if (track.kind === Track.Kind.Audio && audioContainerRef.current) {
          const audioEl = track.attach();
          audioEl.volume = volume;
          audioContainerRef.current.appendChild(audioEl);
          setVoiceStatus("speaking");
        }
      });

      room.on(RoomEvent.ActiveSpeakersChanged, (speakers) => {
        if (speakers.some((s) => !s.isLocal)) {
          setVoiceStatus("speaking");
        } else if (roomRef.current) {
          setVoiceStatus("listening");
        }
      });

      room.on(RoomEvent.TranscriptionReceived, (segments, participant) => {
        const who = participant?.isLocal ? "You" : "WeaveID AI";
        const text = segments.map((s) => s.text).join(" ").trim();
        if (text) {
          setTranscriptLines((prev) => [...prev.slice(-15), `${who}: ${text}`]);
          if (participant?.isLocal && onVoiceTranscript) onVoiceTranscript(text);
        }
      });

      room.on(RoomEvent.Disconnected, () => {
        void cleanupVoice();
      });

      await room.connect(start.livekit_url, start.token);

      // Push non-secret context snapshot into LiveKit room text stream / data channel (safe, non-fatal if agent doesn't subscribe)
      if (start.voice_context_prompt) {
        const localP = room.localParticipant as unknown as {
          sendText?: (text: string, options?: { topic?: string }) => Promise<unknown>;
          publishData?: (data: Uint8Array, options?: { reliable?: boolean; topic?: string }) => Promise<void>;
        };
        try {
          if (typeof localP.sendText === "function") {
            await localP.sendText(`[WeaveID Active Context] ${start.voice_context_prompt}`, { topic: "lk.chat" });
          } else if (typeof localP.publishData === "function") {
            const bytes = new TextEncoder().encode(
              JSON.stringify({ type: "weaveid_context", summary: start.voice_context_prompt }),
            );
            await localP.publishData(bytes, { reliable: true, topic: "weaveid.context" });
          }
        } catch {
          // LiveKit agent may not accept client text topics; continue audio session cleanly
        }
      }

      await room.localParticipant.setMicrophoneEnabled(true);
      setMuted(false);
      setVoiceStatus("listening");
      setVoiceSecondsLeft(start.max_duration_seconds || 300);
      setMicState(`Connected (${start.room_name})`);
    } catch (e) {
      setError(
        e instanceof Error
          ? `Voice connection failed (${e.message}). You can continue using text chat anytime.`
          : "Voice connection failed. Please allow microphone access or use text chat.",
      );
      await cleanupVoice();
    }
  };

  const toggleMute = async () => {
    if (!roomRef.current) return;
    const nextMuted = !muted;
    try {
      await roomRef.current.localParticipant.setMicrophoneEnabled(!nextMuted);
      setMuted(nextMuted);
      setMicState(nextMuted ? "Microphone muted" : "Listening");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not toggle microphone");
    }
  };

  const interruptAudio = () => {
    if (audioContainerRef.current) {
      audioContainerRef.current.querySelectorAll("audio").forEach((el) => {
        el.pause();
      });
    }
    setVoiceStatus(roomRef.current ? "listening" : "idle");
  };

  const speakExplanationSlower = () => {
    void sendTextMessage(`Please explain that again much more slowly and in simple short sentences in ${languageName}.`);
  };

  const repeatLast = () => {
    const prev = lastAssistantTextRef.current;
    if (prev) {
      void sendTextMessage(`Please repeat and clarify your last explanation simply in ${languageName}.`);
    } else {
      void sendTextMessage(`Greet me in ${languageName} and tell me how you can help me on this page.`);
    }
  };

  const loadHistory = async () => {
    setShowHistory((v) => !v);
    try {
      const list = await aiApi.sessions();
      setSavedSessions(list.slice(0, 8));
    } catch {
      // ignore
    }
  };

  const openSession = async (key: string) => {
    try {
      const msgs = await aiApi.sessionMessages(key);
      setSessionId(key);
      setMessages(
        msgs.map((m) => ({
          id: String(m.id),
          role: m.role === "assistant" ? "assistant" : "user",
          content: m.content,
        })),
      );
      setShowHistory(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load session history");
    }
  };

  const isVerificationContext = Boolean(fingerprintId || verificationId || currentPage.includes("verif"));
  const isOrderEscrowContext = Boolean(
    orderId || escrowId || currentPage.includes("order") || currentPage.includes("escrow") || currentPage.includes("money"),
  );
  const isBuyerClothingContext = user?.role === "buyer" && Boolean(catalogueId || productId) && !isVerificationContext;
  const isSellerProductContext = user?.role === "artisan" && Boolean(productId) && !isVerificationContext;
  const isSellerGeneralContext = user?.role === "artisan" && !isSellerProductContext && !isVerificationContext;

  const voiceActive = voiceStatus === "connecting" || voiceStatus === "listening" || voiceStatus === "speaking";

  return (
    <section
      aria-label="WeaveID AI & Voice Assistant"
      className="rounded-2xl border border-[#B68B45]/40 bg-[#FFFCF6] shadow-sm overflow-hidden"
    >
      <div className="weave-border-top flex flex-wrap items-center justify-between gap-2 bg-[#722F37] px-4 py-3 text-[#FFFCF6]">
        <div className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-[#F7F3EA]" />
          <div>
            <div className="font-heritage text-lg font-bold leading-tight">{roleTitle}</div>
            <div className="text-xs text-[#F7F3EA]/80">
              Lyzr Core Intelligence &amp; Multilingual Voice ({languageName})
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {user && (
            <button
              type="button"
              onClick={() => {
                const next = !showDiagnostics;
                setShowDiagnostics(next);
                if (next) void refreshDiagnostics();
              }}
              className="inline-flex items-center gap-1 rounded-lg bg-[#5A2229] px-2.5 py-1.5 text-xs text-[#F7F3EA] hover:bg-[#481b20] cursor-pointer"
              title="Inspect non-secret AI context & tool call telemetry"
            >
              <Activity className="h-3.5 w-3.5" /> Dev Diagnostics
            </button>
          )}
          <button
            type="button"
            onClick={() => void loadHistory()}
            className="inline-flex items-center gap-1 rounded-lg bg-[#5A2229] px-2.5 py-1.5 text-xs text-[#F7F3EA] hover:bg-[#481b20] cursor-pointer"
          >
            <History className="h-3.5 w-3.5" /> History
          </button>
          <LanguageSwitcher compact />
        </div>
      </div>

      {/* Active Page / Product Context Pill */}
      <div
        data-testid="ai-active-context"
        className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EDE2D4] bg-[#EDE2D4]/45 px-4 py-2 text-xs text-[#722F37]"
      >
        <div className="flex items-center gap-1.5 font-semibold">
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700 shrink-0" />
          <span>Active AI Context: {activeContextChip}</span>
        </div>
        {lastTraceSummary && (
          <span className="font-mono text-[11px] text-[#26231F]/70">
            Trace: {lastTraceSummary.correlationId} · Fields: {lastTraceSummary.contextFields.join(", ") || "role"}
          </span>
        )}
      </div>

      {/* Voice Controls & Page-Contextual Quick Actions */}
      <div className="border-b border-[#EDE2D4] bg-[#F7F3EA] p-4">
        <div className="flex flex-wrap items-center gap-2.5">
          {!voiceActive ? (
            <button
              type="button"
              onClick={() => void startVoiceCall()}
              className="inline-flex min-h-12 items-center gap-2 rounded-2xl bg-[#722F37] px-5 py-2.5 text-sm font-semibold text-[#FFFCF6] shadow-sm hover:bg-[#5A2229] cursor-pointer"
            >
              <Mic className="h-5 w-5" />
              {t("startVoice")}
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void cleanupVoice()}
              className="inline-flex min-h-12 items-center gap-2 rounded-2xl bg-red-800 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-red-900 cursor-pointer"
            >
              <PhoneOff className="h-5 w-5" />
              {t("endVoice")}
            </button>
          )}

          {voiceActive && (
            <>
              <button
                type="button"
                onClick={() => void toggleMute()}
                className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-[#722F37]/40 bg-[#FFFCF6] px-3.5 py-1.5 text-xs font-semibold text-[#722F37] cursor-pointer"
              >
                {muted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                {muted ? t("unmute") : t("mute")}
              </button>
              <button
                type="button"
                onClick={interruptAudio}
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#B68B45]/50 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#26231F] cursor-pointer"
              >
                Interrupt
              </button>
              {voiceSecondsLeft !== null && (
                <span className="rounded-lg bg-[#EDE2D4] px-2.5 py-1 text-xs font-mono font-semibold text-[#722F37]">
                  {Math.floor(voiceSecondsLeft / 60)}:{String(voiceSecondsLeft % 60).padStart(2, "0")}
                </span>
              )}
            </>
          )}

          {/* Contextual Quick Actions */}
          {isVerificationContext && (
            <>
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  void sendTextMessage(
                    `Give me 4 simple tips in ${languageName} on daylight, focus, and camera distance to photograph this fabric clearly.`,
                  )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#EDE2D4] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#e5d6c3] cursor-pointer"
              >
                <Camera className="h-3.5 w-3.5" /> How to Take a Photo
              </button>
              {(verificationId || fingerprintId) && (
                <button
                  type="button"
                  disabled={sending}
                  onClick={() =>
                    void runToolAction(
                      "verification_explain",
                      "Explain this fabric verification result",
                      `Explain verification outcome (${verificationOutcome || "latest"}, quality: ${verificationQuality || "checked"}) in simple terms in ${languageName}.`,
                    )
                  }
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
                >
                  <ShieldCheck className="h-3.5 w-3.5" /> Explain Verification Result
                </button>
              )}
              {onRetakeVerificationPhoto && (
                <button
                  type="button"
                  onClick={onRetakeVerificationPhoto}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#B68B45]/50 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#26231F] hover:bg-[#EDE2D4] cursor-pointer"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Retake Photograph
                </button>
              )}
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  void sendTextMessage(
                    `I need help understanding fabric verification steps, unclear/mismatch results, or opening a dispute cleanly in ${languageName}.`,
                  )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
              >
                <ShieldAlert className="h-3.5 w-3.5" /> Get Help
              </button>
            </>
          )}

          {isBuyerClothingContext && (
            <>
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  void sendTextMessage(
                    `Which state or region makes this garment, what fabric/style is it, and is it directly purchasable or a catalogue reference? Answer in ${languageName}.`,
                  )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#EDE2D4] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#e5d6c3] cursor-pointer"
              >
                <Sparkles className="h-3.5 w-3.5" /> Tell Me About This Cloth
              </button>
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  void sendTextMessage(
                    `What is the price of this item and is this an indicative reference price or a live artisan listing? Answer in ${languageName}.`,
                  )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
              >
                <IndianRupee className="h-3.5 w-3.5" /> Explain Its Price
              </button>
              {catalogueId ? (
                <button
                  type="button"
                  disabled={sending}
                  onClick={() =>
                    void runToolAction(
                      "catalogue_similar",
                      "Find similar live artisan clothing",
                      `Find matching or similar artisan listings for catalogue item ${catalogueId} in ${languageName}.`,
                    )
                  }
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#B68B45]/50 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#26231F] hover:bg-[#EDE2D4] cursor-pointer"
                >
                  <Search className="h-3.5 w-3.5" /> Find Similar Clothes
                </button>
              ) : (
                <button
                  type="button"
                  disabled={sending}
                  onClick={() =>
                    void sendTextMessage(
                      `Suggest similar regional handloom or woven styles and care tips for this listing in ${languageName}.`,
                    )
                  }
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#B68B45]/50 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#26231F] hover:bg-[#EDE2D4] cursor-pointer"
                >
                  <Search className="h-3.5 w-3.5" /> Find Similar Clothes
                </button>
              )}
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  catalogueId
                    ? void runToolAction(
                        "catalogue_similar",
                        "Find sellers for this garment",
                        `Which verified or live WeaveID sellers list clothing matching ${catalogueId}, and can I buy it directly or post a custom request? Answer in ${languageName}.`,
                      )
                    : void sendTextMessage(
                        `Tell me about the artisan seller listing this garment, available stock, and how I can order or negotiate directly in ${languageName}.`,
                      )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
              >
                <Users className="h-3.5 w-3.5" /> Find Sellers
              </button>
            </>
          )}

          {isSellerProductContext && (
            <>
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  void runToolAction(
                    "find_buyers",
                    "Find buyers for this product",
                    `Run live buyer matching for this product and summarize the best simulated buyers in ${languageName}.`,
                  )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#EDE2D4] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#e5d6c3] cursor-pointer"
              >
                <Users className="h-3.5 w-3.5" /> Find Buyers
              </button>
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  void runToolAction(
                    "suggest_price",
                    "Suggest a safe price range",
                    `Suggest a margin-protected asking price range for this product simply in ${languageName}.`,
                  )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
              >
                <IndianRupee className="h-3.5 w-3.5" /> Suggest a Price
              </button>
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  void runToolAction(
                    "inventory_check",
                    "Check product stock",
                    `Report available, reserved, and sold stock for this listing in ${languageName}.`,
                  )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#B68B45]/50 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#26231F] hover:bg-[#EDE2D4] cursor-pointer"
              >
                <Package className="h-3.5 w-3.5" /> Check Stock
              </button>
              {productId && (
                <button
                  type="button"
                  onClick={() => navigate(`/verify?productId=${productId}`)}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
                >
                  <ShieldCheck className="h-3.5 w-3.5" /> Register Fingerprint
                </button>
              )}
            </>
          )}

          {isSellerGeneralContext && (
            <>
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  void runToolAction(
                    "seller_earnings",
                    "How much money have I received?",
                    `Summarize how much simulated money I have received, how much is held in escrow, and my recent orders in ${languageName}.`,
                  )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#EDE2D4] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#e5d6c3] cursor-pointer"
              >
                <Wallet className="h-3.5 w-3.5" /> How Much Money Received?
              </button>
              <button
                type="button"
                disabled={sending}
                onClick={() =>
                  void sendTextMessage(
                    `Summarize my active listings, pending approvals, and what I should do next in simple ${languageName}.`,
                  )
                }
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#B68B45]/40 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#26231F] hover:bg-[#EDE2D4] cursor-pointer"
              >
                <Package className="h-3.5 w-3.5" /> My Listings &amp; Tasks
              </button>
            </>
          )}

          {isOrderEscrowContext && user && (
            <>
              {user.role === "buyer" && (
                <button
                  type="button"
                  disabled={sending}
                  onClick={() =>
                    void sendTextMessage(
                      `Summarize the current status, dispatch progress, and next steps for my active order simply in ${languageName}.`,
                    )
                  }
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
                >
                  <Package className="h-3.5 w-3.5" /> Track My Order
                </button>
              )}
              <button
                type="button"
                onClick={() => void askEscrowFinancialStatus()}
                disabled={sending}
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#EDE2D4] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#e5d6c3] cursor-pointer"
              >
                <Wallet className="h-3.5 w-3.5" /> Check Payment Status
              </button>
              {user.role === "buyer" && (
                <button
                  type="button"
                  onClick={() => navigate(orderId ? `/verify?orderId=${orderId}` : "/verify")}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#B68B45]/50 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
                >
                  <ShieldCheck className="h-3.5 w-3.5" /> Verify Received Cloth
                </button>
              )}
            </>
          )}

          {!isVerificationContext &&
            !isBuyerClothingContext &&
            !isSellerProductContext &&
            !isSellerGeneralContext &&
            !isOrderEscrowContext &&
            user?.role === "buyer" && (
              <>
                <button
                  type="button"
                  disabled={sending}
                  onClick={() =>
                    void sendTextMessage(
                      `Summarize my active buyer requirements and recent orders simply in ${languageName}.`,
                    )
                  }
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#EDE2D4] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#e5d6c3] cursor-pointer"
                >
                  <Package className="h-3.5 w-3.5" /> Track My Orders
                </button>
                <button
                  type="button"
                  onClick={() => void askEscrowFinancialStatus()}
                  disabled={sending}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#722F37]/30 bg-[#FFFCF6] px-3 py-1.5 text-xs font-semibold text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
                >
                  <Wallet className="h-3.5 w-3.5" /> Check Payment / Escrow Status
                </button>
              </>
            )}

          <button
            type="button"
            onClick={speakExplanationSlower}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#B68B45]/40 bg-[#FFFCF6] px-3 py-1.5 text-xs font-medium text-[#26231F] hover:bg-[#EDE2D4] cursor-pointer"
          >
            {t("speakSlower")}
          </button>
          <button
            type="button"
            onClick={repeatLast}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-[#B68B45]/40 bg-[#FFFCF6] px-3 py-1.5 text-xs font-medium text-[#26231F] hover:bg-[#EDE2D4] cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" /> {t("repeatLast")}
          </button>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs text-[#26231F]/80">
          <div className="flex items-center gap-2">
            <span
              className={`inline-block h-2.5 w-2.5 rounded-full ${
                voiceStatus === "listening"
                  ? "bg-emerald-600 animate-pulse"
                  : voiceStatus === "speaking"
                    ? "bg-[#B68B45] animate-pulse"
                    : voiceStatus === "connecting"
                      ? "bg-amber-500 animate-pulse"
                      : "bg-stone-400"
              }`}
            />
            <span className="font-semibold uppercase tracking-wide">
              {voiceStatus === "idle" ? "Ready" : voiceStatus}
            </span>
            <span>— {micState}</span>
          </div>
          <label className="inline-flex items-center gap-2">
            <Volume2 className="h-4 w-4 text-[#722F37]" />
            <span>Volume</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.1}
              value={volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              className="w-20 accent-[#722F37]"
            />
          </label>
        </div>

        {voiceContextNote && (
          <div className="mt-2.5 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs text-emerald-950">
            {voiceContextNote}
          </div>
        )}

        {voiceLimitNote && (
          <div className="mt-2.5 flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-950">
            <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5 text-amber-700" />
            <span>{voiceLimitNote}</span>
          </div>
        )}

        {transcriptLines.length > 0 && (
          <div className="mt-2.5 rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] p-2.5 text-xs max-h-28 overflow-y-auto space-y-1">
            <div className="font-semibold text-[#722F37]">Live Voice Transcript</div>
            {transcriptLines.map((line, i) => (
              <div key={i}>{line}</div>
            ))}
          </div>
        )}
      </div>

      {/* Developer Diagnostics Panel */}
      {showDiagnostics && (
        <div
          data-testid="ai-diagnostics-panel"
          className="border-b border-[#EDE2D4] bg-[#26231F] px-4 py-3 text-[11px] text-[#F7F3EA] space-y-2"
        >
          <div className="flex items-center justify-between">
            <span className="font-semibold text-[#EDE2D4]">
              Developer Integration Diagnostics (Zero Secrets / Redacted)
            </span>
            <button
              type="button"
              onClick={() => void refreshDiagnostics()}
              className="rounded border border-[#B68B45]/40 px-2 py-0.5 text-[10px] hover:bg-[#3a352f] cursor-pointer"
            >
              Refresh
            </button>
          </div>
          {diagEntries.length === 0 ? (
            <div className="text-[#EDE2D4]/70">No recent AI requests recorded in this server process yet.</div>
          ) : (
            <div className="max-h-40 overflow-y-auto space-y-1.5 font-mono">
              {diagEntries.map((d) => (
                <div key={d.correlation_id} className="rounded border border-white/10 bg-black/25 p-2 space-y-0.5">
                  <div>
                    <span className="text-emerald-300">{d.correlation_id}</span> · role={d.user_role} · channel=
                    {d.channel} · status={d.lyzr_http_status ?? "n/a"} · {d.latency_ms ?? "-"}ms
                  </div>
                  <div className="text-[#EDE2D4]/80">
                    page={d.current_page || "-"} · cat={d.selected_catalogue_id || "-"} · prod=
                    {d.selected_product_id ?? "-"} · fields=[{d.context_fields_included.join(",")}]
                  </div>
                  <div className="text-amber-200">
                    tools=[{d.backend_tools_called.join(",") || "none"}] · mode={d.source_mode}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {showHistory && savedSessions.length > 0 && (
        <div className="border-b border-[#EDE2D4] bg-[#F7F3EA]/60 p-3 text-xs">
          <div className="font-semibold text-[#722F37] mb-1.5">Recent Authenticated Sessions</div>
          <div className="flex flex-wrap gap-2">
            {savedSessions.map((s) => (
              <button
                key={s.session_key}
                type="button"
                onClick={() => void openSession(s.session_key)}
                className="rounded-lg border border-[#B68B45]/40 bg-[#FFFCF6] px-2.5 py-1 hover:bg-[#EDE2D4] cursor-pointer"
              >
                {s.session_key.slice(-10)}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Text & Image Messages */}
      <div className={`overflow-y-auto p-4 space-y-3 ${compact ? "max-h-64" : "max-h-96 min-h-56"}`}>
        {messages.length === 0 && (
          <div className="rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/70 p-4 text-sm text-[#26231F]/80">
            Ask a question about{" "}
            <strong className="text-[#722F37]">{activeContextChip}</strong> by typing, uploading a cloth photo, or using
            the quick buttons above. All prices, stock, matches, and escrow balances come strictly from the WeaveID
            database.
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
                m.role === "user"
                  ? "bg-[#722F37] text-[#FFFCF6]"
                  : "border border-[#EDE2D4] bg-[#F7F3EA] text-[#26231F]"
              }`}
            >
              {m.imagePreview && (
                <img src={m.imagePreview} alt="Uploaded textile" className="mb-2 h-32 w-auto rounded-lg object-cover" />
              )}
              {m.role === "assistant" ? renderFormattedMessage(m.content) : m.content}
            </div>
          </div>
        ))}
        {sending && <div className="text-xs italic text-[#722F37]">WeaveID Assistant is thinking...</div>}
      </div>

      {error && (
        <div className="mx-4 mb-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">
          {error}
        </div>
      )}

      {/* Input Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void sendTextMessage();
        }}
        className="flex flex-wrap items-center gap-2 border-t border-[#EDE2D4] bg-[#FFFCF6] p-3"
      >
        <input
          ref={photoInputRef}
          type="file"
          accept="image/*"
          capture="environment"
          className="hidden"
          onChange={(e) => {
            void handlePhotoUpload(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <button
          type="button"
          onClick={() => photoInputRef.current?.click()}
          title="Upload or capture garment photograph"
          className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-[#B68B45]/50 bg-[#F7F3EA] px-3 py-2 text-sm font-medium text-[#722F37] hover:bg-[#EDE2D4] cursor-pointer"
        >
          <Camera className="h-4 w-4" />
          <span className="hidden sm:inline">Photo</span>
        </button>

        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t("askPlaceholder")}
          className="min-h-11 flex-1 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA]/60 px-3.5 py-2 text-sm focus:border-[#722F37] focus:outline-none"
        />

        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-[#722F37] px-4 py-2 text-sm font-semibold text-[#FFFCF6] hover:bg-[#5A2229] disabled:opacity-50 cursor-pointer"
        >
          <Send className="h-4 w-4" />
          {t("send")}
        </button>
      </form>
      <div ref={audioContainerRef} className="hidden" aria-hidden="true" />
    </section>
  );
}
