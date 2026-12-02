import React, { createContext, useContext, useState } from 'react';
import {
  ARTISAN_PROFILE,
  INITIAL_ACTIVITY,
  INITIAL_APPROVAL_QUEUE,
  PRODUCTS,
  SAMPLE_ORDERS,
} from '../data/mockData';

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [products] = useState(PRODUCTS);
  const [favorites, setFavorites] = useState(['WID-KAN-1042']);
  const [approvalQueue, setApprovalQueue] = useState(INITIAL_APPROVAL_QUEUE);
  const [recentActivity, setRecentActivity] = useState(INITIAL_ACTIVITY);
  const [orders, setOrders] = useState(SAMPLE_ORDERS);
  const [notifications, setNotifications] = useState([
    {
      id: 'n1',
      title: '2 actions awaiting artisan approval',
      detail: 'Review AI listing draft and bulk negotiation counteroffer.',
      read: false,
      link: '/artisan',
    },
    {
      id: 'n2',
      title: 'Order #ORD-2026-418 ready for delivery scan',
      detail: 'Verify fabric fingerprint to release final simulated escrow tranche.',
      read: false,
      link: '/orders',
    },
  ]);

  const toggleFavorite = (productId) => {
    setFavorites((prev) =>
      prev.includes(productId)
        ? prev.filter((id) => id !== productId)
        : [...prev, productId]
    );
  };

  const addApprovalItem = (item) => {
    setApprovalQueue((prev) => [
      {
        ...item,
        id: `APR-${Math.floor(100 + Math.random() * 900)}`,
        status: 'pending',
        createdAt: 'Just now',
      },
      ...prev,
    ]);
    setNotifications((prev) => [
      {
        id: `n-${Date.now()}`,
        title: `New approval required: ${item.type}`,
        detail: item.title,
        read: false,
        link: '/artisan',
      },
      ...prev,
    ]);
  };

  const handleApprovalAction = (id, decision) => {
    setApprovalQueue((prev) =>
      prev.map((item) => (item.id === id ? { ...item, status: decision } : item))
    );
    const target = approvalQueue.find((item) => item.id === id);
    if (target) {
      setRecentActivity((prev) => [
        {
          id: `ACT-${Date.now()}`,
          title: `${target.type} ${decision === 'approved' ? 'approved' : 'rejected'}`,
          detail: target.title,
          time: 'Just now',
          type: decision === 'approved' ? 'verified' : 'agent',
        },
        ...prev,
      ]);
    }
  };

  const createSimulatedOrder = ({ product, quantity, totalAmount }) => {
    const newOrderId = `ORD-2026-${Math.floor(500 + Math.random() * 499)}`;
    const yarnAdvance = Math.round(totalAmount * 0.3);
    const midWeave = Math.round(totalAmount * 0.3);
    const finalBalance = totalAmount - yarnAdvance - midWeave;

    const newOrder = {
      id: newOrderId,
      productId: product.id,
      productName: product.name,
      quantity,
      buyerName: 'Demo Buyer',
      buyerLocation: 'Bengaluru, Karnataka',
      artisanName: product.artisanName,
      artisanLocation: product.region,
      orderValue: totalAmount,
      escrowAmount: totalAmount,
      releasedAmount: 0,
      currentMilestoneIndex: 0,
      isSimulatedPayment: true,
      evidence: [
        {
          label: 'Simulated Escrow Funding Receipt',
          timestamp: 'Just now',
          status: 'Simulated',
        },
      ],
      milestones: [
        {
          id: 'm1',
          title: 'Buyer payment funded',
          description: `₹${totalAmount.toLocaleString('en-IN')} locked in simulated WeaveID milestone escrow.`,
          status: 'completed',
          date: 'Just now',
          amount: `₹${totalAmount.toLocaleString('en-IN')} funded`,
        },
        {
          id: 'm2',
          title: 'Yarn payment released',
          description: '30% advance queued for raw yarn & zari.',
          status: 'current',
          date: 'Pending artisan dispatch',
          amount: `₹${yarnAdvance.toLocaleString('en-IN')} queued`,
        },
        {
          id: 'm3',
          title: '50% progress photo verified',
          description: 'Artisan uploads mid-loom verification photo.',
          status: 'pending',
          date: 'Pending',
          amount: `₹${midWeave.toLocaleString('en-IN')} pending`,
        },
        {
          id: 'm4',
          title: 'Delivery verified through fabric fingerprint',
          description: `Buyer scans macro weave patch to confirm ${product.fingerprintId}.`,
          status: 'pending',
          date: 'Pending',
          amount: 'Verification gate',
        },
        {
          id: 'm5',
          title: 'Final payment released',
          description: 'Remaining balance released to artisan.',
          status: 'pending',
          date: 'Pending',
          amount: `₹${finalBalance.toLocaleString('en-IN')} pending`,
        },
      ],
      transactions: [
        {
          id: `TXN-SIM-${Math.floor(200 + Math.random() * 700)}`,
          label: 'Simulated Escrow Deposit (Buyer)',
          amount: `+₹${totalAmount.toLocaleString('en-IN')}`,
          date: 'Today',
          status: 'Simulated',
        },
      ],
    };

    setOrders((prev) => [newOrder, ...prev]);
    return newOrder;
  };

  const advanceSimulatedMilestone = (orderId) => {
    setOrders((prev) =>
      prev.map((order) => {
        if (order.id !== orderId) return order;
        const currentIdx = order.milestones.findIndex((m) => m.status === 'current');
        if (currentIdx === -1) return order;

        const updatedMilestones = order.milestones.map((m, idx) => {
          if (idx === currentIdx) {
            return { ...m, status: 'completed', date: 'Simulated just now' };
          }
          if (idx === currentIdx + 1) {
            return { ...m, status: 'current', date: 'In progress' };
          }
          return m;
        });

        const allDone = currentIdx === order.milestones.length - 1;
        const nextReleased = allDone
          ? order.orderValue
          : Math.min(order.orderValue, order.releasedAmount + Math.round(order.orderValue * 0.3));

        return {
          ...order,
          milestones: updatedMilestones,
          releasedAmount: nextReleased,
          transactions: [
            {
              id: `TXN-SIM-${Math.floor(300 + Math.random() * 699)}`,
              label: `Simulated Milestone: ${order.milestones[currentIdx].title}`,
              amount: order.milestones[currentIdx].amount,
              date: 'Just now',
              status: 'Simulated',
            },
            ...order.transactions,
          ],
        };
      })
    );
  };

  const markNotificationsRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
  };

  return (
    <AppContext.Provider
      value={{
        products,
        favorites,
        toggleFavorite,
        artisanProfile: ARTISAN_PROFILE,
        approvalQueue,
        addApprovalItem,
        handleApprovalAction,
        recentActivity,
        orders,
        createSimulatedOrder,
        advanceSimulatedMilestone,
        notifications,
        markNotificationsRead,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
