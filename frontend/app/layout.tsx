import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PCOS·AI — explainable PCOS risk screening",
  description: "Calibrated PCOS risk, driver domains, Rotterdam proxy and a cited report. Research decision support, not a diagnosis.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
