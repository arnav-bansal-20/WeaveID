import React from 'react';
import { Link } from 'react-router-dom';
import { WeaveLogoIcon } from './TextilePattern';

export default function Footer() {
  return (
    <footer className="bg-[#234638] text-[#F7F3E9] border-t border-[#B58A45]/30">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-10">
          {/* About WeaveID */}
          <div className="md:col-span-2">
            <Link to="/" className="flex items-center gap-3 mb-4">
              <WeaveLogoIcon className="w-8 h-8" />
              <div>
                <span className="font-serif text-xl font-semibold text-white block">
                  WeaveID
                </span>
                <span className="text-[10px] tracking-[0.2em] uppercase text-[#B58A45] block">
                  THE HANDLOOM IDENTITY
                </span>
              </div>
            </Link>
            <p className="text-sm text-[#F7F3E9]/80 max-w-md leading-relaxed">
              An Agentic AI-powered platform connecting India&apos;s handloom artisans directly
              with conscious buyers through macro fabric fingerprinting, fair market pricing,
              and milestone-based escrow.
            </p>
            <p className="text-xs text-[#B58A45] mt-4">
              Prototype Notice: Product prices, AI responses, and escrow transactions shown
              are demonstration data unless connected to a live backend.
            </p>
          </div>

          {/* Platform Links */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-[#B58A45] mb-4">
              Platform
            </h3>
            <ul className="space-y-2.5 text-sm text-[#F7F3E9]/85">
              <li>
                <a href="/#how-it-works" className="hover:text-[#B58A45] transition-colors">
                  How it works
                </a>
              </li>
              <li>
                <Link to="/artisan" className="hover:text-[#B58A45] transition-colors">
                  For artisans
                </Link>
              </li>
              <li>
                <Link to="/collections" className="hover:text-[#B58A45] transition-colors">
                  For buyers
                </Link>
              </li>
              <li>
                <Link to="/verify" className="hover:text-[#B58A45] transition-colors">
                  Verify a fabric
                </Link>
              </li>
              <li>
                <Link to="/orders" className="hover:text-[#B58A45] transition-colors">
                  Orders &amp; escrow
                </Link>
              </li>
            </ul>
          </div>

          {/* Contact & Legal */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-[#B58A45] mb-4">
              Contact &amp; Trust
            </h3>
            <ul className="space-y-2.5 text-sm text-[#F7F3E9]/85">
              <li>
                <a
                  href="mailto:hello@weaveid.in"
                  className="hover:text-[#B58A45] transition-colors"
                >
                  hello@weaveid.in
                </a>
              </li>
              <li className="text-[#F7F3E9]/70">
                Guild Support: Kanchipuram · Pochampally · Varanasi
              </li>
              <li>
                <Link to="/verify" className="hover:text-[#B58A45] transition-colors">
                  Privacy &amp; Terms
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-12 pt-6 border-t border-[#B58A45]/20 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-[#F7F3E9]/65">
          <p>© {new Date().getFullYear()} WeaveID. Crafted for Bharat Hackathon.</p>
          <p>Direct Handloom Trade · Fabric Fingerprint Provenance</p>
        </div>
      </div>
    </footer>
  );
}
