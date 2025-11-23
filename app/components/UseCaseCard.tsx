'use client';

import { ChevronsRight } from 'lucide-react';
import type { UseCase } from '@/lib/types';
import ClickToCallButton from './ClickToCallButton';

interface UseCaseCardProps {
  useCase: UseCase;
}

export default function UseCaseCard({ useCase }: UseCaseCardProps) {
  const { Industry, Account, Use_Case, Stat, Description } = useCase;

  // Assign color based on the industry
  let colorClass;
  switch (Industry) {
    case "Govt./PSU's":
      colorClass = 'bg-slate-700';
      break;
    case 'Financial Services':
      colorClass = 'bg-indigo-600';
      break;
    case 'Manufacturing':
      colorClass = 'bg-teal-600';
      break;
    case 'Telecommunications':
      colorClass = 'bg-purple-600';
      break;
    case 'Global Citizen Services':
      colorClass = 'bg-sky-600';
      break;
    default:
      colorClass = 'bg-gray-700';
  }

  return (
    <div
      className={`${colorClass} p-6 rounded-xl shadow-lg h-full flex flex-col justify-between hover:scale-[1.03] transition duration-300`}
    >
      <div>
        <span className="inline-block bg-white/20 text-white text-xs font-semibold px-3 py-1 rounded-full mb-2 uppercase tracking-wider">
          {Industry}
        </span>
        <h4 className="text-lg font-medium text-white/80 mb-1">{Account}</h4>
        <h3 className="text-2xl font-bold text-white mb-3">{Use_Case}</h3>

        <p className="text-3xl font-extrabold text-yellow-300 mb-4">{Stat}</p>
        <p className="text-indigo-100 text-sm">{Description.substring(0, 150)}...</p>
      </div>
      <div className="mt-4">
        <a
          href={`tel:${(process.env.NEXT_PUBLIC_PHONE_NUMBER as string) || '+919873154007'}`}
          className="text-sm text-white/80 hover:text-white font-medium flex items-center"
          aria-label="Click to call for detailed case study"
        >
          Request Detailed Case Study <ChevronsRight className="w-4 h-4 ml-1" />
        </a>
      </div>
    </div>
  );
}

