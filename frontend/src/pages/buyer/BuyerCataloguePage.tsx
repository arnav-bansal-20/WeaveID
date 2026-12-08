import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Filter, Info } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { catalogueApi, productsApi } from "../../api/client";
import { SellerProductCard } from "../../components/common/SellerProductCard";
import { formatINR } from "../../i18n/translations";

const COLLECTION_TABS = [
  { key: "", label: "All Collections (123)" },
  { key: "regional_state", label: "Regional State Clothing (56)" },
  { key: "regional_union_territory", label: "Union Territory Clothing (16)" },
  { key: "signature_sarees", label: "Signature Sarees (9)" },
  { key: "signature_kurtas", label: "Signature Kurtas (9)" },
  { key: "everyday_sarees", label: "Everyday Sarees (9)" },
  { key: "everyday_womenswear", label: "Everyday Women's Clothing (9)" },
  { key: "everyday_menswear", label: "Everyday Men's Clothing (9)" },
  { key: "festive", label: "Festive Clothing (6)" },
];

function formatCollectionLabel(col: string): string {
  const found = COLLECTION_TABS.find((c) => c.key === col);
  if (found) return found.label.replace(/\s*\(\d+\)$/, "");
  if (col === "everyday") return "All Everyday Clothing (27)";
  if (col === "regional") return "All Regional Clothing (72)";
  return col.replace(/_/g, " ");
}

function formatCataloguePrice(minPaise: number, maxPaise: number, refPaise: number): string {
  if (minPaise > 0 && maxPaise > minPaise) {
    return `${formatINR(minPaise)} – ${formatINR(maxPaise)}`;
  }
  return formatINR(refPaise || minPaise || maxPaise);
}

