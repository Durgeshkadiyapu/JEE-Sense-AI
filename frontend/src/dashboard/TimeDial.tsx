import { useRef, type PointerEvent } from "react";
import { CircleHelp, Minus, Plus } from "lucide-react";

type Props = { minutes: number; change: (m: number) => void; help: () => void };
export function TimeDial({ minutes, change, help }: Props) {
  const input = useRef<HTMLInputElement>(null);
  function turn(e: PointerEvent<HTMLDivElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - r.left - r.width / 2,
      y = e.clientY - r.top - r.height / 2;
    if (Math.hypot(x, y) < r.width * 0.26) return;
    const m = ((Math.atan2(x, -y) / Math.PI) * 30 + 60) % 60;
    change(m < 2.5 ? 60 : Math.max(10, Math.round(m / 5) * 5));
  }
  return (
    <section className="dialcard">
      <div className="line">
        <h3>Time available</h3>
        <button aria-label="How time is used" onClick={help}>
          <CircleHelp />
        </button>
      </div>
      <div className="timer">
        <button
          aria-label="Subtract five minutes"
          disabled={minutes <= 10}
          onClick={() => change(minutes - 5)}
        >
          <Minus />
        </button>
        <div
          className="dial"
          onPointerDown={(e) => {
            if (!e.isPrimary || e.button !== 0) return;
            e.preventDefault();
            input.current?.focus({ preventScroll: true });
            e.currentTarget.setPointerCapture(e.pointerId);
            turn(e);
          }}
          onPointerMove={(e) => {
            if (e.currentTarget.hasPointerCapture(e.pointerId)) turn(e);
          }}
        >
          <svg viewBox="0 0 180 180" aria-hidden="true">
            <circle
              cx="90"
              cy="90"
              r="79"
              fill="none"
              stroke="#e5eadf"
              strokeWidth="11"
            />
            <circle
              cx="90"
              cy="90"
              r="79"
              fill="none"
              stroke="#14795d"
              strokeWidth="11"
              pathLength="60"
              transform="rotate(-90 90 90)"
              strokeLinecap="round"
              strokeDasharray={minutes + " 60"}
            />
            {Array.from({ length: 60 }, (_, i) => (
              <path
                key={i}
                d={"M90 23v" + (i % 5 ? 4 : 8)}
                transform={"rotate(" + i * 6 + " 90 90)"}
                stroke={i % 5 ? "#b7c7bc" : "#698775"}
                strokeWidth="1.6"
              />
            ))}
            <circle
              cx="90"
              cy="11"
              r="8"
              fill="#ffda55"
              stroke="#103d34"
              strokeWidth="3"
              transform={"rotate(" + minutes * 6 + " 90 90)"}
            />
          </svg>
          <strong>{minutes}</strong>
          <small>minutes</small>
          <input
            ref={input}
            type="range"
            min="10"
            max="60"
            step="5"
            value={minutes}
            onChange={(e) => change(+e.target.value)}
            aria-label="Study time in minutes"
            aria-valuetext={minutes + " minutes"}
          />
        </div>
        <button
          aria-label="Add five minutes"
          disabled={minutes >= 60}
          onClick={() => change(minutes + 5)}
        >
          <Plus />
        </button>
      </div>
      <div id="presets">
        {[15, 25, 40, 60].map((m) => (
          <button
            key={m}
            onClick={() => change(m)}
            aria-pressed={minutes === m}
          >
            {m} min
          </button>
        ))}
      </div>
    </section>
  );
}
