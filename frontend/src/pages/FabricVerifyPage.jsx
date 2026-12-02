import React, { useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Fingerprint,
  Loader2,
  QrCode,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Upload,
  XCircle,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { ASSETS } from '../data/mockData';
import { isBackendConfigured, verifyFabricFingerprint } from '../services/api';

const VERIFICATION_STAGES = [
  'Image preprocessing',
  'Texture feature extraction',
  'Feature matching',
  'Geometric verification',
  'Final verification result',
];

export default function FabricVerifyPage() {
  const { products } = useApp();
  const fileInputRef = useRef(null);
  const cameraInputRef = useRef(null);

  const registeredList = products.filter((p) => p.fingerprintId);
  const [selectedProductId, setSelectedProductId] = useState(
    registeredList[0]?.id || ''
  );
  const [uploadedFile, setUploadedFile] = useState(null);
  const [uploadedPreviewUrl, setUploadedPreviewUrl] = useState(ASSETS.fabricMacro);
  const [demoOutcome, setDemoOutcome] = useState('VERIFIED');

  const [isVerifying, setIsVerifying] = useState(false);
  const [activeStage, setActiveStage] = useState(-1);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [manualReviewRequested, setManualReviewRequested] = useState(false);

  const selectedProduct = registeredList.find((p) => p.id === selectedProductId);

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadedFile(file);
    setUploadedPreviewUrl(URL.createObjectURL(file));
    setResult(null);
    setError('');
    setManualReviewRequested(false);
  };

  const handleStartVerification = async () => {
    if (!selectedProduct) return;
    setIsVerifying(true);
    setResult(null);
    setError('');
    setManualReviewRequested(false);

    // Step through visual pipeline stages while backend/mock runs
    for (let i = 0; i < VERIFICATION_STAGES.length - 1; i++) {
      setActiveStage(i);
      await new Promise((r) => setTimeout(r, 320));
    }

    try {
      const response = await verifyFabricFingerprint({
        file: uploadedFile,
        registeredFabricId: selectedProduct.fingerprintId,
        demoOutcome,
      });
      setActiveStage(VERIFICATION_STAGES.length - 1);
      setResult(response);
    } catch (err) {
      setError(err.message || 'Verification failed. Please try again.');
    } finally {
      setIsVerifying(false);
    }
  };

  const handleReset = () => {
    setResult(null);
    setActiveStage(-1);
    setError('');
    setManualReviewRequested(false);
  };

  return (
    <div className="weave-bg min-h-screen py-12">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        {/* Page Header */}
        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white border border-[#B58A45]/35 text-xs font-semibold uppercase tracking-[0.16em] text-[#234638] mb-3">
            <Fingerprint className="w-3.5 h-3.5 text-[#B58A45]" />
            WeaveID Authentication
          </div>
          <h1 className="font-serif text-4xl sm:text-5xl font-semibold text-[#234638]">
            Every fabric has a unique identity.
          </h1>
          <p className="text-base sm:text-lg text-[#5C5B52] mt-3">
            Authenticate handwoven fabrics through their individual thread patterns.
          </p>
        </div>

        {/* Main Grid: Upload & Controls + Pipeline & Results */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          {/* Left: Upload & Registered Fabric Selector */}
          <section className="lg:col-span-6 bg-white rounded-2xl border border-[#B58A45]/30 p-6 sm:p-8 shadow-sm space-y-6">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-serif text-2xl font-semibold text-[#234638]">
                1. Upload Fabric Patch
              </h2>
              {!isBackendConfigured && (
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#F7F3E9] border border-[#B58A45]/40 text-[11px] font-medium text-[#A85D42]">
                  <ShieldAlert className="w-3 h-3" />
                  Demo Mode
                </span>
              )}
            </div>

            {/* Registered Fabric Selector */}
            <div>
              <label
                htmlFor="registered-fabric"
                className="block text-xs font-semibold uppercase tracking-wider text-[#5C5B52] mb-2"
              >
                Select Registered Fabric ID
              </label>
              <select
                id="registered-fabric"
                value={selectedProductId}
                onChange={(e) => {
                  setSelectedProductId(e.target.value);
                  setResult(null);
                }}
                className="w-full rounded-xl border border-[#B58A45]/35 bg-[#F7F3E9]/60 px-4 py-3 text-sm text-[#292923] focus:outline-none focus:border-[#234638]"
              >
                {registeredList.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.fingerprintId} — {p.name} ({p.artisanName})
                  </option>
                ))}
              </select>
            </div>

            {/* Upload / Camera Dropzone */}
            <div className="rounded-2xl border-2 border-dashed border-[#B58A45]/45 bg-[#F7F3E9]/50 p-6 text-center space-y-4">
              <div className="mx-auto w-full max-w-sm aspect-[16/10] rounded-xl overflow-hidden border border-[#B58A45]/30 bg-white">
                <img
                  src={uploadedPreviewUrl}
                  alt="Uploaded fabric preview"
                  className="w-full h-full object-cover"
                />
              </div>

              <div className="flex flex-wrap items-center justify-center gap-3">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  onChange={handleFileChange}
                  className="hidden"
                />
                <input
                  ref={cameraInputRef}
                  type="file"
                  accept="image/*"
                  capture="environment"
                  onChange={handleFileChange}
                  className="hidden"
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white hover:bg-[#EDE6D4] text-[#234638] text-xs font-semibold border border-[#234638]/20 transition-colors"
                >
                  <Upload className="w-4 h-4" />
                  Upload Fabric Photo
                </button>
                <button
                  type="button"
                  onClick={() => cameraInputRef.current?.click()}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white hover:bg-[#EDE6D4] text-[#234638] text-xs font-semibold border border-[#234638]/20 transition-colors"
                >
                  <Camera className="w-4 h-4" />
                  Use Camera
                </button>
              </div>
              <p className="text-xs text-[#5C5B52]">
                {uploadedFile
                  ? `Selected: ${uploadedFile.name}`
                  : 'Using sample macro weave patch. Upload your own photo or capture via camera.'}
              </p>
            </div>

            {/* Demo Outcome Selector (only shown when backend is not connected) */}
            {!isBackendConfigured && (
              <div className="p-4 rounded-xl bg-[#F7F3E9] border border-[#B58A45]/30 space-y-2">
                <p className="text-xs font-semibold text-[#234638]">
                  Demonstration Outcome Simulator (Backend Endpoint Not Connected)
                </p>
                <div className="flex flex-wrap gap-2">
                  {[
                    { id: 'VERIFIED', label: 'Verified Match' },
                    { id: 'NEEDS_REVIEW', label: 'Needs Review' },
                    { id: 'NO_MATCH', label: 'No Match' },
                  ].map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setDemoOutcome(opt.id)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                        demoOutcome === opt.id
                          ? 'bg-[#234638] text-white border-[#234638]'
                          : 'bg-white text-[#292923] border-[#B58A45]/30 hover:bg-[#EDE6D4]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <button
              type="button"
              onClick={handleStartVerification}
              disabled={isVerifying}
              className="w-full inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-[#234638] hover:bg-[#193329] disabled:opacity-60 text-white text-sm font-semibold shadow-sm transition-colors"
            >
              {isVerifying ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Running Verification Pipeline...
                </>
              ) : (
                <>
                  <Fingerprint className="w-4 h-4 text-[#B58A45]" />
                  Start Verification
                </>
              )}
            </button>
          </section>

          {/* Right: 5-Stage Pipeline + Results + Side-by-Side Comparison */}
          <section className="lg:col-span-6 space-y-6">
            {/* Verification Stages */}
            <div className="bg-white rounded-2xl border border-[#B58A45]/30 p-6 sm:p-8 shadow-sm">
              <h2 className="font-serif text-2xl font-semibold text-[#234638] mb-5">
                2. Verification Process
              </h2>

              <ol className="space-y-3">
                {VERIFICATION_STAGES.map((stage, idx) => {
                  const isCompleted =
                    activeStage > idx || (result && activeStage === VERIFICATION_STAGES.length - 1);
                  const isCurrent = isVerifying && activeStage === idx;
                  return (
                    <li
                      key={stage}
                      className={`flex items-center justify-between px-4 py-3 rounded-xl border text-sm transition-colors ${
                        isCompleted
                          ? 'bg-[#234638]/5 border-[#234638]/30 text-[#234638]'
                          : isCurrent
                          ? 'bg-[#F7F3E9] border-[#B58A45] text-[#292923]'
                          : 'bg-white border-[#EDE6D4] text-[#5C5B52]'
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <span className="w-6 h-6 rounded-full bg-[#F7F3E9] border border-[#B58A45]/40 text-xs font-semibold flex items-center justify-center">
                          {idx + 1}
                        </span>
                        <span className="font-medium">{stage}</span>
                      </div>
                      {isCompleted && <CheckCircle2 className="w-4 h-4 text-[#234638]" />}
                      {isCurrent && <Loader2 className="w-4 h-4 text-[#B58A45] animate-spin" />}
                    </li>
                  );
                })}
              </ol>
            </div>

            {/* Error State */}
            {error && (
              <div className="rounded-2xl bg-red-50 border border-red-200 p-5 text-sm text-red-800">
                {error}
              </div>
            )}

            {/* Result Card (3 Exact Outcomes) */}
            {result && (
              <div className="bg-white rounded-2xl border border-[#B58A45]/30 p-6 sm:p-8 shadow-sm space-y-6">
                {result.isSimulated && (
                  <p className="text-xs font-medium text-[#A85D42] bg-[#F7F3E9] px-3 py-1.5 rounded-lg border border-[#B58A45]/30">
                    Demonstration Result: Real backend image matching is not connected yet.
                  </p>
                )}

                {result.status === 'VERIFIED' && (
                  <div className="p-5 rounded-xl bg-emerald-50 border border-emerald-200 space-y-2">
                    <div className="flex items-center gap-2 text-emerald-800">
                      <ShieldCheck className="w-6 h-6" />
                      <span className="text-sm font-bold uppercase tracking-wider">
                        VERIFIED — Authentic Match Confirmed
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-4 pt-2 text-sm">
                      <div>
                        <span className="text-xs text-emerald-700 block">Similarity Score</span>
                        <strong className="text-xl text-emerald-950">
                          {result.similarityScore}%
                        </strong>
                      </div>
                      <div>
                        <span className="text-xs text-emerald-700 block">
                          Registered Fabric ID
                        </span>
                        <strong className="text-sm font-mono text-emerald-950">
                          {result.registeredFabricId}
                        </strong>
                      </div>
                    </div>
                    <p className="text-xs text-emerald-800 pt-1">{result.explanation}</p>
                  </div>
                )}

                {result.status === 'NEEDS_REVIEW' && (
                  <div className="p-5 rounded-xl bg-amber-50 border border-amber-200 space-y-3">
                    <div className="flex items-center gap-2 text-amber-800">
                      <AlertTriangle className="w-6 h-6" />
                      <span className="text-sm font-bold uppercase tracking-wider">
                        NEEDS REVIEW — Uncertain Match
                      </span>
                    </div>
                    <p className="text-xs text-amber-900">
                      Similarity Score: <strong>{result.similarityScore}%</strong> · ID:{' '}
                      <span className="font-mono">{result.registeredFabricId}</span>
                    </p>
                    <p className="text-xs text-amber-800">{result.explanation}</p>
                    {manualReviewRequested ? (
                      <p className="text-xs font-semibold text-amber-900">
                        Manual guild review requested (Demo).
                      </p>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setManualReviewRequested(true)}
                        className="px-4 py-2 rounded-lg bg-amber-700 hover:bg-amber-800 text-white text-xs font-semibold transition-colors"
                      >
                        Request Manual Review
                      </button>
                    )}
                  </div>
                )}

                {result.status === 'NO_MATCH' && (
                  <div className="p-5 rounded-xl bg-red-50 border border-red-200 space-y-3">
                    <div className="flex items-center gap-2 text-red-800">
                      <XCircle className="w-6 h-6" />
                      <span className="text-sm font-bold uppercase tracking-wider">
                        NO MATCH — No Reliable Match Found
                      </span>
                    </div>
                    <p className="text-xs text-red-900">
                      Similarity Score: <strong>{result.similarityScore}%</strong> · ID:{' '}
                      <span className="font-mono">{result.registeredFabricId}</span>
                    </p>
                    <p className="text-xs text-red-800">{result.explanation}</p>
                    <button
                      type="button"
                      onClick={handleReset}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-red-700 hover:bg-red-800 text-white text-xs font-semibold transition-colors"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                      Retry with Another Photograph
                    </button>
                  </div>
                )}

                {/* Side-by-side comparison */}
                {selectedProduct && (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5C5B52] mb-3">
                      Side-by-Side Fabric Comparison
                    </h3>
                    <div className="grid grid-cols-2 gap-4">
                      <div className="space-y-1.5">
                        <div className="aspect-square rounded-xl overflow-hidden border border-[#B58A45]/30 bg-[#EDE6D4]">
                          <img
                            src={selectedProduct.gallery[1] || selectedProduct.image}
                            alt="Registered macro fabric"
                            className="w-full h-full object-cover"
                          />
                        </div>
                        <p className="text-xs font-medium text-[#234638]">
                          Registered ({selectedProduct.fingerprintId})
                        </p>
                      </div>
                      <div className="space-y-1.5">
                        <div className="aspect-square rounded-xl overflow-hidden border border-[#B58A45]/30 bg-[#EDE6D4]">
                          <img
                            src={uploadedPreviewUrl}
                            alt="Uploaded fabric patch"
                            className="w-full h-full object-cover"
                          />
                        </div>
                        <p className="text-xs font-medium text-[#292923]">
                          Uploaded Patch
                        </p>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Why Fabric Fingerprinting > QR Codes */}
            <div className="bg-[#234638] text-[#F7F3E9] rounded-2xl p-6 sm:p-8 border border-[#B58A45]/35">
              <div className="flex items-center gap-3 mb-3">
                <QrCode className="w-5 h-5 text-[#B58A45]" />
                <h3 className="font-serif text-2xl font-semibold text-white">
                  Why Fabric Fingerprinting Beats QR Codes Alone
                </h3>
              </div>
              <p className="text-sm text-[#F7F3E9]/85 leading-relaxed">
                Paper tags and QR codes can be detached, copied, or sewn onto mass-produced
                power-loom imitations. WeaveID extracts intrinsic micro-features—warp-weft
                tension irregularities, hand-spun yarn thickness variations, and zari
                interlacing geometry—binding the digital identity directly to the physical
                cloth itself.
              </p>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
