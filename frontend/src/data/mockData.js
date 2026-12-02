import heroArtisan from '../assets/hero-artisan.jpg';
import fabricMacro from '../assets/fabric-macro.jpg';
import empowermentArtisan from '../assets/empowerment-artisan.jpg';
import kanchipuram from '../assets/kanchipuram-silk.jpg';
import gadwal from '../assets/gadwal-cotton.jpg';
import pochampally from '../assets/pochampally-ikat.jpg';

export const ASSETS = {
  heroArtisan,
  fabricMacro,
  empowermentArtisan,
  kanchipuram,
  gadwal,
  pochampally,
};

export const ARTISAN_PROFILE = {
  id: 'ART-KAN-019',
  name: 'Lakshmi Devi',
  avatar: heroArtisan,
  guild: 'Kanchipuram Master Weavers Guild',
  cluster: 'Kanchipuram, Tamil Nadu',
  loomType: '3-Shuttle Korvai Pit Loom',
  stats: {
    totalRegisteredFabrics: 18,
    activeListings: 6,
    verifiedOrders: 14,
    escrowBalance: 48500,
  },
};

export const PRODUCTS = [
  {
    id: 'WID-KAN-1042',
    name: 'Kanchipuram Temple-Border Silk Saree',
    craft: 'Korvai Zari Silk',
    state: 'Tamil Nadu',
    region: 'Kanchipuram, Tamil Nadu',
    tradition: 'Korvai Pit Loom',
    material: 'Pure Mulberry Silk & Tested Gold Zari',
    work: 'Handwoven Temple Zari Border',
    artisanName: 'Lakshmi Devi',
    price: 18500,
    priceFloor: 15800,
    verified: true,
    fingerprintId: 'FP-KAN-8841-A9',
    image: kanchipuram,
    gallery: [kanchipuram, fabricMacro, heroArtisan],
    description:
      'Authentic three-shuttle Korvai Kanchipuram silk saree woven over 18 days with interlocked temple borders and registered macro weave fingerprint.',
    leadTime: '14–18 days',
    minOrderQty: 1,
  },
  {
    id: 'WID-POC-2087',
    name: 'Pochampally Double-Ikat Patola Saree',
    craft: 'Double Ikat',
    state: 'Telangana',
    region: 'Bhoodan Pochampally, Telangana',
    tradition: 'Tie-Resist Loom',
    material: 'Handspun Mulberry Silk',
    work: 'Geometric Double-Ikat Motifs',
    artisanName: 'Rameshwar Rao',
    price: 14200,
    priceFloor: 12000,
    verified: true,
    fingerprintId: 'FP-POC-3104-B2',
    image: pochampally,
    gallery: [pochampally, fabricMacro, empowermentArtisan],
    description:
      'Precision-dyed double-ikat silk saree featuring geometric navratna patterns aligned across warp and weft before weaving.',
    leadTime: '12–15 days',
    minOrderQty: 1,
  },
  {
    id: 'WID-GAD-3015',
    name: 'Gadwal Kuttu Cotton-Silk Saree',
    craft: 'Kuttu Interlock',
    state: 'Telangana',
    region: 'Gadwal, Telangana',
    tradition: 'Kuttu Pit Loom',
    material: 'Unbleached Cotton Body & Silk Pallu',
    work: 'Hand-interlocked Zari Pallu',
    artisanName: 'Padmavathi Amma',
    price: 7800,
    priceFloor: 6500,
    verified: true,
    fingerprintId: 'FP-GAD-5520-C7',
    image: gadwal,
    gallery: [gadwal, fabricMacro, heroArtisan],
    description:
      'Featherweight handloom Gadwal cotton body joined seamlessly to a rich mulberry silk pallu using traditional Kuttu interlocking.',
    leadTime: '7–10 days',
    minOrderQty: 1,
  },
];

