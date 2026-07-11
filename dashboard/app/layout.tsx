import type { Metadata } from "next";

import { AuthBar } from "@/components/AuthBar";

import "./globals.css";

export const metadata: Metadata = {
  title: "Renaiss Collector Console",
  description: "Collector campaign operations dashboard for Renaiss Pack Bot"
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <AuthBar />
        {children}
      </body>
    </html>
  );
}
