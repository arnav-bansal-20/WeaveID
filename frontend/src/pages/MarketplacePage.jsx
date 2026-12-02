import React, { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Filter, Search, ShieldCheck, X } from 'lucide-react';
import { useApp } from '../context/AppContext';
import ProductCard from '../components/ProductCard';

export default function MarketplacePage() {
  const { products } = useApp();
  const [searchParams] = useSearchParams();

  const [query, setQuery] = useState(searchParams.get('q') || '');
  const [category, setCategory] = useState('All');
  const [region, setRegion] = useState('All');
  const [craft, setCraft] = useState('All');
  const [priceRange, setPriceRange] = useState('All');
  const [verifiedOnly, setVerifiedOnly] = useState(false);

  const categories = useMemo(
    () => ['All', ...new Set(products.map((p) => p.category).filter(Boolean))],
    [products]
  );
  const regions = useMemo(
    () => [
      'All',
      ...Array.from(new Set(products.map((p) => p.state).filter(Boolean))).sort((a, b) =>
        a.localeCompare(b)
      ),
    ],
    [products]
  );
  const crafts = useMemo(
    () => ['All', ...new Set(products.map((p) => p.craft).filter(Boolean))],
    [products]
  );

  const filtered = useMemo(() => {
    return products.filter((p) => {
      const matchesQuery =
        !query.trim() ||
        [p.name, p.tradition, p.state, p.region, p.artisanName, p.material, p.work]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
          .includes(query.toLowerCase());
      const matchesCat = category === 'All' || p.category === category;
      const matchesRegion = region === 'All' || p.state === region;
      const matchesCraft = craft === 'All' || p.craft === craft;
      const matchesVerified = !verifiedOnly || p.verified;

      let matchesPrice = true;
      if (priceRange === 'under15k') matchesPrice = p.price < 15000;
      if (priceRange === '15k-25k') matchesPrice = p.price >= 15000 && p.price <= 25000;
      if (priceRange === 'above25k') matchesPrice = p.price > 25000;

      return (
        matchesQuery &&
        matchesCat &&
        matchesRegion &&
        matchesCraft &&
        matchesVerified &&
        matchesPrice
      );
    });
  }, [products, query, category, region, craft, priceRange, verifiedOnly]);

  const clearFilters = () => {
    setQuery('');
    setCategory('All');
    setRegion('All');
    setCraft('All');
    setPriceRange('All');
    setVerifiedOnly(false);
  };

  return (
    <div className="weave-bg min-h-screen py-12">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[#A85D42]">
              Direct-from-Loom Marketplace
            </span>
            <h1 className="font-serif text-4xl sm:text-5xl font-semibold text-[#234638] mt-1">
              Handcrafted Collections
            </h1>
            <p className="text-sm text-[#5C5B52] mt-2">
              Browse authentic regional weaves. Prices and stock shown are demonstration
              data until connected to live guild inventory.
            </p>
          </div>
          <span className="text-xs font-medium text-[#5C5B52]">
            Showing <strong className="text-[#234638]">{filtered.length}</strong> of{' '}
            {products.length} weaves
          </span>
        </div>

        {/* Search & Filters Bar */}
        <div className="bg-white rounded-2xl border border-[#B58A45]/25 p-5 shadow-xs space-y-4">
          <div className="flex flex-col lg:flex-row gap-3">
            {/* Search */}
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-[#5C5B52] absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search by saree, region, artisan, or weave..."
                className="w-full rounded-xl border border-[#B58A45]/35 bg-[#F7F3E9]/50 pl-10 pr-4 py-2.5 text-sm text-[#292923] focus:outline-none focus:border-[#234638]"
              />
            </div>

            {/* Verified Toggle */}
            <button
              type="button"
              onClick={() => setVerifiedOnly((v) => !v)}
              className={`inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold border transition-colors ${
                verifiedOnly
                  ? 'bg-[#234638] text-white border-[#234638]'
                  : 'bg-[#F7F3E9] text-[#234638] border-[#B58A45]/35 hover:bg-[#EDE6D4]'
              }`}
            >
              <ShieldCheck className="w-4 h-4 text-[#B58A45]" />
              Verified Handloom Only
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5C5B52] mb-1">
                Category
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-lg border border-[#B58A45]/30 bg-white px-3 py-2 text-xs text-[#292923]"
              >
                {categories.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5C5B52] mb-1">
                Region
              </label>
              <select
                value={region}
                onChange={(e) => setRegion(e.target.value)}
                className="w-full rounded-lg border border-[#B58A45]/30 bg-white px-3 py-2 text-xs text-[#292923]"
              >
                {regions.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5C5B52] mb-1">
                Craft
              </label>
              <select
                value={craft}
                onChange={(e) => setCraft(e.target.value)}
                className="w-full rounded-lg border border-[#B58A45]/30 bg-white px-3 py-2 text-xs text-[#292923]"
              >
                {crafts.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5C5B52] mb-1">
                Price
              </label>
              <select
                value={priceRange}
                onChange={(e) => setPriceRange(e.target.value)}
                className="w-full rounded-lg border border-[#B58A45]/30 bg-white px-3 py-2 text-xs text-[#292923]"
              >
                <option value="All">All Prices</option>
                <option value="under15k">Under ₹15,000</option>
                <option value="15k-25k">₹15,000 – ₹25,000</option>
                <option value="above25k">Above ₹25,000</option>
              </select>
            </div>
          </div>
        </div>

        {/* Product Grid */}
        {filtered.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {filtered.map((product) => (
              <ProductCard key={product.id} product={product} showArtisan />
            ))}
          </div>
        ) : (
          <div className="bg-white rounded-2xl border border-[#B58A45]/25 p-12 text-center space-y-3">
            <Filter className="w-8 h-8 text-[#B58A45] mx-auto" />
            <h2 className="font-serif text-2xl font-semibold text-[#234638]">
              No matching weaves found
            </h2>
            <p className="text-sm text-[#5C5B52]">
              Try adjusting your region, category, or search filter.
            </p>
            <button
              type="button"
              onClick={clearFilters}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#234638] text-white text-xs font-semibold"
            >
              <X className="w-3.5 h-3.5" />
              Reset Filters
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
