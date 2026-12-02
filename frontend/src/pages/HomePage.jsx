import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Camera,
  CheckCircle2,
  Fingerprint,
  Handshake,
  Mic,
  ScanLine,
  ShieldCheck,
  Sparkles,
  Wallet,
} from 'lucide-react';
import { ASSETS } from '../data/mockData';
import { useApp } from '../context/AppContext';
import ProductCard from '../components/ProductCard';
import { SubtleTextileMotif, ZariBorderStrip } from '../components/TextilePattern';

export default function HomePage() {
  const { products } = useApp();
  const featuredThree = products.slice(0, 3);

  const howItWorksSteps = [
    {
      number: '01',
      title: 'Capture',
      description: 'Artisan shares voice notes and fabric photographs.',
      icon: Mic,
    },
    {
      number: '02',
      title: 'Create',
      description: 'AI creates an accurate product listing.',
      icon: Sparkles,
    },
    {
      number: '03',
      title: 'Connect',
      description: 'AI finds buyers and negotiates within approved limits.',
      icon: Handshake,
    },
    {
      number: '04',
      title: 'Earn',
      description: 'Secure milestone-based escrow releases payments.',
      icon: Wallet,
    },
  ];

  return (
    <div className="weave-bg">
      {/* Section 2: Hero Section */}
      <section className="relative overflow-hidden">
        <SubtleTextileMotif className="hidden md:block absolute -top-12 -left-16 w-72 h-72 pointer-events-none" />
        <SubtleTextileMotif className="hidden lg:block absolute bottom-0 right-1/3 w-64 h-64 pointer-events-none opacity-60" />

        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 lg:py-20">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
            {/* Left Side */}
            <div className="lg:col-span-6 space-y-6 relative z-10">
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white border border-[#B58A45]/35 text-xs font-semibold uppercase tracking-[0.16em] text-[#234638] shadow-xs">
                <span className="w-2 h-2 rounded-full bg-[#A85D42]" />
                Agentic AI for Indian Handloom
              </div>

              <h1 className="font-serif text-4xl sm:text-5xl lg:text-6xl font-semibold text-[#234638] leading-[1.08] tracking-tight">
                Crafted by hand.
                <br />
                Verified by technology.
              </h1>

              <p className="text-base sm:text-lg text-[#5C5B52] max-w-xl leading-relaxed">
                Bringing India&apos;s handloom artisans closer to buyers who value
                authenticity, craftsmanship and fair trade.
              </p>

              <div className="flex flex-wrap items-center gap-4 pt-2">
                <Link
                  to="/collections"
                  className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-[#234638] hover:bg-[#193329] text-white text-sm font-semibold shadow-sm transition-colors"
                >
                  Explore Collections
                  <ArrowRight className="w-4 h-4 text-[#B58A45]" />
                </Link>
                <Link
                  to="/artisan"
                  className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white hover:bg-[#EDE6D4]/60 text-[#234638] text-sm font-semibold border border-[#234638]/25 transition-colors"
                >
                  Register Your Craft
                </Link>
              </div>
            </div>

            {/* Right Side: Artisan Handloom Photograph */}
            <div className="lg:col-span-6 relative">
              <div className="relative rounded-2xl overflow-hidden border-2 border-[#B58A45]/35 shadow-xl bg-[#EDE6D4]">
                <img
                  src={ASSETS.heroArtisan}
                  alt="Indian woman handloom artisan weaving on a traditional wooden loom"
                  className="w-full h-[360px] sm:h-[440px] lg:h-[480px] object-cover object-center"
                />
                <div className="absolute bottom-4 left-4 right-4 sm:right-auto sm:max-w-xs bg-[#234638]/92 backdrop-blur-sm text-[#F7F3E9] px-4 py-3 rounded-xl border border-[#B58A45]/40">
                  <p className="text-[11px] uppercase tracking-[0.16em] text-[#B58A45] font-semibold">
                    Living Heritage
                  </p>
                  <p className="text-xs mt-0.5 text-[#F7F3E9]/90">
                    Every handwoven textile carries a unique warp-weft signature.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Section 3: Trust Banner */}
      <section className="bg-[#234638] text-[#F7F3E9] border-y border-[#B58A45]/30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-8 divide-y md:divide-y-0 md:divide-x divide-[#B58A45]/25">
            <div className="flex items-start gap-4 md:pr-8">
              <div className="p-3 rounded-xl border border-[#B58A45] text-[#B58A45] shrink-0">
                <Fingerprint className="w-6 h-6" strokeWidth={1.6} />
              </div>
              <div>
                <h2 className="text-xs font-semibold uppercase tracking-[0.2em] text-[#B58A45]">
                  VERIFIED CRAFTSMANSHIP
                </h2>
                <p className="text-base text-white/95 mt-1">
                  Fabric fingerprint to prove it&apos;s truly handwoven.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-4 pt-6 md:pt-0 md:pl-8">
              <div className="p-3 rounded-xl border border-[#B58A45] text-[#B58A45] shrink-0">
                <Handshake className="w-6 h-6" strokeWidth={1.6} />
              </div>
              <div>
                <h2 className="text-xs font-semibold uppercase tracking-[0.2em] text-[#B58A45]">
                  DIRECT TRADE
                </h2>
                <p className="text-base text-white/95 mt-1">
                  Connect with artisans, no middlemen.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Section 4 & 5: Handcrafted Collections + Fabric Fingerprint Panel */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-20">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
          <div>
            <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[#A85D42]">
              Curated Clusters
            </span>
            <h2 className="font-serif text-3xl sm:text-4xl font-semibold text-[#234638] mt-1">
              Handcrafted Collections
            </h2>
            <p className="text-[#5C5B52] mt-2">
              Authentic handloom sarees from India&apos;s weaving traditions.
            </p>
          </div>
          <Link
            to="/collections"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#234638] hover:text-[#A85D42] transition-colors"
          >
            View all collections
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-stretch">
          {/* 3 Product Cards */}
          <div className="lg:col-span-8 grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-6">
            {featuredThree.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>

          {/* Section 5: Prominent Fabric Fingerprint Panel */}
          <aside className="lg:col-span-4 bg-[#234638] text-[#F7F3E9] rounded-2xl border border-[#B58A45]/40 p-6 flex flex-col justify-between shadow-lg">
            <div>
              <div className="flex items-center justify-between gap-2 mb-3">
                <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#B58A45]">
                  Authentication Engine
                </span>
                <ShieldCheck className="w-5 h-5 text-[#B58A45]" />
              </div>

              <h3 className="font-serif text-2xl font-semibold text-white">
                Fabric Fingerprint
              </h3>
              <p className="text-sm text-[#F7F3E9]/85 mt-2 leading-relaxed">
                Verify the authenticity of any registered fabric using its unique weave
                pattern.
              </p>

              {/* Macro photo with scanning frame overlay */}
              <div className="relative mt-5 rounded-xl overflow-hidden border border-[#B58A45]/45 aspect-[16/10] bg-[#193329]">
                <img
                  src={ASSETS.fabricMacro}
                  alt="Macro photograph of handwoven silk and zari weave pattern"
                  className="w-full h-full object-cover"
                />
                {/* Scanning frame overlay */}
                <div className="absolute inset-3 border border-[#B58A45]/75 rounded-lg pointer-events-none flex items-center justify-center">
                  <div className="w-10 h-10 border-2 border-[#B58A45] rounded-md flex items-center justify-center bg-[#234638]/40">
                    <ScanLine className="w-5 h-5 text-[#B58A45]" />
                  </div>
                </div>
                <span className="absolute bottom-2 right-2 px-2 py-0.5 rounded bg-[#193329]/85 text-[10px] font-mono text-[#B58A45]">
                  MACRO WEAVE SCAN
                </span>
              </div>

              {/* 3 Verification steps */}
              <ol className="mt-5 space-y-2.5 text-sm">
                <li className="flex items-center gap-3">
                  <span className="w-6 h-6 rounded-full bg-[#B58A45]/20 border border-[#B58A45] text-[#B58A45] text-xs font-semibold flex items-center justify-center shrink-0">
                    1
                  </span>
                  <span className="text-[#F7F3E9]/90">Scan fabric patch.</span>
                </li>
                <li className="flex items-center gap-3">
                  <span className="w-6 h-6 rounded-full bg-[#B58A45]/20 border border-[#B58A45] text-[#B58A45] text-xs font-semibold flex items-center justify-center shrink-0">
                    2
                  </span>
                  <span className="text-[#F7F3E9]/90">Match with registered piece.</span>
                </li>
                <li className="flex items-center gap-3">
                  <span className="w-6 h-6 rounded-full bg-[#B58A45]/20 border border-[#B58A45] text-[#B58A45] text-xs font-semibold flex items-center justify-center shrink-0">
                    3
                  </span>
                  <span className="text-[#F7F3E9]/90">Get verification result.</span>
                </li>
              </ol>
            </div>

            <Link
              to="/verify"
              className="mt-6 w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-[#B58A45] hover:bg-[#a07839] text-white text-sm font-semibold transition-colors"
            >
              <Camera className="w-4 h-4" />
              Verify a Fabric
            </Link>
          </aside>
        </div>
      </section>

      <ZariBorderStrip />

      {/* Section 6: How WeaveID Works */}
      <section id="how-it-works" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-20">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[#A85D42]">
            Agentic Workflow
          </span>
          <h2 className="font-serif text-3xl sm:text-4xl font-semibold text-[#234638] mt-1">
            How WeaveID Works
          </h2>
          <p className="text-[#5C5B52] mt-2">
            From voice note on the loom to verified delivery and milestone escrow.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {howItWorksSteps.map((step) => {
            const Icon = step.icon;
            return (
              <div
                key={step.number}
                className="bg-white rounded-2xl p-6 border border-[#B58A45]/25 shadow-sm flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-5">
                    <div className="w-11 h-11 rounded-xl bg-[#F7F3E9] border border-[#B58A45]/35 flex items-center justify-center text-[#234638]">
                      <Icon className="w-5 h-5" />
                    </div>
                    <span className="font-serif text-2xl font-semibold text-[#B58A45]/60">
                      {step.number}
                    </span>
                  </div>
                  <h3 className="font-serif text-2xl font-semibold text-[#234638]">
                    {step.title}
                  </h3>
                  <p className="text-sm text-[#5C5B52] mt-2 leading-relaxed">
                    {step.description}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Section 7: Artisan Empowerment Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-20">
        <div className="bg-white rounded-3xl border border-[#B58A45]/30 shadow-sm overflow-hidden">
          <div className="grid grid-cols-1 lg:grid-cols-12 items-center">
            <div className="lg:col-span-5 h-full">
              <img
                src={ASSETS.empowermentArtisan}
                alt="Master Indian handloom artisan beside wooden loom"
                className="w-full h-80 lg:h-full max-h-[480px] object-cover"
              />
            </div>

            <div className="lg:col-span-7 p-8 sm:p-12 space-y-6">
              <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[#A85D42]">
                For Master Weavers &amp; Cooperatives
              </span>
              <h2 className="font-serif text-3xl sm:text-4xl font-semibold text-[#234638] leading-tight">
                Your craft deserves more than a middleman.
              </h2>

              <ul className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                {[
                  'Reach buyers directly.',
                  'Receive market-grounded pricing.',
                  'Protect their craftsmanship.',
                  'Receive milestone-based payments.',
                ].map((point) => (
                  <li key={point} className="flex items-start gap-2.5 text-sm text-[#292923]">
                    <CheckCircle2 className="w-5 h-5 text-[#234638] shrink-0 mt-0.5" />
                    <span>{point}</span>
                  </li>
                ))}
              </ul>

              <div className="pt-2">
                <Link
                  to="/artisan"
                  className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-[#A85D42] hover:bg-[#914e36] text-white text-sm font-semibold shadow-sm transition-colors"
                >
                  Start Your Journey
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
