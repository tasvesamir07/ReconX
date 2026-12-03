import type { Metadata, Viewport } from "next";
import { Manrope, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { Providers } from "./providers";
import { MouseSpotlight } from "@/components/ui/mouse-spotlight";

const manrope = Manrope({
  subsets: ["latin"],
  variable: "--font-manrope",
  display: "swap",
  weight: ["400", "500", "600", "700"],
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
  weight: ["400", "500", "600"],
});

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_APP_URL || "https://reconx.dev"),
  title: {
    default: "ReconX — Evidence-backed security assessments",
    template: "%s · ReconX",
  },
  description:
    "ReconX is an authorization-first security assessment platform. Human-approved scope, deterministic policy enforcement, and every finding traceable to cryptographic evidence.",
  keywords: [
    "security assessment",
    "vulnerability scanning",
    "penetration testing",
    "compliance",
    "evidence-backed",
    "authorization",
  ],
  authors: [{ name: "ReconX Team" }],
  creator: "ReconX",
  publisher: "ReconX",
  robots: "index, follow",
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "any" },
      { url: "/icon.svg",    type: "image/svg+xml" },
    ],
    shortcut: "/favicon.ico",
  },
  openGraph: {
    type: "website",
    locale: "en_US",
    url: "https://reconx.dev",
    siteName: "ReconX",
    title: "ReconX — Evidence-backed security assessments",
    description:
      "ReconX is an authorization-first security assessment platform. Human-approved scope, deterministic policy enforcement, and every finding traceable to cryptographic evidence.",
    images: [
      {
        url: "/icon.svg",
        width: 512,
        height: 512,
        alt: "ReconX Security Assessment Platform",
      },
    ],
  },
  twitter: {
    card: "summary",
    title: "ReconX — Evidence-backed security assessments",
    description:
      "Authorization-first security assessment platform with cryptographic evidence.",
    images: ["/icon.svg"],
    creator: "@reconx",
  },
  verification: {
    other: {
      "google-site-verification": "your-verification-code",
    },
  },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#0B0B0C" },
    { media: "(prefers-color-scheme: light)", color: "#F8FAFC" },
  ],
  colorScheme: "dark light",
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  userScalable: true,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${manrope.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" crossOrigin="anonymous" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <script
          dangerouslySetInnerHTML={{
            __html: `(function(){try{var t=localStorage.getItem("reconx_theme");var m=t==="light"?"light":"dark";document.documentElement.classList.remove("light","dark");document.documentElement.classList.add(m);document.documentElement.style.colorScheme=m;var u="/api/v1/health";if(navigator.sendBeacon){navigator.sendBeacon(u)}else{fetch(u,{cache:"no-store"}).catch(function(){})}}catch(e){}})();`,
          }}
        />
      </head>
      <body className="min-h-screen bg-[#0B0B0C] text-white font-sans text-text antialiased relative">
        <MouseSpotlight />
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}