export function BuyerCataloguePage() {
  const [params, setParams] = useSearchParams();
  const urlTab = params.get("tab") === "marketplace" ? "marketplace" : "catalogue";
  const [tab, setTab] = useState<"catalogue" | "marketplace">(urlTab);

  useEffect(() => {
    setTab(urlTab);
  }, [urlTab]);

  const q = params.get("q") || "";
  const region = params.get("region") || "";
  const gender = params.get("gender") || "";
  const collection = params.get("collection") || "";
  const category = params.get("category") || "";
  const sort = params.get("sort") || "id_asc";
  const page = Number(params.get("page") || "1");

  const updateParam = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.set("page", "1");
    setParams(next);
  };

  const { data: regionsData } = useQuery({ queryKey: ["cat-regions"], queryFn: catalogueApi.regions });
  const { data: collectionsData } = useQuery({ queryKey: ["cat-cols"], queryFn: catalogueApi.collections });
  const { data: categoriesData } = useQuery({ queryKey: ["cat-cats"], queryFn: catalogueApi.categories });

  const { data: catData, isLoading: loadingCat } = useQuery({
    queryKey: ["cat-list", q, region, gender, collection, category, sort, page],
    queryFn: () => catalogueApi.list({ q, region, gender, collection, category, sort, page, page_size: 24 }),
  });

  const { data: marketProducts = [] } = useQuery({
    queryKey: ["mkt-list", q, region, category],
    queryFn: () => productsApi.list({ q, region, category }),
    refetchInterval: 4000,
    refetchOnWindowFocus: true,
  });

  const totalPages = catData ? Math.max(1, Math.ceil(catData.total / catData.page_size)) : 1;

  return (
    <div className="space-y-6">
      {/* Clear Separation Tabs: Illustrative Reference Catalogue vs Real Purchasable Artisan Listings */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heritage text-3xl font-bold text-[#722F37]">
            Indian Textile Catalogue &amp; Artisan Listings
          </h1>
          <p className="text-sm text-[#26231F]/80">
            Browse all 123 regional styles (28 States &amp; 8 Union Territories) alongside published artisan inventory.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-[#B68B45]/40 bg-[#FFFCF6] p-1">
          <button
            type="button"
            onClick={() => setTab("catalogue")}
            className={`rounded-lg px-4 py-2 text-xs font-semibold cursor-pointer ${
              tab === "catalogue" ? "bg-[#722F37] text-[#FFFCF6]" : "text-[#722F37]"
            }`}
          >
            Reference Catalogue ({catData?.total ?? 123})
          </button>
          <button
            type="button"
            onClick={() => setTab("marketplace")}
            className={`rounded-lg px-4 py-2 text-xs font-semibold cursor-pointer ${
              tab === "marketplace" ? "bg-[#722F37] text-[#FFFCF6]" : "text-[#722F37]"
            }`}
          >
            Purchasable Artisan Listings ({marketProducts.length})
          </button>
        </div>
      </div>

      {/* Dedicated 8-Collection Quick Bar (keeps Everyday Sarees separate from Signature Sarees) */}
      {tab === "catalogue" && (
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2">
            {COLLECTION_TABS.map((c) => {
              const active = collection === c.key;
              return (
                <button
                  key={c.key || "all"}
                  type="button"
                  onClick={() => updateParam("collection", c.key)}
                  className={`rounded-full px-3.5 py-1.5 text-xs font-semibold border transition-colors cursor-pointer ${
                    active
                      ? "bg-[#722F37] text-[#FFFCF6] border-[#722F37]"
                      : "bg-[#FFFCF6] text-[#722F37] border-[#EDE2D4] hover:border-[#722F37]/50"
                  }`}
                >
                  {c.label}
                </button>
              );
            })}
          </div>
          {(gender === "women" || collection === "everyday" || collection === "everyday_sarees") && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="font-semibold text-[#26231F]/75">Women &amp; Everyday Collections:</span>
              <button
                type="button"
                onClick={() => updateParam("collection", "everyday_sarees")}
                className={`rounded-lg px-2.5 py-1 font-semibold border cursor-pointer ${
                  collection === "everyday_sarees"
                    ? "bg-[#722F37] text-white border-[#722F37]"
                    : "bg-[#F7F3EA] text-[#722F37] border-[#B68B45]/40"
                }`}
              >
                Everyday Sarees (9)
              </button>
              <button
                type="button"
                onClick={() => updateParam("collection", "signature_sarees")}
                className={`rounded-lg px-2.5 py-1 font-semibold border cursor-pointer ${
                  collection === "signature_sarees"
                    ? "bg-[#722F37] text-white border-[#722F37]"
                    : "bg-[#F7F3EA] text-[#722F37] border-[#B68B45]/40"
                }`}
              >
                Signature Sarees (9)
              </button>
              <button
                type="button"
                onClick={() => updateParam("collection", "everyday_womenswear")}
                className={`rounded-lg px-2.5 py-1 font-semibold border cursor-pointer ${
                  collection === "everyday_womenswear"
                    ? "bg-[#722F37] text-white border-[#722F37]"
                    : "bg-[#F7F3EA] text-[#722F37] border-[#B68B45]/40"
                }`}
              >
                Everyday Women&apos;s Clothing (9)
              </button>
            </div>
          )}
        </div>
      )}

      {/* Filters & Sorting */}
      <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
        <div>
          <label className="block text-xs font-semibold text-[#722F37]">Search</label>
          <input
            type="search"
            value={q}
            onChange={(e) => updateParam("q", e.target.value)}
            placeholder="Saree, Kurta, Ikat..."
            className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-[#722F37]">State / UT</label>
          <select
            value={region}
            onChange={(e) => updateParam("region", e.target.value)}
            className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
          >
            <option value="">All Regions (28 States + 8 UTs)</option>
            {(regionsData?.values ?? []).map((r) => (
              <option key={r} value={r}>{r}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-[#722F37]">Gender</label>
          <select
            value={gender}
            onChange={(e) => updateParam("gender", e.target.value)}
            className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
          >
            <option value="">All</option>
            <option value="women">Women</option>
            <option value="men">Men</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-[#722F37]">Collection</label>
          <select
            value={collection}
            onChange={(e) => updateParam("collection", e.target.value)}
            className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
          >
            <option value="">All Collections</option>
            <option value="everyday">All Everyday Clothing (27)</option>
            <option value="regional">All Regional Clothing (72)</option>
            {(collectionsData?.values ?? []).map((c) => (
              <option key={c} value={c}>{formatCollectionLabel(c)}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-[#722F37]">Sort By</label>
          <select
            value={sort}
            onChange={(e) => updateParam("sort", e.target.value)}
            className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
          >
            <option value="id_asc">Catalogue ID (W001–W123)</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
            <option value="name_asc">Name: A to Z</option>
          </select>
        </div>
        <div className="flex gap-2">
          <div className="flex-1">
            <label className="block text-xs font-semibold text-[#722F37]">Category</label>
            <select
              value={category}
              onChange={(e) => updateParam("category", e.target.value)}
              className="mt-1 w-full rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-sm"
            >
              <option value="">All Categories</option>
              {(categoriesData?.values ?? []).map((c) => (
                <option key={c} value={c}>{c.replace(/_/g, " ")}</option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={() => {
              const next = new URLSearchParams();
              if (tab === "marketplace") next.set("tab", "marketplace");
              setParams(next);
            }}
            title="Reset filters"
            className="mt-5 inline-flex items-center gap-1 rounded-xl border border-[#EDE2D4] bg-[#F7F3EA] px-3 py-2 text-xs font-semibold text-[#722F37] cursor-pointer"
          >
            <Filter className="h-3.5 w-3.5" /> Reset
          </button>
        </div>
      </div>

      {tab === "catalogue" ? (
        <div className="space-y-4">
          <div className="rounded-xl border border-[#B68B45]/35 bg-[#FFFCF6] px-4 py-2 text-xs text-[#26231F]/80 flex items-center gap-2">
            <Info className="h-3.5 w-3.5 shrink-0 text-[#722F37]" />
            <span>
              <strong>Style Catalogue:</strong> Reference items showcase regional Indian styles with indicative market or clearly labelled simulated price ranges. Switch to <strong>Purchasable Artisan Listings</strong> to buy or negotiate directly.
            </span>
          </div>

          {loadingCat ? (
            <div className="py-10 text-center text-sm text-[#722F37]">Loading catalogue styles...</div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
              {(catData?.items ?? []).map((item) => (
                <Link
                  key={item.id}
                  to={`/buyer/catalogue/${item.id}`}
                  className="group rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] overflow-hidden flex flex-col hover:border-[#722F37]/60 hover:shadow-sm transition-all"
                >
                  <div className="relative h-56 bg-[#EDE2D4] overflow-hidden">
                    <img
                      src={item.image_url}
                      alt={item.name}
                      loading="lazy"
                      decoding="async"
                      className="h-full w-full object-contain p-2 group-hover:scale-[1.03] transition-transform"
                    />
                    <span className="absolute top-2.5 right-2.5 rounded-full bg-[#FFFCF6]/95 border border-[#B68B45]/40 px-2 py-0.5 text-[10px] font-semibold text-[#722F37] capitalize">
                      {item.category.replace(/_/g, " ")}
                    </span>
                  </div>
                  <div className="p-4 flex-1 flex flex-col justify-between space-y-2.5">
                    <div className="space-y-1">
                      <h2 className="font-heritage text-xl font-bold text-[#26231F] leading-snug group-hover:text-[#722F37]">
                        {item.name}
                      </h2>
                      <div className="text-xs text-[#26231F]/75">
                        {item.region} • <span className="capitalize">{item.gender}</span>
                      </div>
                    </div>

                    <div className="space-y-2 pt-1 border-t border-[#EDE2D4]/70">
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="font-bold text-sm text-[#722F37]">
                          {formatCataloguePrice(
                            item.min_reference_price_paise,
                            item.max_reference_price_paise,
                            item.reference_price_paise,
                          )}
                        </span>
                        <span className="text-[10px] text-[#26231F]/65 shrink-0">
                          {item.pricing_status === "REFERENCE_MARKET_RATE" ? "Ref. Guide" : "Simulated Price"}
                        </span>
                      </div>
                      <span className="inline-flex w-full items-center justify-center rounded-xl border border-[#722F37]/35 bg-[#F7F3EA] py-2 text-xs font-semibold text-[#722F37] group-hover:bg-[#722F37] group-hover:text-[#FFFCF6] transition-colors">
                        View Details
                      </span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}

          {/* Pagination */}
          <div className="flex items-center justify-center gap-3 pt-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => updateParam("page", String(page - 1))}
              className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] px-4 py-2 text-xs font-semibold disabled:opacity-40 cursor-pointer"
            >
              Previous
            </button>
            <span className="text-xs font-semibold text-[#722F37]">
              Page {page} of {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => updateParam("page", String(page + 1))}
              className="rounded-xl border border-[#EDE2D4] bg-[#FFFCF6] px-4 py-2 text-xs font-semibold disabled:opacity-40 cursor-pointer"
            >
              Next
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          {marketProducts.length === 0 ? (
            <div className="rounded-2xl border border-[#EDE2D4] bg-[#FFFCF6] p-8 text-center text-sm text-[#26231F]/75">
              No published artisan listings match these filters yet.
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
              {marketProducts.map((p) => (
                <SellerProductCard key={p.id} product={p} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
