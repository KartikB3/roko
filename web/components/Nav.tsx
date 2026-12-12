"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/check", label: "Is this real?" },
  { href: "/help", label: "Try it" },
  { href: "/shield", label: "Shield" },
  { href: "/office", label: "Office side" },
  { href: "/directory", label: "Checked numbers" },
  { href: "/watch", label: "Watch a call" },
  { href: "/proof", label: "Proof" },
];

export default function Nav() {
  const path = usePathname();
  return (
    <header className="nav">
      <Link href="/" className="brand" aria-label="Roko, home">
        <span className="mark" aria-hidden="true">R</span>
        <span className="brand-name">Roko</span>
      </Link>
      <nav aria-label="Main">
        {LINKS.map((l) => (
          <Link key={l.href} href={l.href} aria-current={path === l.href ? "page" : undefined}>{l.label}</Link>
        ))}
      </nav>
    </header>
  );
}
