import type { Metadata, Viewport } from "next";
import "@fontsource-variable/anek-latin/wdth.css";
import "@fontsource-variable/anek-devanagari/wdth.css";
import "@fontsource/noto-sans-devanagari/400.css";
import "./globals.css";
import Nav from "@/components/Nav";

export const metadata: Metadata = {
  title: "Roko · Not sure it's real? Roko calls the real office for you.",
  description: "A voice AI that checks a doubtful message with the real office, chases money you are owed, and calls family when you are threatened: in Hindi, Marathi, Kannada, Telugu or English, only after you say yes.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#15203a" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Nav />
        {children}
      </body>
    </html>
  );
}
