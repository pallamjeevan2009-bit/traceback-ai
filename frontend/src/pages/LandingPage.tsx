import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BellRing,
  Building2,
  Camera,
  CheckCircle2,
  ChevronDown,
  Cpu,
  Lock,
  Search,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { api } from "../services/api";

interface PublicStats {
  total_reports: number;
  lost_reports: number;
  found_reports: number;
  ai_matches_identified: number;
  items_recovered: number;
  partner_organizations: number;
}

const FAQS = [
  {
    q: "How does TraceBack AI match lost and found items without manual searching?",
    a: "When any report or photo is submitted, our Report Analysis Agent and Image Intelligence Agent extract visual embeddings, semantic text embeddings, colours, brands, and location/time context. The Matchmaking Agent scores candidates across 7 weighted dimensions automatically.",
  },
  {
    q: "How do you prevent false claims on found belongings?",
    a: "Private identifying details and storage locations are encrypted and never displayed publicly. Our Ownership Verification Agent generates item-specific challenge questions that only the rightful owner can answer, and uncertain cases escalate to human administrators.",
  },
  {
    q: "Can universities, airports, and event organizers use TraceBack AI?",
    a: "Yes. Organization Managers get a dedicated institutional dashboard to track items in custody, assign staff and recovery agents, oversee handovers, and monitor location-based analytics.",
  },
  {
    q: "How are sensitive documents and ID cards protected?",
    a: "Identity cards and documents undergo automatic central-region privacy blurring upon upload, and our sanitizers redact visible emails, phone numbers, and ID sequences from public previews.",
  },
];

