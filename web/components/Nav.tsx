"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Lang, LANGS, useLang } from "@/lib/i18n";

export default function Nav() {
  const path = usePathname();
  const { d, lang, setLang } = useLang();
  const links = [
    { href: "/check", label: d.nav.check },
    { href: "/help", label: d.nav.help },
    { href: "/shield", label: d.nav.shield },
    { href: "/office", label: d.nav.office },
    { href: "/directory", label: d.nav.numbers },
    { href: "/watch", label: d.nav.watch },
    { href: "/proof", label: d.nav.proof },
    { href: "/how", label: d.nav.how },
    { href: "/judge", label: d.nav.judge },
  ];
  return (
    <header className="nav">
      <Link href="/" className="brand" aria-label="Roko, home">
        <span className="mark" aria-hidden="true">R</span>
        <span className="brand-name">Roko</span>
      </Link>
      <nav aria-label="Main">
        {links.map((l) => (
          <Link key={l.href} href={l.href} aria-current={path === l.href ? "page" : undefined}>{l.label}</Link>
        ))}
      </nav>
      <label className="langpick">
        <span className="sr-only">{d.nav.lang}</span>
        <select value={lang} onChange={(e) => setLang(e.target.value as Lang)} aria-label={d.nav.lang}>
          {LANGS.map((l) => <option key={l.code} value={l.code} lang={l.code}>{l.name}</option>)}
        </select>
      </label>
    </header>
  );
}