export const INITIAL_APPROVAL_QUEUE = [
  {
    id: 'APR-101',
    type: 'AI Listing Draft',
    title: 'Kanchipuram Korvai Crimson Silk — 100% Pure Mulberry',
    suggestedPrice: 18500,
    priceFloor: 15800,
    status: 'pending',
    createdAt: '12m ago',
    source: 'WeaveID Listing Agent',
  },
  {
    id: 'APR-102',
    type: 'Bulk Negotiation',
    title: '15× Gadwal Kuttu Cotton-Silk — 12% Guild Counteroffer',
    suggestedPrice: 102960,
    priceFloor: 97500,
    status: 'pending',
    createdAt: '1h ago',
    source: 'Buyer Negotiation Agent',
  },
];

export const INITIAL_ACTIVITY = [
  {
    id: 'ACT-1',
    title: 'Fabric Fingerprint Registered',
    detail: 'FP-KAN-8841-A9 minted from 1200 DPI macro weave scan.',
    time: '2h ago',
    type: 'verified',
  },
  {
    id: 'ACT-2',
    title: 'Escrow Milestone Queued',
    detail: 'Order #ORD-2026-418 awaiting final delivery scan.',
    time: 'Yesterday',
    type: 'agent',
  },
];

export const SAMPLE_ORDERS = [
  {
    id: 'ORD-2026-418',
    productId: 'WID-KAN-1042',
    productName: 'Kanchipuram Temple-Border Silk Saree',
    quantity: 1,
    buyerName: 'Ananya Sharma',
    buyerLocation: 'Bengaluru, Karnataka',
    artisanName: 'Lakshmi Devi',
    artisanLocation: 'Kanchipuram, Tamil Nadu',
    orderValue: 18500,
    escrowAmount: 18500,
    releasedAmount: 11100,
    currentMilestoneIndex: 3,
    isSimulatedPayment: true,
    evidence: [
      {
        label: 'Raw Silk & Zari Dye Lot Receipt',
        timestamp: 'Nov 24, 2026',
        status: 'Verified',
      },
      {
        label: '50% Mid-Loom Progress Photo',
        timestamp: 'Nov 29, 2026',
        status: 'Verified',
      },
    ],
    milestones: [
      {
        id: 'm1',
        title: 'Buyer payment funded',
        description: '₹18,500 locked in simulated WeaveID milestone escrow.',
        status: 'completed',
        date: 'Nov 22, 2026',
        amount: '₹18,500 funded',
      },
      {
        id: 'm2',
        title: 'Yarn payment released',
        description: '30% advance released for raw mulberry silk & zari.',
        status: 'completed',
        date: 'Nov 24, 2026',
        amount: '₹5,550 released',
      },
      {
        id: 'm3',
        title: '50% progress photo verified',
        description: 'Mid-loom verification photo approved.',
        status: 'completed',
        date: 'Nov 29, 2026',
        amount: '₹5,550 released',
      },
      {
        id: 'm4',
        title: 'Delivery verified through fabric fingerprint',
        description: 'Buyer scans macro weave patch to confirm FP-KAN-8841-A9.',
        status: 'current',
        date: 'Awaiting scan',
        amount: 'Verification gate',
      },
      {
        id: 'm5',
        title: 'Final payment released',
        description: 'Remaining balance released to artisan.',
        status: 'pending',
        date: 'Pending',
        amount: '₹7,400 pending',
      },
    ],
    transactions: [
      {
        id: 'TXN-SIM-103',
        label: 'Simulated Milestone: 50% progress photo verified',
        amount: '₹5,550 released',
        date: 'Nov 29, 2026',
        status: 'Simulated',
      },
      {
        id: 'TXN-SIM-102',
        label: 'Simulated Milestone: Yarn payment released',
        amount: '₹5,550 released',
        date: 'Nov 24, 2026',
        status: 'Simulated',
      },
      {
        id: 'TXN-SIM-101',
        label: 'Simulated Escrow Deposit (Buyer)',
        amount: '+₹18,500',
        date: 'Nov 22, 2026',
        status: 'Simulated',
      },
    ],
  },
];