export function LandingPage() {
  const [stats, setStats] = useState<PublicStats | null>(null);
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  useEffect(() => {
    api
      .get<PublicStats>("/api/public/stats")
      .then((res) => setStats(res.data))
      .catch(() => {});
  }, []);

  return (
    <div className="bg-slate-50">
      {/* 2 & 3 & 4 & 5 & 6: Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-200/80 bg-gradient-to-b from-white via-slate-50 to-blue-50/40 pt-10 pb-14 sm:pt-16 sm:pb-20 lg:pt-24 lg:pb-28">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid items-center gap-8 sm:gap-12 lg:grid-cols-12">
            <motion.div
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45 }}
              className="lg:col-span-7"
            >
              <div className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50/80 px-3.5 py-1 text-xs font-semibold text-blue-800">
                <Sparkles className="h-3.5 w-3.5 text-violet-600" />
                7-Agent Autonomous Recovery Ecosystem
              </div>
              <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-navy-900 sm:mt-5 sm:text-5xl lg:text-6xl">
                Lost Something?{" "}
                <span className="bg-gradient-to-r from-navy-900 via-blue-700 to-violet-600 bg-clip-text text-transparent">
                  Let&apos;s Bring It Back.
                </span>
              </h1>
              <p className="mt-4 max-w-2xl text-base leading-relaxed text-slate-600 sm:mt-5 sm:text-lg">
                An intelligent Lost &amp; Found platform that connects missing belongings with their rightful owners through AI-powered matching and secure verification.
              </p>
              <div className="mt-6 flex flex-col gap-3 sm:mt-8 sm:flex-row sm:flex-wrap sm:gap-4">
                <Link to="/report-lost" className="btn-primary w-full px-6 py-3.5 text-base sm:w-auto">
                  Report Lost Item
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link to="/report-found" className="btn-secondary w-full px-6 py-3.5 text-base sm:w-auto">
                  Report Found Item
                </Link>
              </div>
              <div className="mt-8 flex flex-wrap items-center gap-6 text-xs font-medium text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  Multimodal Image &amp; Text Vectors
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Lock className="h-4 w-4 text-blue-600" />
                  Encrypted Private Features
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <BellRing className="h-4 w-4 text-violet-600" />
                  Live WebSocket Alerts
                </span>
              </div>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, scale: 0.97 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.5, delay: 0.1 }}
              className="lg:col-span-5"
            >
              <div className="card-surface p-6">
                <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                  <div>
                    <span className="text-xs font-bold uppercase tracking-wider text-blue-700">Live Agent Pipeline</span>
                    <h3 className="text-base font-bold text-navy-900">Autonomous Match Evaluation</h3>
                  </div>
                  <span className="rounded-full bg-emerald-100 px-2.5 py-1 text-xs font-bold text-emerald-800">
                    91.4% Very High Match
                  </span>
                </div>
                <div className="mt-4 space-y-3">
                  {[
                    { name: "Image Intelligence Agent", detail: "512-d vector cosine similarity: 94.2%", color: "bg-blue-600" },
                    { name: "Report Analysis Agent", detail: "Category: Bags · Colour: Black · Campus Library", color: "bg-violet-600" },
                    { name: "Ownership Verification Agent", detail: "3 private challenge questions issued", color: "bg-navy-900" },
                    { name: "Recovery Coordination Agent", detail: "Safe handover desk scheduled & confirmed", color: "bg-emerald-600" },
                  ].map((step) => (
                    <div key={step.name} className="flex items-start gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                      <span className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full ${step.color}`} />
                      <div>
                        <p className="text-xs font-bold text-slate-900">{step.name}</p>
                        <p className="text-xs text-slate-600">{step.detail}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </motion.div>
          </div>
        </div>
      </section>

      {/* 12: Platform Statistics */}
      <section className="border-b border-slate-200 bg-white py-12">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-2 gap-6 md:grid-cols-4">
            {[
              { label: "Total Reports Logged", value: stats?.total_reports ?? 0 },
              { label: "AI Matches Identified", value: stats?.ai_matches_identified ?? 0 },
              { label: "Items Successfully Recovered", value: stats?.items_recovered ?? 0 },
              { label: "Partner Institutions", value: stats?.partner_organizations ?? 1 },
            ].map((stat) => (
              <div key={stat.label} className="rounded-2xl border border-slate-100 bg-slate-50/60 p-5 text-center">
                <div className="text-3xl font-extrabold text-navy-900">{stat.value}</div>
                <div className="mt-1 text-xs font-medium text-slate-500">{stat.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 7: How It Works */}
      <section className="py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <span className="text-xs font-bold uppercase tracking-widest text-blue-700">How It Works</span>
            <h2 className="mt-2 text-3xl font-bold text-navy-900">From Loss to Verified Return in 4 Steps</h2>
          </div>
          <div className="mt-12 grid gap-6 md:grid-cols-4">
            {[
              { icon: Camera, title: "1. Submit Report & Photos", desc: "Upload photos and details of a lost or found item. Sensitive details stay encrypted." },
              { icon: Cpu, title: "2. Multi-Agent AI Analysis", desc: "Vision & semantic embeddings index object type, colours, brand, and context." },
              { icon: ShieldCheck, title: "3. Verify Ownership", desc: "Claimants answer private AI-generated questions without exposing hidden item traits." },
              { icon: Users, title: "4. Safe Handover", desc: "Recovery agents coordinate safe public pickup with dual confirmation closure." },
            ].map((item) => (
              <div key={item.title} className="card-surface p-6">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
                  <item.icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-base font-bold text-navy-900">{item.title}</h3>
                <p className="mt-2 text-sm text-slate-600">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 8, 9, 10: AI-Powered Matching, Secure Ownership Verification, Real-Time Notifications */}
      <section className="border-y border-slate-200 bg-white py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-8 lg:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 p-7">
              <Search className="h-7 w-7 text-blue-600" />
              <h3 className="mt-4 text-xl font-bold text-navy-900">AI-Powered Matching</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                Weighted 7-dimension scoring across Image (30%), Description (25%), Category (10%), Colour (10%), Location (10%), Time (5%), and Distinctive Features (10%) powered by pgvector similarity.
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 p-7">
              <Lock className="h-7 w-7 text-violet-600" />
              <h3 className="mt-4 text-xl font-bold text-navy-900">Secure Ownership Verification</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                Found item secrets are Fernet-encrypted. Claimants are challenged with blind questions, attempt limits, fraud screening, and human admin escalation for ambiguous claims.
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 p-7">
              <BellRing className="h-7 w-7 text-emerald-600" />
              <h3 className="mt-4 text-xl font-bold text-navy-900">Real-Time Notifications</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                Instant WebSocket alerts and email updates whenever high-confidence matches, verification challenges, handover schedules, or confirmations occur.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 11: Organizations and Institutions */}
      <section className="py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="card-surface overflow-hidden bg-gradient-to-r from-navy-900 to-navy-700 p-8 text-white sm:p-12">
            <div className="grid items-center gap-8 lg:grid-cols-12">
              <div className="lg:col-span-8">
                <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold">
                  <Building2 className="h-4 w-4" />
                  Organizations &amp; Institutions
                </div>
                <h2 className="mt-4 text-3xl font-bold">Built for Campuses, Airports, Malls &amp; Events</h2>
                <p className="mt-3 text-sm leading-relaxed text-slate-200">
                  Manage items held in custody, assign authorized recovery staff, track premises-level analytics, and streamline verified handovers from one unified institutional console.
                </p>
              </div>
              <div className="lg:col-span-4 lg:text-right">
                <Link to="/register" className="inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 text-sm font-bold text-navy-900 shadow-lg hover:bg-slate-100">
                  Register Organization
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 13: Frequently Asked Questions */}
      <section className="border-t border-slate-200 bg-white py-20">
        <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
          <h2 className="text-center text-3xl font-bold text-navy-900">Frequently Asked Questions</h2>
          <div className="mt-10 space-y-3">
            {FAQS.map((item, idx) => (
              <div key={item.q} className="rounded-2xl border border-slate-200 bg-slate-50/50">
                <button
                  type="button"
                  aria-expanded={openFaq === idx}
                  aria-controls={`faq-panel-${idx}`}
                  onClick={() => setOpenFaq(openFaq === idx ? null : idx)}
                  className="flex w-full items-center justify-between px-5 py-4 text-left text-sm font-semibold text-navy-900"
                >
                  {item.q}
                  <ChevronDown className={`h-4 w-4 transition ${openFaq === idx ? "rotate-180" : ""}`} aria-hidden="true" />
                </button>
                {openFaq === idx && (
                  <div id={`faq-panel-${idx}`} className="px-5 pb-4 text-sm text-slate-600">
                    {item.a}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 14: Footer */}
      <footer className="border-t border-slate-200 bg-navy-900 py-10 text-slate-300">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 sm:flex-row sm:px-6 lg:px-8">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-blue-400" />
            <span className="font-bold text-white">TraceBack AI</span>
            <span className="text-xs text-slate-400">· Intelligent Lost &amp; Found Platform</span>
          </div>
          <div className="flex gap-6 text-xs">
            <Link to="/report-lost" className="hover:text-white">Report Lost</Link>
            <Link to="/report-found" className="hover:text-white">Report Found</Link>
            <Link to="/browse" className="hover:text-white">Browse Reports</Link>
            <Link to="/login" className="hover:text-white">Sign In</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
