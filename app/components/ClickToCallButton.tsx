'use client';

import { Phone } from 'lucide-react';

interface ClickToCallButtonProps {
  phoneNumber?: string;
  className?: string;
  variant?: 'primary' | 'secondary' | 'floating' | 'link';
  children?: React.ReactNode;
}

export default function ClickToCallButton({
  phoneNumber,
  className = '',
  variant = 'primary',
  children,
}: ClickToCallButtonProps) {
  // NEXT_PUBLIC_ variables are available in client components
  const phone = phoneNumber || (process.env.NEXT_PUBLIC_PHONE_NUMBER as string) || '+919873154007';
  const telLink = `tel:${phone}`;

  const baseClasses = 'inline-flex items-center space-x-2 transition';
  
  const variantClasses = {
    primary: 'px-8 py-3 bg-green-500 text-white text-lg font-semibold rounded-xl shadow-lg hover:bg-green-600 transform hover:scale-[1.02]',
    secondary: 'px-6 py-3 border border-green-500 text-green-600 text-base font-medium rounded-xl hover:bg-green-50',
    floating: 'fixed bottom-4 right-4 z-50 p-4 bg-green-500 text-white rounded-full shadow-2xl hover:bg-green-600 transition transform hover:scale-105',
    link: 'text-green-600 hover:text-green-700 font-semibold underline',
  };

  return (
    <a
      href={telLink}
      className={`${baseClasses} ${variantClasses[variant]} ${className}`}
      aria-label={`Click to call ${phone}`}
    >
      <Phone className="w-5 h-5" />
      {children || <span>Click to Call</span>}
    </a>
  );
}

