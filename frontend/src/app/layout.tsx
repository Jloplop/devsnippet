import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { Providers } from "./providers";
import { Toaster } from "sonner";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "DevSnippet - Collaborative Code Snippet Manager",
    template: "%s | DevSnippet",
  },
  description: "Manage, share, and collaborate on code snippets with semantic search and real-time editing.",
  keywords: ["code snippets", "developer tools", "collaboration", "semantic search", "code sharing"],
  authors: [{ name: "DevSnippet Team" }],
  creator: "DevSnippet",
  publisher: "DevSnippet",
  robots: "index, follow",
  openGraph: {
    type: "website",
    locale: "en_US",
    url: "https://devsnippet.dev",
    siteName: "DevSnippet",
    title: "DevSnippet - Collaborative Code Snippet Manager",
    description: "Manage, share, and collaborate on code snippets with semantic search and real-time editing.",
    images: [
      {
        url: "/og-image.png",
        width: 1200,
        height: 630,
        alt: "DevSnippet",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "DevSnippet",
    description: "Collaborative code snippet manager with semantic search",
    images: ["/og-image.png"],
  },
  verification: {
    google: "google-site-verification-code",
  },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "white" },
    { media: "(prefers-color-scheme: dark)", color: "#0f172a" },
  ],
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
      </head>
      <body
        className={`${inter.variable} ${jetbrainsMono.variable} font-sans antialiased`}
      >
        <Providers>
          {children}
          <Toaster
            position="bottom-right"
            toastOptions={{
              className: "bg-card border-border",
              style: { boxShadow: "0 10px 40px rgba(0,0,0,0.1)" },
            }}
          />
        </Providers>
      </body>
    </html>
  );
}