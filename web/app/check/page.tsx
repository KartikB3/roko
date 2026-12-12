import CheckCard from "@/components/CheckCard";

export const metadata = { title: "Is this real? · Roko" };

export default function CheckPage() {
  return (
    <main className="check-page">
      <h1>Is this message real?</h1>
      <p className="lede">
        Paste it, read it out, or add a screenshot. Roko checks it against India&apos;s own rules, tells you why, and
        offers to ask the real office.
      </p>
      <CheckCard />
    </main>
  );
}
