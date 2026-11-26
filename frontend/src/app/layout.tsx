import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PaperCheck Local — Privacy-First Academic Writing Review",
  description:
    "100% local pre-submission writing check for students and researchers.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
