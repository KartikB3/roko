import Link from "next/link";

export default function Nav() {
  return (
    <header className="nav">
      <Link href="/" className="brand">
        <span className="logo">R</span> Roko
        <span className="brand-sub">calls the real office for you</span>
      </Link>
      <nav>
        <Link href="/help">Roko calls for you</Link>
        <Link href="/office">Office side</Link>
        <Link href="/directory">Checked numbers</Link>
        <Link href="/watch">Watch a call</Link>
        <Link href="/proof">Proof</Link>
        <Link href="/live">Report flow</Link>
        <Link href="/console">Console</Link>
        <a href="https://github.com/KartikB3/roko" target="_blank" rel="noreferrer">GitHub</a>
      </nav>
    </header>
  );
}
