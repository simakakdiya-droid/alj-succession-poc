import type { Metadata } from "next";

import Providers from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "ALJ Succession Management — AI POC",
  description: "Local proof of concept. All data is fictional.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full bg-muted/30 font-sans">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
