import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { Bell, Menu, Search, User, X } from 'lucide-react';
import { WeaveLogoIcon } from './TextilePattern';
import { useApp } from '../context/AppContext';

export default function Navbar() {
  const { notifications, markNotificationsRead } = useApp();
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [notifOpen, setNotifOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const navigate = useNavigate();

  const unreadCount = notifications.filter((n) => !n.read).length;

  const navItems = [
    { label: 'Home', to: '/' },
    { label: 'Collections', to: '/collections' },
    { label: 'How it Works', to: '/#how-it-works' },
    { label: 'For Artisans', to: '/artisan' },
    { label: 'For Buyers', to: '/orders' },
  ];

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setSearchOpen(false);
    navigate(`/collections?q=${encodeURIComponent(searchQuery.trim())}`);
  };

  return (
    <header className="sticky top-0 z-50 bg-[#234638] text-[#F7F3E9] border-b border-[#B58A45]/25 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-20">
          {/* Brand Logo + Tagline */}
          <Link to="/" className="flex items-center gap-3 group shrink-0">
            <WeaveLogoIcon className="w-9 h-9 transition-transform duration-200 group-hover:scale-105" />
            <div className="leading-tight">
              <span className="font-serif text-2xl font-semibold tracking-wide text-white block">
                WeaveID
              </span>
              <span className="text-[10px] tracking-[0.22em] uppercase text-[#B58A45] font-medium block">
                THE HANDLOOM IDENTITY
              </span>
            </div>
          </Link>

          {/* Desktop Navigation */}
          <nav className="hidden lg:flex items-center gap-7">
            {navItems.map((item) =>
              item.to.startsWith('/#') ? (
                <a
                  key={item.label}
                  href={item.to}
                  className="text-sm font-medium text-[#F7F3E9]/85 hover:text-[#B58A45] transition-colors"
                >
                  {item.label}
                </a>
              ) : (
                <NavLink
                  key={item.label}
                  to={item.to}
                  end={item.to === '/'}
                  className={({ isActive }) =>
                    `text-sm font-medium transition-colors ${
                      isActive
                        ? 'text-[#B58A45] border-b border-[#B58A45] pb-1'
                        : 'text-[#F7F3E9]/85 hover:text-[#B58A45]'
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              )
            )}
          </nav>

          {/* Right Action Icons */}
          <div className="flex items-center gap-2 sm:gap-3">
            {/* Search Toggle */}
            <button
              type="button"
              onClick={() => {
                setSearchOpen((prev) => !prev);
                setNotifOpen(false);
              }}
              aria-label="Search collections"
              className="p-2 rounded-full text-[#F7F3E9]/85 hover:text-[#B58A45] hover:bg-white/5 transition-colors"
            >
              <Search className="w-5 h-5" />
            </button>

            {/* Notifications */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((prev) => !prev);
                  setSearchOpen(false);
                  if (!notifOpen) markNotificationsRead();
                }}
                aria-label="Notifications"
                className="p-2 rounded-full text-[#F7F3E9]/85 hover:text-[#B58A45] hover:bg-white/5 transition-colors relative"
              >
                <Bell className="w-5 h-5" />
                {unreadCount > 0 && (
                  <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-[#A85D42] ring-2 ring-[#234638]" />
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl bg-white text-[#292923] shadow-xl border border-[#B58A45]/25 overflow-hidden z-50">
                  <div className="px-4 py-3 bg-[#F7F3E9] border-b border-[#B58A45]/20 flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wider text-[#234638]">
                      Notifications
                    </span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-[#5C5B52] hover:text-[#292923]"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                  <div className="divide-y divide-[#EDE6D4] max-h-72 overflow-y-auto">
                    {notifications.map((n) => (
                      <Link
                        key={n.id}
                        to={n.link}
                        onClick={() => setNotifOpen(false)}
                        className="block px-4 py-3 hover:bg-[#F7F3E9]/60 transition-colors"
                      >
                        <p className="text-sm font-medium text-[#234638]">{n.title}</p>
                        <p className="text-xs text-[#5C5B52] mt-0.5">{n.detail}</p>
                      </Link>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Profile */}
            <Link
              to="/artisan"
              aria-label="Artisan Profile & Dashboard"
              className="p-2 rounded-full text-[#F7F3E9]/85 hover:text-[#B58A45] hover:bg-white/5 transition-colors"
            >
              <User className="w-5 h-5" />
            </Link>

            {/* Mobile menu button */}
            <button
              type="button"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-label="Toggle navigation menu"
              className="lg:hidden p-2 rounded-lg text-[#F7F3E9] hover:bg-white/5"
            >
              {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Expandable Search Bar */}
        {searchOpen && (
          <form
            onSubmit={handleSearchSubmit}
            className="pb-4 pt-1 flex items-center gap-2"
          >
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search Kanchipuram, Pochampally Ikat, Gadwal Cotton..."
              className="flex-1 rounded-lg bg-[#193329] border border-[#B58A45]/40 px-4 py-2 text-sm text-white placeholder-[#F7F3E9]/50 focus:outline-none focus:border-[#B58A45]"
              autoFocus
            />
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-[#B58A45] text-white text-sm font-medium hover:bg-[#a07839] transition-colors"
            >
              Search
            </button>
          </form>
        )}

        {/* Mobile Drawer */}
        {mobileOpen && (
          <nav className="lg:hidden pb-4 pt-2 border-t border-[#B58A45]/20 flex flex-col gap-2">
            {navItems.map((item) =>
              item.to.startsWith('/#') ? (
                <a
                  key={item.label}
                  href={item.to}
                  onClick={() => setMobileOpen(false)}
                  className="px-3 py-2 rounded-lg text-sm font-medium text-[#F7F3E9]/90 hover:bg-white/5"
                >
                  {item.label}
                </a>
              ) : (
                <NavLink
                  key={item.label}
                  to={item.to}
                  end={item.to === '/'}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `px-3 py-2 rounded-lg text-sm font-medium ${
                      isActive
                        ? 'bg-white/10 text-[#B58A45]'
                        : 'text-[#F7F3E9]/90 hover:bg-white/5'
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              )
            )}
            <Link
              to="/verify"
              onClick={() => setMobileOpen(false)}
              className="px-3 py-2 rounded-lg text-sm font-medium text-[#B58A45] hover:bg-white/5"
            >
              Verify Fabric Fingerprint
            </Link>
          </nav>
        )}
      </div>
    </header>
  );
}
