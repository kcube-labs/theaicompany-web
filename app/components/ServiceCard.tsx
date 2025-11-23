'use client';

import { LucideIcon, ChevronsRight } from 'lucide-react';
import ClickToCallButton from './ClickToCallButton';

interface ServiceCardProps {
  icon: LucideIcon;
  title: string;
  description: string;
  ctaText: string;
  hash?: string;
}

export default function ServiceCard({ icon: Icon, title, description, ctaText, hash }: ServiceCardProps) {
  return (
    <div className="bg-white p-8 rounded-xl shadow-xl hover:shadow-2xl transition transform hover:scale-[1.01] border-t-4 border-indigo-600">
      <Icon className="w-8 h-8 text-indigo-600 mb-4" />
      <h3 className="text-2xl font-bold mb-3 text-gray-900">{title}</h3>
      <p className="text-gray-600 mb-6">{description}</p>
      <div className="flex flex-col space-y-2">
        {hash && (
          <a href={hash} className="text-indigo-600 font-semibold flex items-center hover:text-indigo-800 transition">
            {ctaText} <ChevronsRight className="w-4 h-4 ml-1" />
          </a>
        )}
        <ClickToCallButton variant="secondary" className="mt-2">
          <span>Call Us</span>
        </ClickToCallButton>
      </div>
    </div>
  );
}


