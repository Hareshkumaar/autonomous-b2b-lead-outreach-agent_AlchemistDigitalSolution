import type { Metadata } from 'next';
import { Bricolage_Grotesque } from 'next/font/google';
import './globals.css';

const bricolage = Bricolage_Grotesque({
  subsets: ['latin'],
  weight: ['500', '700', '800'],
  variable: '--font-bricolage',
});

export const metadata: Metadata = {
  title: 'Lead Copilot | Autonomous B2B Research & Outreach Agent',
  description: 'LangGraph + Gemini AI B2B lead research, ICP qualification, and HITL outreach studio.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={bricolage.variable}>
      <body className="min-h-screen bg-bg text-textc font-sans antialiased selection:bg-accent/20">
        {children}
      </body>
    </html>
  );
}
