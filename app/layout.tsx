import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'The AI Company - Enterprise AI & Automation Consulting',
  description: 'The AI Company delivers scalable, consulting-led solutions, powered by our proprietary GenAI Agentic Platform, for profound business transformation and digital trust.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@100..900&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-screen bg-gray-50 font-sans antialiased text-gray-800">
        {children}
      </body>
    </html>
  );
}

