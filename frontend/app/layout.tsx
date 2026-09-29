import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Land Record Digitization — Dashboard",
  description:
    "AI-powered multimodal land record digitization & validation system — prototype dashboard",
  icons: {
    icon: "/emblem-of-india.svg",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#f2f5f9] text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
