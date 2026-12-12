import type { Metadata, Viewport } from "next";
import "@fontsource-variable/anek-latin/wdth.css";
import "@fontsource-variable/anek-devanagari/wdth.css";
import "@fontsource-variable/anek-kannada/wdth.css";
import "@fontsource-variable/anek-telugu/wdth.css";
import "@fontsource/noto-sans-devanagari/400.css";
import "./globals.css";
import Nav from "@/components/Nav";
import { LangProvider } from "@/lib/i18n";

export const metadata: Metadata = {
  title: "Roko: every scam app tells you to call someone. Roko makes the call.",
  description: "A voice AI for India that phones the right real number for you: your bank's fraud desk when money is gone, the company a doubtful message claims to be from, your employer, your family. In Hindi, Marathi, Kannada, Telugu or English, only after you say yes.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#15203a" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <LangProvider>
          <Nav />
          {children}
        </LangProvider>
      </body>
    </html>
  );
}
