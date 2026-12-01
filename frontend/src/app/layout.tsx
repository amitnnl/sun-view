import type { Metadata } from "next";
import { AppProviders } from "@/components/providers";
import "./globals.css";

export const metadata: Metadata = {
  title: process.env.NEXT_PUBLIC_APP_NAME ?? "Hotel Sun Plaza • Narnaul | ERP & Direct Booking",
  description:
    "Hotel Sun Plaza Narnaul (hotelsunplaza.in) — Direct Booking Website, Hotel PMS, Restaurant POS, KDS, Billing & Inventory ERP",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="font-sans">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
