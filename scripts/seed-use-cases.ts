import { getSupabaseAdmin } from '../lib/supabase';
import type { UseCase } from '../lib/types';

// The raw use case data
const RAW_USE_CASE_DATA: Omit<UseCase, 'id' | 'created_at'>[] = [
  {
    Industry: "Govt./PSU's",
    Account: 'Oil & Gas',
    Use_Case: 'Generative AI-Driven Bid Evaluation System',
    Stat: 'Time saved: 2-3 months',
    Description:
      'AI system expedites tender evaluation by downloading bidder documents and applying GenAI to prepare Comparative Statements and Technical Queries, ensuring >80% accuracy and high security for sensitive data.',
    Channel: 'Web, Conv AI',
  },
  {
    Industry: "Govt./PSU's",
    Account: 'Railways',
    Use_Case: 'Expert System with NLP Search',
    Stat: 'Productivity: Enhanced',
    Description:
      'AI-powered Knowledge Management system combining NLP and Conversational AI to provide real-time, contextually relevant information across vast, scattered data sources, leading to reduced errors.',
    Channel: 'Web, Conv AI',
  },
  {
    Industry: "Govt./PSU's",
    Account: 'Home Affairs',
    Use_Case: 'Improving Crime Data Accuracy and Analysis',
    Stat: 'Accuracy: Improved',
    Description:
      'NLP-based machine learning system for law enforcement to predict missing fields and conduct multilingual keyword searches in FIR content, enhancing data retrieval and analysis efficiency.',
    Channel: 'Web, Conv AI',
  },
  {
    Industry: 'Financial Services',
    Account: 'Health Insurance',
    Use_Case: 'Automating Quality Audit for Telesales Calls',
    Stat: 'Efficiency: 80%+ Reduction',
    Description:
      'AI-Powered Quality Monitoring leveraging NLP and sentiment analysis to assess call quality, identify weak conversation areas, and provide actionable, real-time feedback for agents.',
    Channel: 'Automated Quality Management',
  },
  {
    Industry: 'Financial Services',
    Account: 'Banking',
    Use_Case: 'Managing Cards, Loans, Accounts, and Notifications',
    Stat: 'Engagement: Increased',
    Description:
      'Conversational AI enabling seamless transactions and management of credit/debit cards, loans, and accounts, along with personalized outbound notifications for offers and reminders.',
    Channel: 'Conv AI',
  },
  {
    Industry: 'Financial Services',
    Account: 'Banking & Insurance',
    Use_Case: 'Personalized and Interactive Voice Experiences',
    Stat: 'Collection: Improved',
    Description:
      'Automated Voice BOT and Visual IVR for multi-channel, multilingual policy renewal collections, auto-debit registration, and eKYC assistance.',
    Channel: 'Voice BOTS',
  },
  {
    Industry: 'Manufacturing',
    Account: 'Automobile & Accessories',
    Use_Case: 'AI, IVR-deflection and Omni-channel Reporting',
    Stat: 'Cost: Minimized',
    Description:
      'Delivering 24/7 human-like services through Voice BOTS and Conversational AI to reduce inbound load, increase CSAT, and minimize agent head count.',
    Channel: "Conv AI, Voice Bot's",
  },
  {
    Industry: 'Manufacturing',
    Account: 'Battery & Accessories',
    Use_Case: 'Customer and Dealer Battery Services and Management',
    Stat: 'Interactions: 12-16M/mo',
    Description:
      'Comprehensive Conversational AI and Voice Bot solution on WhatsApp for doorstep service, warranty claims, and order tracking, supporting Hindi and Hinglish.',
    Channel: "Conv. AI and Voice Bot's",
  },
  {
    Industry: 'Logistics & Transportation',
    Account: '[Generic Indian Logistics Company]',
    Use_Case: 'AI-powered Voice (IVR) and Chat Automation',
    Stat: 'Response Speed: < 8 seconds',
    Description:
      'Automated customer interactions using chatbots (WhatsApp) and voice IVR for scheduling, slot booking, and track status, reducing voice calls by 20%.',
    Channel: 'Voice IVR/Call Automation',
  },
  {
    Industry: 'Global Citizen Services',
    Account: 'BLS International',
    Use_Case: 'Automating Quality Audit and Customer Service',
    Stat: 'Efficiency: Streamlined',
    Description:
      'AI-Powered Unified Platform integrating voice, chat, and email for multilingual citizen service support, achieving smart deflection and cost savings.',
    Channel: 'Automated Citizen Services',
  },
  {
    Industry: 'Financial Services',
    Account: 'One Insure (Health Insurance)',
    Use_Case: 'AI-powered voice agent for customer care automation',
    Stat: 'Purchase Time: < 2 min',
    Description:
      'AI Voice Agent (EVA) handles end-to-end transactions from inquiry to policy purchase, including personalized recommendations and instant payment processing via WhatsApp.',
    Channel: 'AI Voice Agent',
  },
  {
    Industry: 'Telecommunications',
    Account: 'Telco in South East Asia',
    Use_Case: 'AI-powered customer support for enhanced satisfaction',
    Stat: 'Cost Reduction: 22%',
    Description:
      'AI Voice Agent handles routine customer queries, improving resolution time by 30% and increasing add-on service sales by 12%.',
    Channel: 'Voice Call, Self-Care Mobile App',
  },
  {
    Industry: 'Telecommunications',
    Account: 'Telco in Latin America',
    Use_Case: 'AI-driven customer support and sales agent',
    Stat: 'Cost Decrease: 38%',
    Description:
      'Omnichannel AI solution across WhatsApp, voice, and app, achieving 88% First Call Resolution and 8% revenue uplift through plan upsells.',
    Channel: 'WhatsApp Business, Voice Call',
  },
];

async function seedUseCases() {
  try {
    const supabase = getSupabaseAdmin();

    // Check if table is empty
    const { data: existing, error: checkError } = await supabase.from('use_cases').select('id').limit(1);

    if (checkError) {
      console.error('Error checking existing data:', checkError);
      throw checkError;
    }

    if (existing && existing.length > 0) {
      console.log('Use cases already exist. Skipping seed.');
      return;
    }

    console.log('Seeding use case data...');

    // Insert all use cases
    const { data, error } = await supabase.from('use_cases').insert(RAW_USE_CASE_DATA).select();

    if (error) {
      console.error('Error seeding data:', error);
      throw error;
    }

    console.log(`Successfully seeded ${data?.length || 0} use cases.`);
  } catch (error) {
    console.error('Seed failed:', error);
    process.exit(1);
  }
}

// Run if called directly
if (require.main === module) {
  seedUseCases()
    .then(() => {
      console.log('Seed completed successfully.');
      process.exit(0);
    })
    .catch((error) => {
      console.error('Seed failed:', error);
      process.exit(1);
    });
}

export default seedUseCases;


