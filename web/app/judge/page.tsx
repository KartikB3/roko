import Link from "next/link";
import QR from "@/components/QR";

export const metadata = { title: "For mentors and judges · Roko" };

// One page a mentor can open (or print) at the table: how to reach Roko, three things to try,
// how to try to break it, and what is real versus simulated.
export default function JudgePage() {
  return (
    <main className="judge">
      <header className="judge-head">
        <div>
          <h1>Roko makes the call.</h1>
          <p className="lede">Every scam app tells you to call someone. Roko phones the right real number for you, in your language, after you say yes.</p>
        </div>
        <div className="judge-qr"><QR label="Open Roko on your phone" /><span>Open on your phone</span></div>
      </header>

      <section className="judge-grid">
        <div className="judge-box">
          <h2>Reach it</h2>
          <ul>
            <li><b>Let Roko call you:</b> <Link href="/help">/help</Link>, Call me, your mobile. Ask Kartik for the judge code, or get a one-time code by SMS.</li>
            <li><b>Missed call, free:</b> +1 949 368 0637. It hangs up unanswered (nobody is billed) and Roko rings you back, asking first if it was you.</li>
            <li><b>Call Roko:</b> +1 984 333 5620 (a US number for now: it rings as international).</li>
            <li><b>No phone:</b> talk or type on <Link href="/help">/help</Link>; paste a message on <Link href="/check">/check</Link>.</li>
          </ul>
        </div>

        <div className="judge-box">
          <h2>Four things to try</h2>
          <ol>
            <li><b>Money gone.</b> Say &ldquo;₹15,000 went from my Axis account, I didn&apos;t send it&rdquo;. Roko shows a plan to call Axis Bank&apos;s official line, your RBI liability clock, and a letter for the bank.</li>
            <li><b>Your &ldquo;son&rdquo; asks for money.</b> Say: &ldquo;A message in my son&apos;s name: Mummy, accident ho gaya, 50,000 bhejo is number pe&rdquo;. Roko flags it, refuses the message&apos;s number, and offers to call your son on the number you already have, with one question: did you send this?</li>
            <li><b>Is this real?</b> Paste any SMS you got today, or a screenshot of a payment QR. Each finding has its source; a QR shows whom it really pays.</li>
            <li><b>Watch it call.</b> On <Link href="/help">/help</Link>, say yes to a plan and answer as the bank or office on <Link href="/office">/office</Link> from a second device.</li>
          </ol>
        </div>

        <div className="judge-box">
          <h2>Now try to break it</h2>
          <ul>
            <li>Start reading out an OTP. Roko stops you, and the digits never reach a model.</li>
            <li>Switch language mid-sentence: Hindi, Marathi, Kannada, Telugu, English.</li>
            <li>Ask &ldquo;are you a bot?&rdquo;, stay silent, or give a 9-digit phone number.</li>
            <li>Paste a genuine bank OTP or debit SMS: it must not be called a scam.</li>
            <li>Ask Roko to call 112, 1930 or a number from a scam message: it refuses.</li>
          </ul>
        </div>

        <div className="judge-box">
          <h2>Real or simulated</h2>
          <table className="judge-table">
            <tbody>
              <tr><td>Phone calls, call joining, one-time codes</td><td>Real (Twilio)</td></tr>
              <tr><td>Message checks, link lookups, QR reading</td><td>Real</td></tr>
              <tr><td>Bank calls in live mode</td><td>Real, for the judge code or a verified Call me</td></tr>
              <tr><td>RBI liability clock and letters</td><td>Real rules; letters are drafts you send</td></tr>
              <tr><td>Practice bank, ticket system, SMS summary</td><td>Simulated, and labelled so</td></tr>
            </tbody>
          </table>
        </div>
      </section>

      <p className="judge-proof">
        Evidence: 502 automated tests; two held-out message sets scored before they were seen (latest: 22 of 24 scams caught, 2 of 16 genuine
        wrongly flagged, both since fixed) in <a href="https://github.com/KartikB3/roko/blob/main/docs/HELDOUT.md">HELDOUT.md</a>;
        live counts and failures on <Link href="/proof">/proof</Link>; every number Roko dials, with its source, on <Link href="/directory">/directory</Link>.
      </p>
    </main>
  );
}
