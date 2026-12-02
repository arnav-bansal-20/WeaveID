import React, { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bot,
  Check,
  CheckCircle2,
  Clock,
  Edit3,
  FilePlus2,
  Fingerprint,
  ImagePlus,
  Mic,
  MicOff,
  Package,
  Send,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { ASSETS } from '../data/mockData';
import { generateArtisanListing, isBackendConfigured } from '../services/api';

const EXAMPLE_PROMPT = 'I have woven a purple Kanchipuram silk saree with gold zari work.';

export default function ArtisanDashboardPage() {
  const {
    artisanProfile,
    approvalQueue,
    handleApprovalAction,
    recentActivity,
    orders,
  } = useApp();

  const chatInputRef = useRef(null);
  const fileInputRef = useRef(null);

  const [messages, setMessages] = useState([
    {
      id: 'msg-welcome',
      sender: 'agent',
      text: 'Namaste Meenakshi! Share a voice note, text description, or photograph of your weave. I will draft a verified listing and suggest fair market pricing for your approval.',
    },
  ]);
  const [inputText, setInputText] = useState('');
  const [uploadedPhotoUrl, setUploadedPhotoUrl] = useState(ASSETS.kanchipuram);
  const [uploadedPhotoName, setUploadedPhotoName] = useState('kanchipuram-loom-sample.jpg');
  const [isSending, setIsSending] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [voiceNote, setVoiceNote] = useState('');

  // Editable draft state for Approval Card
  const [editingMsgId, setEditingMsgId] = useState(null);
  const [editDraft, setEditDraft] = useState(null);

  const pendingCount = approvalQueue.filter((a) => a.status === 'pending').length;

  const focusAgent = () => {
    chatInputRef.current?.focus();
    chatInputRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  };

  const handlePhotoUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    setUploadedPhotoUrl(url);
    setUploadedPhotoName(file.name);
  };

  const handleVoiceInput = () => {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setVoiceNote('Speech recognition is not supported in this browser. Please type your weave details.');
      return;
    }

    if (isListening) {
      setIsListening(false);
      return;
    }

    setVoiceNote('');
    const recognition = new SpeechRecognition();
    recognition.lang = 'en-IN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    setIsListening(true);
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      setInputText((prev) => (prev ? `${prev} ${transcript}` : transcript));
      setIsListening(false);
    };
    recognition.onerror = () => {
      setVoiceNote('Could not capture audio. You can type your message directly.');
      setIsListening(false);
    };
    recognition.onend = () => {
      setIsListening(false);
    };
    recognition.start();
  };

  const sendPrompt = async (textOverride) => {
    const text = (textOverride ?? inputText).trim();
    if (!text || isSending) return;

    const userMsg = {
      id: `u-${Date.now()}`,
      sender: 'user',
      text,
      photoUrl: uploadedPhotoUrl,
      photoName: uploadedPhotoName,
    };

    setMessages((prev) => [...prev, userMsg]);
    if (!textOverride) setInputText('');
    setIsSending(true);

    try {
      const response = await generateArtisanListing({
        promptText: text,
        imageUrl: uploadedPhotoUrl,
      });

      const agentMsg = {
        id: `a-${Date.now()}`,
        sender: 'agent',
        text: response.isSimulated
          ? 'Here is a structured listing draft and pricing recommendation (clearly labelled demonstration data — no live AI backend connected).'
          : 'Here is your AI-generated listing draft and market-grounded pricing recommendation.',
        isSimulated: response.isSimulated,
        listing: response.listing,
        pricing: response.pricing,
        photoUrl: uploadedPhotoUrl,
        approvalStatus: 'pending', // Must be explicitly approved
      };

      setMessages((prev) => [...prev, agentMsg]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          sender: 'agent',
          text: `Unable to generate listing: ${err.message}`,
          isError: true,
        },
      ]);
    } finally {
      setIsSending(false);
    }
  };

  const handleMessageApproval = (msgId, decision) => {
    setMessages((prev) =>
      prev.map((m) => (m.id === msgId ? { ...m, approvalStatus: decision } : m))
    );
  };

  const startEditingListing = (msg) => {
    setEditingMsgId(msg.id);
    setEditDraft({ ...msg.listing });
  };

  const saveEditedListing = (msgId) => {
    setMessages((prev) =>
      prev.map((m) => (m.id === msgId ? { ...m, listing: { ...editDraft } } : m))
    );
    setEditingMsgId(null);
    setEditDraft(null);
  };

  return (
    <div className="weave-bg min-h-screen py-10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        {/* Header + Artisan Profile */}
        <div className="bg-white rounded-2xl border border-[#B58A45]/25 p-6 sm:p-8 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="flex items-center gap-5">
            <img
              src={artisanProfile.avatar}
              alt={artisanProfile.name}
              className="w-16 h-16 sm:w-20 sm:h-20 rounded-2xl object-cover border-2 border-[#B58A45]/40"
            />
            <div>
              <span className="text-xs font-semibold uppercase tracking-[0.18em] text-[#A85D42]">
                Artisan Workspace · {artisanProfile.id}
              </span>
              <h1 className="font-serif text-3xl sm:text-4xl font-semibold text-[#234638]">
                Welcome, {artisanProfile.name}
              </h1>
              <p className="text-sm text-[#5C5B52] mt-1">
                {artisanProfile.guild} · {artisanProfile.cluster} · {artisanProfile.loomType}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <span
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border ${
                isBackendConfigured
                  ? 'bg-[#234638]/10 text-[#234638] border-[#234638]/25'
                  : 'bg-[#F7F3E9] text-[#A85D42] border-[#B58A45]/40'
              }`}
            >
              <ShieldAlert className="w-3.5 h-3.5" />
              {isBackendConfigured ? 'Live Agent Connected' : 'Demo Agent Mode (Mocked)'}
            </span>
          </div>
        </div>

        {/* Metrics Row */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              label: 'Total Registered Fabrics',
              value: artisanProfile.stats.totalRegisteredFabrics,
              sub: 'Fingerprint-indexed',
            },
            {
              label: 'Active Listings',
              value: artisanProfile.stats.activeListings,
              sub: 'Visible to buyers',
            },
            {
              label: 'Pending Approvals',
              value: pendingCount,
              sub: 'Requires your sign-off',
              highlight: pendingCount > 0,
            },
            {
              label: 'Active Orders',
              value: orders.length,
              sub: 'Milestone escrow',
            },
          ].map((stat) => (
            <div
              key={stat.label}
              className="bg-white rounded-2xl p-5 border border-[#B58A45]/20 shadow-xs"
            >
              <p className="text-xs font-medium uppercase tracking-wider text-[#5C5B52]">
                {stat.label}
              </p>
              <p
                className={`font-serif text-3xl sm:text-4xl font-semibold mt-2 ${
                  stat.highlight ? 'text-[#A85D42]' : 'text-[#234638]'
                }`}
              >
                {stat.value}
              </p>
              <p className="text-xs text-[#5C5B52] mt-1">{stat.sub}</p>
            </div>
          ))}
        </div>

        {/* Quick-Action Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <button
            type="button"
            onClick={focusAgent}
            className="text-left bg-[#234638] hover:bg-[#193329] text-white rounded-2xl p-5 border border-[#B58A45]/40 shadow-sm transition-colors"
          >
            <FilePlus2 className="w-6 h-6 text-[#B58A45] mb-3" />
            <h2 className="font-serif text-xl font-semibold">Create a Listing</h2>
            <p className="text-xs text-[#F7F3E9]/80 mt-1">
              Describe your weave via voice or photo.
            </p>
          </button>

          <Link
            to="/verify"
            className="bg-white hover:bg-[#EDE6D4]/40 rounded-2xl p-5 border border-[#B58A45]/25 shadow-xs transition-colors block"
          >
            <Fingerprint className="w-6 h-6 text-[#234638] mb-3" />
            <h2 className="font-serif text-xl font-semibold text-[#234638]">
              Verify Fabric
            </h2>
            <p className="text-xs text-[#5C5B52] mt-1">
              Scan macro threads against registry.
            </p>
          </Link>

          <Link
            to="/orders"
            className="bg-white hover:bg-[#EDE6D4]/40 rounded-2xl p-5 border border-[#B58A45]/25 shadow-xs transition-colors block"
          >
            <Package className="w-6 h-6 text-[#A85D42] mb-3" />
            <h2 className="font-serif text-xl font-semibold text-[#234638]">
              View Orders
            </h2>
            <p className="text-xs text-[#5C5B52] mt-1">
              Track simulated escrow &amp; milestones.
            </p>
          </Link>

          <button
            type="button"
            onClick={focusAgent}
            className="text-left bg-white hover:bg-[#EDE6D4]/40 rounded-2xl p-5 border border-[#B58A45]/25 shadow-xs transition-colors"
          >
            <Bot className="w-6 h-6 text-[#B58A45] mb-3" />
            <h2 className="font-serif text-xl font-semibold text-[#234638]">
              Talk to AI Agent
            </h2>
            <p className="text-xs text-[#5C5B52] mt-1">
              Draft listings &amp; check fair prices.
            </p>
          </button>
        </div>

        {/* Main Two-Column Workspace: WeaveID Agent + Approval Queue & Activity */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          {/* Left: WeaveID Agent Chat Interface */}
          <section className="lg:col-span-8 bg-white rounded-2xl border border-[#B58A45]/30 shadow-sm overflow-hidden flex flex-col">
            {/* Agent Header */}
            <div className="px-6 py-4 bg-[#234638] text-[#F7F3E9] flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-[#B58A45]/20 border border-[#B58A45] flex items-center justify-center">
                  <Sparkles className="w-5 h-5 text-[#B58A45]" />
                </div>
                <div>
                  <h2 className="font-serif text-xl font-semibold text-white">
                    WeaveID Agent
                  </h2>
                  <p className="text-xs text-[#F7F3E9]/75">
                    Listing Assistant · Market Pricing · Approval Guardrail
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => sendPrompt(EXAMPLE_PROMPT)}
                className="text-xs px-3 py-1.5 rounded-lg bg-[#B58A45] hover:bg-[#a07839] text-white font-medium transition-colors"
              >
                Try Example Prompt
              </button>
            </div>

            {/* Chat Messages */}
            <div className="p-6 space-y-6 max-h-[680px] overflow-y-auto bg-[#F7F3E9]/40">
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${
                    msg.sender === 'user' ? 'items-end' : 'items-start'
                  }`}
                >
                  <div
                    className={`max-w-2xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      msg.sender === 'user'
                        ? 'bg-[#234638] text-white rounded-br-sm'
                        : 'bg-white border border-[#B58A45]/25 text-[#292923] rounded-bl-sm shadow-xs'
                    }`}
                  >
                    <p>{msg.text}</p>
                    {msg.photoUrl && msg.sender === 'user' && (
                      <div className="mt-2.5 flex items-center gap-2 bg-white/10 rounded-lg p-1.5">
                        <img
                          src={msg.photoUrl}
                          alt="Uploaded fabric"
                          className="w-12 h-12 rounded object-cover"
                        />
                        <span className="text-xs text-[#F7F3E9]/85 truncate">
                          {msg.photoName}
                        </span>
                      </div>
                    )}
                  </div>

                  {/* Structured Listing Preview + Pricing Card + Approval Card */}
                  {msg.listing && (
                    <div className="mt-3 w-full max-w-2xl space-y-4">
                      {/* Listing Preview Card */}
                      <div className="bg-white rounded-2xl border border-[#B58A45]/30 p-5 shadow-xs">
                        <div className="flex items-center justify-between gap-2 mb-4">
                          <span className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#234638]">
                            AI-Generated Listing Preview
                          </span>
                          {msg.isSimulated && (
                            <span className="px-2.5 py-0.5 rounded-full bg-[#F7F3E9] border border-[#B58A45]/40 text-[11px] font-medium text-[#A85D42]">
                              Simulated / Demo Response
                            </span>
                          )}
                        </div>

                        <div className="grid grid-cols-1 sm:grid-cols-12 gap-4">
                          <div className="sm:col-span-4">
                            <img
                              src={msg.photoUrl || ASSETS.kanchipuram}
                              alt={msg.listing.product}
                              className="w-full h-40 sm:h-full object-cover rounded-xl border border-[#EDE6D4]"
                            />
                          </div>

                          <div className="sm:col-span-8 space-y-2 text-sm">
                            {editingMsgId === msg.id && editDraft ? (
                              <div className="space-y-2">
                                <input
                                  type="text"
                                  value={editDraft.product}
                                  onChange={(e) =>
                                    setEditDraft({ ...editDraft, product: e.target.value })
                                  }
                                  className="w-full rounded-lg border border-[#B58A45]/40 px-3 py-1.5 text-sm"
                                  placeholder="Product name"
                                />
                                <div className="grid grid-cols-2 gap-2">
                                  <input
                                    type="text"
                                    value={editDraft.material}
                                    onChange={(e) =>
                                      setEditDraft({ ...editDraft, material: e.target.value })
                                    }
                                    className="rounded-lg border border-[#B58A45]/40 px-3 py-1.5 text-xs"
                                    placeholder="Material"
                                  />
                                  <input
                                    type="text"
                                    value={editDraft.work}
                                    onChange={(e) =>
                                      setEditDraft({ ...editDraft, work: e.target.value })
                                    }
                                    className="rounded-lg border border-[#B58A45]/40 px-3 py-1.5 text-xs"
                                    placeholder="Work"
                                  />
                                </div>
                                <textarea
                                  rows={2}
                                  value={editDraft.description}
                                  onChange={(e) =>
                                    setEditDraft({
                                      ...editDraft,
                                      description: e.target.value,
                                    })
                                  }
                                  className="w-full rounded-lg border border-[#B58A45]/40 px-3 py-1.5 text-xs"
                                />
                                <button
                                  type="button"
                                  onClick={() => saveEditedListing(msg.id)}
                                  className="px-3 py-1.5 rounded-lg bg-[#234638] text-white text-xs font-semibold"
                                >
                                  Save Changes
                                </button>
                              </div>
                            ) : (
                              <>
                                <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
                                  <div>
                                    <span className="text-[#5C5B52]">Product:</span>{' '}
                                    <strong className="text-[#234638]">
                                      {msg.listing.product}
                                    </strong>
                                  </div>
                                  <div>
                                    <span className="text-[#5C5B52]">Material:</span>{' '}
                                    <strong className="text-[#292923]">
                                      {msg.listing.material}
                                    </strong>
                                  </div>
                                  <div>
                                    <span className="text-[#5C5B52]">Work:</span>{' '}
                                    <strong className="text-[#292923]">
                                      {msg.listing.work}
                                    </strong>
                                  </div>
                                  <div>
                                    <span className="text-[#5C5B52]">Craft:</span>{' '}
                                    <strong className="text-[#292923]">
                                      {msg.listing.craft}
                                    </strong>
                                  </div>
                                  <div className="col-span-2">
                                    <span className="text-[#5C5B52]">Region:</span>{' '}
                                    <strong className="text-[#A85D42]">
                                      {msg.listing.region}
                                    </strong>
                                  </div>
                                </div>
                                <p className="text-xs text-[#5C5B52] pt-1 leading-relaxed">
                                  <span className="font-semibold text-[#292923]">
                                    Description:{' '}
                                  </span>
                                  {msg.listing.description}
                                </p>
                              </>
                            )}
                          </div>
                        </div>
                      </div>

                      {/* Pricing Card */}
                      {msg.pricing && (
                        <div className="bg-white rounded-2xl border border-[#B58A45]/30 p-5 shadow-xs">
                          <div className="flex items-center justify-between gap-2 mb-3">
                            <span className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#234638]">
                              Market-Grounded Pricing Recommendation
                            </span>
                            {msg.pricing.isSampleData && (
                              <span className="text-[11px] font-medium text-[#A85D42]">
                                Sample Reference Values
                              </span>
                            )}
                          </div>

                          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 text-xs">
                            <div className="p-3 rounded-xl bg-[#F7F3E9]">
                              <span className="text-[#5C5B52] block">
                                Suggested Selling Price
                              </span>
                              <span className="text-lg font-semibold text-[#234638]">
                                ₹{msg.pricing.suggestedSellingPrice.toLocaleString('en-IN')}
                              </span>
                            </div>
                            <div className="p-3 rounded-xl bg-[#F7F3E9]">
                              <span className="text-[#5C5B52] block">
                                Reference Market Range
                              </span>
                              <span className="text-sm font-semibold text-[#292923]">
                                {msg.pricing.referenceMarketRange}
                              </span>
                            </div>
                            <div className="p-3 rounded-xl bg-[#F7F3E9]">
                              <span className="text-[#5C5B52] block">
                                Estimated Maker Share
                              </span>
                              <span className="text-lg font-semibold text-[#234638]">
                                ₹{msg.pricing.estimatedMakerShare.toLocaleString('en-IN')}
                              </span>
                            </div>
                            <div>
                              <span className="text-[#5C5B52] block">Platform Commission</span>
                              <span className="font-medium text-[#292923]">
                                {msg.pricing.platformCommission}
                              </span>
                            </div>
                            <div>
                              <span className="text-[#5C5B52] block">Protected Price Floor</span>
                              <span className="font-semibold text-[#A85D42]">
                                ₹{msg.pricing.priceFloor.toLocaleString('en-IN')}
                              </span>
                            </div>
                            <div>
                              <span className="text-[#5C5B52] block">Price Source</span>
                              <span className="font-medium text-[#292923]">
                                {msg.pricing.priceSource}
                              </span>
                            </div>
                          </div>
                        </div>
                      )}

                      {/* Approval Card (Required before publishing) */}
                      <div className="bg-[#234638] text-[#F7F3E9] rounded-2xl p-5 border border-[#B58A45]/45">
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                          <div>
                            <p className="text-xs uppercase tracking-[0.16em] text-[#B58A45] font-semibold">
                              Artisan Approval Required
                            </p>
                            <p className="text-xs text-[#F7F3E9]/85 mt-1">
                              {msg.approvalStatus === 'pending' &&
                                'Nothing is published until you explicitly approve this listing.'}
                              {msg.approvalStatus === 'approved' &&
                                'Approved! Listing marked ready for marketplace (Demo mode).'}
                              {msg.approvalStatus === 'rejected' &&
                                'Rejected. Draft discarded and not published.'}
                            </p>
                          </div>

                          {msg.approvalStatus === 'pending' ? (
                            <div className="flex flex-wrap items-center gap-2">
                              <button
                                type="button"
                                onClick={() => startEditingListing(msg)}
                                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white/10 hover:bg-white/20 text-xs font-medium text-white transition-colors"
                              >
                                <Edit3 className="w-3.5 h-3.5" />
                                Edit Listing
                              </button>
                              <button
                                type="button"
                                onClick={() => handleMessageApproval(msg.id, 'rejected')}
                                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-[#A85D42] hover:bg-[#914e36] text-xs font-medium text-white transition-colors"
                              >
                                <X className="w-3.5 h-3.5" />
                                Reject
                              </button>
                              <button
                                type="button"
                                onClick={() => handleMessageApproval(msg.id, 'approved')}
                                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#B58A45] hover:bg-[#a07839] text-xs font-semibold text-white transition-colors"
                              >
                                <Check className="w-3.5 h-3.5" />
                                Approve Listing
                              </button>
                            </div>
                          ) : (
                            <span
                              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold ${
                                msg.approvalStatus === 'approved'
                                  ? 'bg-[#B58A45] text-white'
                                  : 'bg-[#A85D42] text-white'
                              }`}
                            >
                              {msg.approvalStatus === 'approved' ? (
                                <CheckCircle2 className="w-3.5 h-3.5" />
                              ) : (
                                <X className="w-3.5 h-3.5" />
                              )}
                              {msg.approvalStatus === 'approved' ? 'Approved' : 'Rejected'}
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              ))}

              {isSending && (
                <div className="flex items-center gap-2 text-xs text-[#5C5B52]">
                  <span className="w-2 h-2 rounded-full bg-[#B58A45] animate-pulse" />
                  WeaveID Agent is preparing structured listing &amp; pricing...
                </div>
              )}
            </div>

            {/* Composer Bar */}
            <div className="p-4 bg-white border-t border-[#EDE6D4] space-y-2">
              {voiceNote && (
                <p className="text-xs text-[#A85D42] px-1">{voiceNote}</p>
              )}
              <div className="flex items-center gap-2">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  onChange={handlePhotoUpload}
                  className="hidden"
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  title="Upload fabric photograph"
                  className="p-2.5 rounded-xl border border-[#B58A45]/30 text-[#234638] hover:bg-[#F7F3E9] transition-colors"
                >
                  <ImagePlus className="w-5 h-5" />
                </button>

                <button
                  type="button"
                  onClick={handleVoiceInput}
                  title="Voice input"
                  className={`p-2.5 rounded-xl border transition-colors ${
                    isListening
                      ? 'bg-[#A85D42] text-white border-[#A85D42]'
                      : 'border-[#B58A45]/30 text-[#234638] hover:bg-[#F7F3E9]'
                  }`}
                >
                  {isListening ? (
                    <MicOff className="w-5 h-5" />
                  ) : (
                    <Mic className="w-5 h-5" />
                  )}
                </button>

                <input
                  ref={chatInputRef}
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') sendPrompt();
                  }}
                  placeholder="Describe your weave (e.g., I have woven a purple Kanchipuram silk saree with gold zari work.)"
                  className="flex-1 rounded-xl border border-[#B58A45]/35 bg-[#F7F3E9]/50 px-4 py-2.5 text-sm text-[#292923] focus:outline-none focus:border-[#234638]"
                />

                <button
                  type="button"
                  onClick={() => sendPrompt()}
                  disabled={isSending || !inputText.trim()}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#234638] hover:bg-[#193329] disabled:opacity-50 text-white text-sm font-semibold transition-colors"
                >
                  <Send className="w-4 h-4" />
                  <span className="hidden sm:inline">Send</span>
                </button>
              </div>
              <p className="text-[11px] text-[#5C5B52] px-1">
                Attached fabric photo: <span className="font-medium">{uploadedPhotoName}</span>
              </p>
            </div>
          </section>

          {/* Right: Pending Approvals + Recent Activity */}
          <aside className="lg:col-span-4 space-y-6">
            {/* Approval Queue */}
            <div className="bg-white rounded-2xl border border-[#B58A45]/25 p-6 shadow-xs">
              <h2 className="font-serif text-2xl font-semibold text-[#234638] mb-4">
                Approval Queue
              </h2>
              <div className="space-y-4">
                {approvalQueue.map((item) => (
                  <div
                    key={item.id}
                    className="p-4 rounded-xl bg-[#F7F3E9]/70 border border-[#B58A45]/20 space-y-2"
                  >
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-semibold uppercase tracking-wider text-[#A85D42]">
                        {item.type}
                      </span>
                      <span className="text-[#5C5B52]">{item.createdAt}</span>
                    </div>
                    <p className="text-sm font-medium text-[#292923]">{item.title}</p>
                    <p className="text-xs text-[#5C5B52]">
                      Proposed: <strong>₹{item.suggestedPrice.toLocaleString('en-IN')}</strong> ·
                      Floor: ₹{item.priceFloor.toLocaleString('en-IN')}
                    </p>

                    {item.status === 'pending' ? (
                      <div className="flex items-center gap-2 pt-1">
                        <button
                          type="button"
                          onClick={() => handleApprovalAction(item.id, 'approved')}
                          className="flex-1 py-1.5 rounded-lg bg-[#234638] hover:bg-[#193329] text-white text-xs font-semibold transition-colors"
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          onClick={() => handleApprovalAction(item.id, 'rejected')}
                          className="flex-1 py-1.5 rounded-lg bg-white hover:bg-[#EDE6D4] text-[#A85D42] border border-[#A85D42]/30 text-xs font-semibold transition-colors"
                        >
                          Reject
                        </button>
                      </div>
                    ) : (
                      <p className="text-xs font-semibold uppercase tracking-wider text-[#234638] pt-1">
                        Status: {item.status}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* Recent Activity */}
            <div className="bg-white rounded-2xl border border-[#B58A45]/25 p-6 shadow-xs">
              <h2 className="font-serif text-2xl font-semibold text-[#234638] mb-4">
                Recent Activity
              </h2>
              <div className="space-y-4">
                {recentActivity.map((act) => (
                  <div key={act.id} className="flex items-start gap-3">
                    <Clock className="w-4 h-4 text-[#B58A45] shrink-0 mt-1" />
                    <div>
                      <p className="text-sm font-medium text-[#292923]">{act.title}</p>
                      <p className="text-xs text-[#5C5B52] mt-0.5">{act.detail}</p>
                      <p className="text-[11px] text-[#5C5B52]/80 mt-1">{act.time}</p>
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
