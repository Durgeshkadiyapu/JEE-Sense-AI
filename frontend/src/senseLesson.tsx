import { useState, useEffect } from "react";
import { Play, Pause } from "lucide-react";
export const lessons = [
  {
    subject: "Physics",
    name: "Projectile motion",
    title: "Time of flight",
    question:
      "A ball is launched at 20 m/s at 30° above the horizontal. When does it return to the same height? Use g = 10 m/s² and neglect air resistance.",
    opts: ["1 s", "2 s", "3 s", "4 s"],
    answer: 1,
    why: "The ball takes 1 s to reach the top and 1 s to fall back.",
    note: "At the highest point, vertical velocity is zero. Horizontal velocity stays constant.",
    ask: "I got 1 second. Why is the answer 2 seconds?",
    lead: "Your <mark>1 second</mark> is the time to reach the highest point. The question asks when the ball comes back to its starting height.",
    end: "Gravity slows the ball on the way up and speeds it up on the way down. Both halves take the same time, so <b>1 s + 1 s = 2 s.</b>",
    hint: "Start with the vertical component. What does 20 × sin 30° give you?",
    steps:
      "① Vertical speed at launch · 20 sin 30° = 10 m/s.<br>② Time to the top · 10 ÷ 10 = 1 s.<br>③ The ball returns to its launch height, so double that time. <b>T = 2 s.</b>",
    extra: "What if it lands lower?",
    detail:
      "A lower landing point adds time to the descent. If the ground is 15 m below the launch point, solve −15 = 10t − 5t². The positive solution is <b>3 seconds</b>.",
    quiz: "Same launch angle, but double the speed to 40 m/s. How long is the flight?",
    choices: ["2 s", "4 s", "8 s"],
    key: 1,
    solution:
      "The vertical speed doubles to 20 m/s. Each half takes 2 s, so the flight lasts 4 s.",
  },
  {
    subject: "Chemistry",
    name: "Chemical bonding",
    title: "Shape of ammonia",
    question: "What is the molecular shape of NH₃ according to VSEPR theory?",
    opts: ["Linear", "Trigonal planar", "Tetrahedral", "Trigonal pyramidal"],
    answer: 3,
    why: "Nitrogen has three N–H bonds and one lone pair.",
    note: "Electron geometry counts lone pairs. Molecular shape describes atom positions.",
    ask: "Why isn’t ammonia tetrahedral?",
    lead: "The four electron regions around nitrogen are arranged tetrahedrally. But only three of them are bonds.",
    end: "The fourth region is a lone pair. Looking only at the three hydrogen atoms around nitrogen gives a <mark>trigonal pyramidal</mark> shape.",
    hint: "Count the electrons nitrogen has left after forming three single bonds.",
    steps:
      "① Nitrogen has 5 valence electrons.<br>② Three participate in N–H bonds. Two remain as one lone pair.<br>③ Four regions give tetrahedral electron geometry and <b>trigonal pyramidal molecular shape.</b>",
    extra: "Compare with water",
    detail:
      "Oxygen in H₂O has two bonding pairs and two lone pairs. Its four electron regions also have tetrahedral geometry, but its molecular shape is <b>bent</b>.",
    quiz: "Which molecule has tetrahedral molecular shape?",
    choices: ["NH₃", "H₂O", "CH₄"],
    key: 2,
    solution: "Methane has four bonds around carbon and no lone pairs.",
  },
  {
    subject: "Mathematics",
    name: "Quadratic equations",
    title: "Sum of squared roots",
    question: "If α and β are roots of x² − 5x + 6 = 0, find α² + β².",
    opts: ["25", "13", "11", "19"],
    answer: 1,
    why: "Subtract twice the product of the roots from the square of their sum.",
    note: "For ax² + bx + c = 0, the roots add to −b/a and multiply to c/a.",
    ask: "I squared the sum and got 25. What did I miss?",
    lead: "When you square a sum, you also get a <mark>cross term</mark>. Expand (α + β)² and you’ll see 2αβ.",
    end: "Subtract that extra term. Here, α² + β² = 5² − 2 × 6 = <b>13</b>.",
    hint: "Expand (α + β)². Which term appears in the expansion but not in the question?",
    steps:
      "① From the coefficients, α + β = 5 and αβ = 6.<br>② Rearrange (α + β)² = α² + 2αβ + β².<br>③ Substitute to get 25 − 12 = <b>13</b>.",
    extra: "Try factoring",
    detail:
      "Factor the polynomial as (x − 2)(x − 3). The roots are 2 and 3, so their squares add to 4 + 9 = <b>13</b>.",
    quiz: "For roots of x² − 7x + 10 = 0, what is α² + β²?",
    choices: ["29", "39", "49"],
    key: 0,
    solution: "The sum is 7 and product is 10. So 7² − 2 × 10 = 29.",
  },
];
export function Rich({ value }: { value: string }) {
  return (
    <>
      {value
        .split(/(<mark>.*?<\/mark>|<b>.*?<\/b>|<br>)/g)
        .map((part, i) =>
          part.startsWith("<mark>") ? (
            <mark key={i}>{part.slice(6, -7)}</mark>
          ) : part.startsWith("<b>") ? (
            <b key={i}>{part.slice(3, -4)}</b>
          ) : part === "<br>" ? (
            <br key={i} />
          ) : (
            part
          ),
        )}
    </>
  );
}
export function Flight() {
  const [t, seek] = useState(1),
    [playing, play] = useState(false);
  useEffect(() => {
    if (!playing) return;
    const from = t === 1 || t >= 2 ? 0 : t,
      begin = performance.now();
    let frame = 0;
    function tick(now: number) {
      const v = Math.min(2, from + Math.max(0, now - begin) / 1000);
      seek(v);
      if (v === 2) play(false);
      else frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing]);
  const x = 48 + 222 * t,
    y = 135 - 102.4 * t * (2 - t);
  const path =
    "M48 135Q" + (48 + 111 * t) + " " + (135 - 102.4 * t) + " " + x + " " + y;
  return (
    <div className="board">
      <div className="between">
        Time of flight
        <span id="phase">
          {t === 0
            ? "Launch"
            : t < 1
              ? "Rising"
              : t === 1
                ? "Highest point"
                : t < 2
                  ? "Falling"
                  : "Back on the ground"}
        </span>
      </div>
      <svg
        className="graph"
        viewBox="0 0 540 178"
        role="img"
        aria-label="The ball rises for one second, reaches five metres and descends for one more second."
      >
        <defs>
          <pattern
            id="hatch"
            width="9"
            height="9"
            patternUnits="userSpaceOnUse"
          >
            <path d="M0 9L9 0" stroke="#86a99b" />
          </pattern>
        </defs>
        <path d="M27 136H513v9H27Z" fill="url(#hatch)" />
        <path d="M25 136H515" stroke="#b1d4c5" strokeWidth="2" />
        <path
          d="M48 135Q270 -121 492 135"
          fill="none"
          stroke="#fffbea"
          strokeWidth="2.5"
          strokeDasharray="7 6"
          transform="translate(0 27) scale(1 .8)"
        />
        <path d="M270 34V136" stroke="#92b4a5" strokeDasharray="5 5" />
        <path
          id="trail"
          d={path}
          stroke="#ffda55"
          strokeWidth="3"
          fill="none"
        />
        <g stroke="#ffde6a" fill="none" strokeLinecap="round" strokeWidth="2.6">
          <path d="M87 70l20-18-10 1m10-1-1 10M433 52l20 18-1-10m1 10-10-1" />
        </g>
        <g textAnchor="middle" fontSize="18" fontWeight="600" fill="#fffbe9">
          <text x="150" y="35">
            1 s up
          </text>
          <text x="390" y="35">
            1 s down
          </text>
          <text x="48" y="166">
            0 s
          </text>
          <text x="270" y="166">
            1 s
          </text>
          <text x="492" y="166">
            2 s
          </text>
        </g>
        <g fill="#fffdf4">
          <circle cx="48" cy="135" r="5" />
          <circle cx="492" cy="135" r="5" />
        </g>
        <g id="ball" transform={"translate(" + x + " " + y + ")"}>
          <circle r="19" fill="#ffda55" opacity=".15" />
          <circle r="11" fill="#ffda55" stroke="#fef5b6" strokeWidth="1.6" />
          <path
            d="M-6 -2q1-5 6-5"
            stroke="white"
            strokeWidth="3"
            fill="none"
            strokeLinecap="round"
          />
        </g>
      </svg>
      <div className="row">
        <button
          aria-label={playing ? "Pause trajectory" : "Play trajectory"}
          onClick={() => play(!playing)}
        >
          {playing ? <Pause /> : <Play />}
        </button>
        <input
          type="range"
          aria-label="Time in seconds"
          min="0"
          max="2"
          step=".01"
          value={t}
          onChange={(e) => {
            play(false);
            seek(+e.target.value);
          }}
        />
        <output>{t.toFixed(2)} s</output>
      </div>
    </div>
  );
}
