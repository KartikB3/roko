import Link from "next/link";
import CallJourney from "@/components/CallJourney";

export const metadata = { title: "How Roko makes the call · Roko" };

export default function HowPage() {
  return (
    <main className="how">
      <header className="how-head">
        <h1>One call, start to finish.</h1>
        <p className="lede">What happens between &ldquo;my money is gone&rdquo; and a person at the bank who already knows why you&apos;re calling. Scroll.</p>
      </header>
      <CallJourney />
      <footer className="how-foot">
        <p>Every number on this page is from a real run: the Axis Bank line, the RBI 3-working-day rule, the plan Roko reads out.</p>
        <Link className="btn primary" href="/help">Let Roko call you</Link>
      </footer>
    </main>
  );
}
