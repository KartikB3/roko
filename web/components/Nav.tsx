import Link from "next/link";

export default function Nav() {
  return (
    <header className="nav">
      <Link href="/" className="brand">
        <span className="logo">R</span> Roko
        <span className="brand-sub">AI first responder for 1930</span>
      </Link>
      <nav>
        <Link href="/watch">Watch a call</Link>
        <Link href="/live">Try it live</Link>
        <Link href="/console">Officer console</Link>
        <a href="https://github.com/KartikB3/roko" target="_blank" rel="noreferrer">GitHub</a>
      </nav>
    </header>
  );
}
