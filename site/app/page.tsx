import Hero from "@/components/Hero";
import ReplayProvider from "@/components/ReplayProvider";
import Results from "@/components/Results";
import Senses from "@/components/Senses";

const STEPS = [
  ["Build the market", "Done", "Order book, background crowd, eight fixed trading styles and rule-based predators."],
  ["Teach the predators", "Done", "They earn a profit from even slices, which rule-based ones could not, yet add under half a basis point to its cost."],
  ["Teach the whale", "Done", "It found patience by itself, starting from even slices and scored on cost alone."],
  ["Let them respond to each other", "One round", "Predators trained again on the learned whale and still found nothing to earn from it."],
  ["Make the market notice waiting orders", "Next", "Other traders should react to a large resting order. Then patience has a price, and learning has more to find."],
];

export default function Page() {
  return <ReplayProvider>
    <Hero />
    <main>
      <Results />
      <Senses />
      <section className="band next" id="next"><div className="in lead">
        <div>
          <h2>What happened, and what comes next.</h2>
          <p>Both sides learned by trial and error on simulated days: predators from their own profit, the whale from its trading cost. Neither was rewarded for hunting or for hiding.</p>
          <p>The predators&rsquo; first attempt failed. They lost so much at the start that they learned never to trade. They were restarted from the rule-based predators&rsquo; idea, before any test was run.</p>
        </div>
        <ol>{STEPS.map(([title, state, text], i) => <li key={title}>
          <h3>{title}</h3><span className={i === STEPS.length - 1 ? "now" : ""}>{state}</span><p>{text}</p>
        </li>)}</ol>
      </div></section>
    </main>
    <footer><div className="in">
      <span>Every price and trade shown is a recorded run of the simulator. No real market data.</span>
      <span>A research demo, not trading advice.</span>
    </div></footer>
  </ReplayProvider>;
}
