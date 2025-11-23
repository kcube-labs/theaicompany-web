'use client';

import { useState, useEffect, useMemo } from 'react';
import {
  Lightbulb,
  Brain,
  Shield,
  Users,
  Phone,
  ChevronsRight,
  Award,
  Zap,
  Search,
  Loader,
  TrendingUp,
} from 'lucide-react';
import ServiceCard from './components/ServiceCard';
import UseCaseCard from './components/UseCaseCard';
import ChatModal from './components/ChatModal';
import ClickToCallButton from './components/ClickToCallButton';
import type { UseCase } from '@/lib/types';

// Determine unique industries for filtering buttons
const UNIQUE_INDUSTRIES = [
  'All',
  "Govt./PSU's",
  'Financial Services',
  'Manufacturing',
  'Logistics & Transportation',
  'Global Citizen Services',
  'Telecommunications',
];

export default function Home() {
  const [isChatOpen, setIsChatOpen] = useState(false);
  const [useCases, setUseCases] = useState<UseCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterIndustry, setFilterIndustry] = useState('All');

  // Fetch use cases from API
  useEffect(() => {
    const fetchUseCases = async () => {
      try {
        const params = new URLSearchParams();
        if (searchTerm) params.append('search', searchTerm);
        if (filterIndustry && filterIndustry !== 'All') params.append('industry', filterIndustry);

        const response = await fetch(`/api/use-cases?${params.toString()}`);
        if (response.ok) {
          const data = await response.json();
          setUseCases(data.useCases || []);
        } else {
          console.error('Failed to fetch use cases');
        }
      } catch (error) {
        console.error('Error fetching use cases:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchUseCases();
  }, [searchTerm, filterIndustry]);

  // Client-side filtering (backup if API doesn't handle it)
  const filteredUseCases = useMemo(() => {
    let cases = useCases;

    // Filter by Industry (if not already filtered by API)
    if (filterIndustry !== 'All') {
      cases = cases.filter((c) => c.Industry === filterIndustry);
    }

    // Filter by Search Term (if not already filtered by API)
    if (searchTerm.trim() !== '') {
      const lowerSearchTerm = searchTerm.toLowerCase();
      cases = cases.filter(
        (c) =>
          c.Use_Case.toLowerCase().includes(lowerSearchTerm) ||
          c.Account.toLowerCase().includes(lowerSearchTerm) ||
          c.Description.toLowerCase().includes(lowerSearchTerm)
      );
    }

    return cases;
  }, [useCases, filterIndustry, searchTerm]);

  const navItems = [
    { name: 'Consulting', icon: Lightbulb, hash: '#consulting' },
    { name: 'Platform', icon: Brain, hash: '#platform-detail' },
    { name: 'Digital Trust', icon: Shield, hash: '#trust-detail' },
    { name: 'Client Success', icon: Users, hash: '#success' },
  ];

  return (
    <div className="min-h-screen bg-gray-50 font-sans antialiased text-gray-800">
      {/* Sticky Header and Navigation */}
      <header className="sticky top-0 z-50 bg-white/95 backdrop-blur-sm shadow-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <a href="#" className="flex-shrink-0 text-xl font-bold text-indigo-700 tracking-tight">
              theaicompany.co
            </a>
            <nav className="hidden md:flex space-x-8">
              {navItems.map((item) => (
                <a
                  key={item.name}
                  href={item.hash}
                  className="text-gray-600 hover:text-indigo-700 transition duration-150 ease-in-out font-medium"
                >
                  {item.name}
                </a>
              ))}
              <a
                href="#contact"
                className="text-white bg-indigo-600 hover:bg-indigo-700 px-3 py-1 rounded-full text-sm font-semibold transition shadow-md"
              >
                Get Started
              </a>
            </nav>
            {/* Mobile Menu Icon (Placeholder) */}
            <div className="md:hidden">
              <button className="text-gray-600 hover:text-indigo-700 focus:outline-none">
                <svg
                  className="w-6 h-6"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth="2"
                    d="M4 6h16M4 12h16m-7 6h7"
                  ></path>
                </svg>
              </button>
            </div>
          </div>
        </div>
      </header>

      <main>
        {/* 1. Hero Section - Location 1: Click-to-Call */}
        <section className="py-24 trusted-gradient text-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
            <p className="text-indigo-300 text-lg mb-4 font-medium tracking-wider uppercase">
              Enterprise AI & Automation Consulting
            </p>
            <h1 className="text-5xl sm:text-6xl lg:text-7xl font-extrabold mb-6 leading-tight">
              We Turn <span className="text-indigo-400">Enterprise Gaps</span> into AI-Powered Growth.
            </h1>
            <p className="text-xl sm:text-2xl text-gray-300 max-w-3xl mx-auto mb-10">
              <strong>The AI Company</strong> delivers scalable, consulting-led solutions, powered by our proprietary
              GenAI Agentic Platform, for profound business transformation and digital trust.
            </p>
            <div className="flex flex-col sm:flex-row justify-center items-center gap-4">
              {/* Location 1: Hero Section - Primary CTA replaced with click-to-call */}
              <ClickToCallButton variant="primary" className="w-full sm:w-auto">
                <span>Start Your AI Strategy Session</span>
              </ClickToCallButton>
              <button
                onClick={() => setIsChatOpen(true)}
                className="px-8 py-3 bg-white text-gray-900 text-lg font-semibold rounded-xl shadow-lg hover:bg-gray-100 transition transform hover:scale-[1.02] flex items-center space-x-2 w-full sm:w-auto"
              >
                <Brain className="w-5 h-5" />
                <span>Ask our AI KB</span>
              </button>
            </div>
          </div>
        </section>

        {/* 2. The Three Pillars of Service - Location 2: Service Cards */}
        <section id="consulting" className="py-20 sm:py-32 bg-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <h2 className="text-4xl font-bold text-center mb-4">Our Core Pillars of Transformation</h2>
            <p className="text-xl text-center text-gray-600 max-w-4xl mx-auto mb-16">
              Clear results require clear focus. We address your most complex issues through three integrated service
              lines.
            </p>

            <div className="grid md:grid-cols-3 gap-8">
              <ServiceCard
                icon={Lightbulb}
                title="AI & Automation Consulting"
                description="Identify critical business and technology issues. We craft phased, zero-to-one AI roadmaps, ensuring regulatory compliance and maximizing ROI from day one."
                ctaText="Define Your AI Roadmap"
                hash="#contact"
              />

              <ServiceCard
                icon={Brain}
                title="The GenAI Agentic Platform"
                description="Proprietary technology capable of spinning off specialized, autonomous agents tailored to unique client needs—from hyper-automation to complex data orchestration."
                ctaText="Explore Agentic Capabilities"
                hash="#platform-detail"
              />

              <ServiceCard
                icon={Shield}
                title="Digital Trust & Content Safety"
                description="Specialized service for identifying and assessing threats from fake online content (deepfakes, manipulated images, false claims) and developing deletion strategies."
                ctaText="Start a Risk Assessment"
                hash="#trust-detail"
              />
            </div>
          </div>
        </section>

        {/* 3. Platform Deep Dive Section - Location 3: Platform Section */}
        <section id="platform-detail" className="py-20 sm:py-32 bg-indigo-50">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="md:flex md:items-center md:space-x-12">
              <div className="md:w-1/2 mb-10 md:mb-0">
                <span className="inline-flex items-center justify-center p-3 bg-indigo-600 rounded-full mb-4">
                  <Zap className="h-8 w-8 text-white" />
                </span>
                <h3 className="text-3xl sm:text-4xl font-bold mb-4 text-gray-900">
                  Our Unique Advantage: The GenAI Agentic Platform
                </h3>
                <p className="text-lg text-gray-600 mb-6">
                  Most GenAI solutions are static. Ours is <strong>agentic and adaptive</strong>. Our platform is
                  designed to rapidly deploy, manage, and govern fleets of specialized AI agents that execute complex,
                  multi-step workflows across your enterprise ecosystem.
                </p>

                <div className="mt-8 p-6 bg-indigo-100 rounded-xl border border-indigo-300 shadow-inner">
                  <h4 className="text-2xl font-bold text-indigo-800 flex items-center mb-3">
                    <TrendingUp className="w-6 h-6 mr-3 text-indigo-600" /> Featured Use Case: Revenue Growth Platform
                  </h4>
                  <p className="text-gray-700 text-base mb-4">
                    This <strong>autonomous AI platform</strong> acts as an extended sales team, managing the entire
                    outreach lifecycle:
                  </p>
                  <ul className="space-y-2 text-sm text-gray-700">
                    <li className="flex items-start">
                      <ChevronsRight className="w-4 h-4 text-indigo-600 mt-1 mr-2 flex-shrink-0" />
                      <strong>Hyper-Personalization:</strong> Agents scan targets for their top 3 addressable
                      challenges to craft relevant outreach.
                    </li>
                    <li className="flex items-start">
                      <ChevronsRight className="w-4 h-4 text-indigo-600 mt-1 mr-2 flex-shrink-0" />
                      <strong>24/7 Contextual Response:</strong> Agents handle detailed prospect replies (case studies,
                      differentiators) autonomously, ensuring zero lead loss.
                    </li>
                    <li className="flex items-start">
                      <ChevronsRight className="w-4 h-4 text-indigo-600 mt-1 mr-2 flex-shrink-0" />
                      <strong>Multi-Channel Drip:</strong> Executes entire campaigns via Email, WhatsApp, and LinkedIn
                      until a meeting is booked.
                    </li>
                  </ul>
                </div>

                {/* Location 3: Platform Section - Replaced with click-to-call */}
                <div className="mt-8">
                  <ClickToCallButton variant="primary">
                    <span>Request a Platform Architecture Review</span>
                  </ClickToCallButton>
                </div>
              </div>
              <div className="md:w-1/2 rounded-2xl p-6 bg-white shadow-xl border border-gray-100">
                {/* Mockup of Agentic Workflow */}
                <div className="text-center p-4">
                  <h4 className="text-xl font-semibold mb-3 text-indigo-700">Agentic Workflow Example</h4>
                  <div className="space-y-4">
                    <div className="p-3 bg-gray-50 border border-gray-200 rounded-lg text-sm">
                      <span className="font-bold text-gray-900">1. Data Ingestion Agent:</span> Scans all internal
                      knowledge sources.
                    </div>
                    <ChevronsRight className="w-6 h-6 mx-auto text-indigo-400 rotate-90" />
                    <div className="p-3 bg-gray-50 border border-gray-200 rounded-lg text-sm">
                      <span className="font-bold text-gray-900">2. Planning Agent:</span> Deconstructs client query
                      into sub-tasks.
                    </div>
                    <ChevronsRight className="w-6 h-6 mx-auto text-indigo-400 rotate-90" />
                    <div className="p-3 bg-indigo-100 border border-indigo-200 rounded-lg text-sm font-semibold">
                      <span className="text-indigo-700">3. Execution Agent (Custom):</span> Writes code, updates CRM,
                      or drafts reports.
                    </div>
                    <ChevronsRight className="w-6 h-6 mx-auto text-indigo-400 rotate-90" />
                    <div className="p-3 bg-gray-50 border border-gray-200 rounded-lg text-sm">
                      <span className="font-bold text-gray-900">4. Review & Deliver Agent:</span> Validates output and
                      presents to user.
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 4. Reputation Management Handoff - Location 4: Reputation Section */}
        <section id="trust-detail" className="py-20 sm:py-32 bg-white">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
            <span className="inline-flex items-center justify-center p-3 bg-red-600 rounded-full mb-4">
              <Shield className="h-8 w-8 text-white" />
            </span>
            <h3 className="text-3xl sm:text-4xl font-bold mb-4 text-gray-900">
              Reputation Protection: Clear Strategy, Decisive Action
            </h3>
            <p className="text-xl text-gray-600 mb-8">
              When your brand is under threat from deepfakes or malicious content, you need a strategy backed by
              technology and a clear path to removal.
            </p>

            <div className="bg-red-50 p-6 sm:p-10 rounded-2xl shadow-lg border-2 border-red-300">
              <h4 className="text-2xl font-semibold text-red-800 mb-4 flex items-center justify-center">
                <Award className="w-6 h-6 mr-3" /> Our Strategic Partnership for Content Deletion
              </h4>
              <p className="text-lg text-gray-700 mb-6">
                <strong>The AI Company's</strong> role is the critical first step:{' '}
                <strong>AI-Powered Assessment and Deletion Strategy</strong>. We use specialized agents to trace the
                source and map a legal/technical removal path.
              </p>
              <div className="text-lg font-bold text-gray-900 mb-4">
                — Seamlessly Handing Off to Our Trusted Partner —
              </div>
              <p className="text-xl font-extrabold text-red-600 mb-6">
                Content Removal & ORM Execution by: <span className="underline">OnlyneReputation.com</span>
              </p>
              <p className="text-base text-gray-700">
                We ensure a <strong>transparent, single-point-of-contact experience</strong>. After our assessment, we
                securely hand your case to the industry leader, <strong>OnlyneReputation.com</strong>, who execute the
                final removal and long-term reputation management. This synergy provides both best-in-class AI analysis
                and guaranteed deletion execution.
              </p>
              {/* Location 4: Reputation Section - Replaced with click-to-call */}
              <div className="mt-6">
                <ClickToCallButton variant="primary" className="bg-red-600 hover:bg-red-700">
                  <span>Reputation Emergency? Start Here</span>
                </ClickToCallButton>
              </div>
            </div>
          </div>
        </section>

        {/* 5. Client Success & Trust Section - Location 5: Use Case Cards */}
        <section id="success" className="py-20 sm:py-32 trusted-gradient text-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <h2 className="text-4xl font-bold mb-4 text-indigo-300 text-center">
              Client Success: Real-World Use Cases
            </h2>
            <p className="text-xl text-gray-300 max-w-4xl mx-auto mb-10 text-center">
              Explore our dynamic portfolio of AI and automation solutions across various industries.
            </p>

            {/* Search and Filter Bar */}
            <div className="flex flex-col md:flex-row space-y-4 md:space-y-0 md:space-x-4 mb-10">
              <div className="relative flex-grow">
                <Search className="w-5 h-5 text-gray-400 absolute left-3 top-1/2 transform -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Search Use Cases, Accounts, or Keywords..."
                  className="w-full p-3 pl-10 border border-gray-300 rounded-xl text-gray-900 shadow-inner focus:ring-indigo-500 focus:border-indigo-500 transition"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                />
              </div>
              {/* Industry Filters */}
              <div className="flex space-x-2 overflow-x-auto pb-2">
                {UNIQUE_INDUSTRIES.map((industry) => (
                  <button
                    key={industry}
                    onClick={() => setFilterIndustry(industry)}
                    className={`flex-shrink-0 px-4 py-2 text-sm font-semibold rounded-full transition shadow-md whitespace-nowrap ${
                      filterIndustry === industry
                        ? 'bg-indigo-500 text-white shadow-indigo-400/50'
                        : 'bg-white text-gray-800 hover:bg-indigo-100'
                    }`}
                  >
                    {industry}
                  </button>
                ))}
              </div>
            </div>

            {/* Dynamic Case Study Grid */}
            <div className="min-h-[300px] flex items-center justify-center">
              {loading ? (
                <Loader className="w-8 h-8 animate-spin text-indigo-400" />
              ) : filteredUseCases.length > 0 ? (
                <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
                  {filteredUseCases.map((useCase) => (
                    <UseCaseCard key={useCase.id} useCase={useCase} />
                  ))}
                </div>
              ) : (
                <p className="text-xl text-gray-300 p-10 bg-white/10 rounded-xl">
                  No use cases found matching your search or filters. Try broadening your criteria.
                </p>
              )}
            </div>

            <div className="mt-12 flex justify-center">
              <ClickToCallButton variant="secondary" className="text-indigo-400 hover:text-indigo-200">
                <span>Discuss a Custom Use Case for Your Industry</span>
                <ChevronsRight className="w-5 h-5 ml-2" />
              </ClickToCallButton>
            </div>
          </div>
        </section>

        {/* 6. Contact Section - Location 6: COMPLETE REPLACEMENT with Click-to-Call */}
        <section id="contact" className="py-20 bg-gray-50">
          <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
            <h2 className="text-4xl font-bold mb-4 text-gray-900">Ready to Transform Your Business?</h2>
            <p className="text-xl text-gray-600 mb-8">
              Schedule a complimentary strategy session to diagnose your business gaps and define your AI opportunity.
            </p>
            <div className="bg-white p-8 rounded-xl shadow-2xl border border-gray-100">
              <p className="text-lg text-gray-700 mb-6">
                Prefer to speak directly? Call us now for immediate assistance.
              </p>
              {/* Location 6: Contact Section - Form completely replaced with click-to-call */}
              <ClickToCallButton variant="primary" className="w-full justify-center text-xl py-4">
                <span>Call Us Now</span>
              </ClickToCallButton>
              <p className="text-sm text-gray-500 mt-4">
                Our team is ready to discuss your AI transformation journey
              </p>
            </div>
          </div>
        </section>
      </main>

      {/* Footer - Location 7: Footer */}
      <footer className="bg-gray-900 text-white py-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row justify-between items-center space-y-4 md:space-y-0">
            <div className="text-sm">
              &copy; {new Date().getFullYear()} The AI Company. All rights reserved. | Strategic Partner:{' '}
              OnlyneReputation.com
            </div>
            {/* Location 7: Footer - Click-to-call link */}
            <div>
              <a
                href={`tel:${(process.env.NEXT_PUBLIC_PHONE_NUMBER as string) || '+919873154007'}`}
                className="text-green-400 hover:text-green-300 font-semibold underline inline-flex items-center space-x-2"
              >
                <Phone className="w-4 h-4" />
                <span>Call Us</span>
              </a>
            </div>
          </div>
        </div>
      </footer>

      {/* Location 8: Persistent Floating Button - Now visible on desktop AND mobile */}
      <ClickToCallButton variant="floating" className="!fixed bottom-4 right-4 z-50">
        <span className="sr-only">Click to Call</span>
      </ClickToCallButton>

      {/* Intelligent Knowledge Base Chat Modal */}
      <ChatModal isOpen={isChatOpen} onClose={() => setIsChatOpen(false)} />
    </div>
  );
}

