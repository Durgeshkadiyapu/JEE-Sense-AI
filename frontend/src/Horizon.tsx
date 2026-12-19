import { memo } from "react";

function ridge(points: number[], seed: number) {
  let path = "M0 " + points[0];
  function line(x: number, y: number, u: number, v: number) {
    if (u - x < 2) {
      path += "L" + u.toFixed(1) + " " + v.toFixed(1);
      return;
    }
    seed = (seed * 16807) % 2147483647;
    const m = (x + u) / 2,
      n = (y + v) / 2 + (seed / 2147483647 - 0.5) * Math.pow(u - x, 0.7) * 0.91;
    line(x, y, m, n);
    line(m, n, u, v);
  }
  const w = 720 / (points.length - 1);
  for (let i = 1; i < points.length; i++)
    line((i - 1) * w, points[i - 1], i * w, points[i]);
  return path + " V280H0Z";
}
const ranges = [
  ridge(
    [
      251, 224, 212, 183, 163, 180, 149, 135, 154, 143, 99, 122, 96, 130, 107,
      124, 85,
    ],
    9,
  ),
  ridge(
    [
      270, 251, 230, 210, 194, 162, 180, 150, 170, 159, 175, 154, 122, 145, 161,
      132, 123,
    ],
    181,
  ),
  ridge(
    [
      270, 263, 237, 235, 205, 212, 194, 171, 194, 183, 209, 179, 165, 170, 192,
      154, 122,
    ],
    352,
  ),
  ridge(
    [
      275, 272, 265, 251, 241, 220, 228, 205, 215, 228, 202, 194, 181, 165, 153,
      170, 160,
    ],
    414,
  ),
  ridge(
    [
      275, 269, 264, 259, 255, 247, 235, 230, 249, 241, 234, 209, 197, 167, 167,
      178, 152,
    ],
    55,
  ),
];
export const Horizon = memo(function Horizon() {
  return (
    <svg
      className="horizon"
      viewBox="0 0 720 260"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="dusk" x2="0" y2="1">
          <stop stopColor="#ffab70" />
          <stop offset=".64" stopColor="#ffd591" />
          <stop offset="1" stopColor="#ff9555" />
        </linearGradient>
        <linearGradient id="mist">
          <stop stopColor="#fff0d9" />
          <stop offset=".13" stopColor="#fff0d9" stopOpacity=".93" />
          <stop offset=".45" stopColor="#fff0d9" stopOpacity="0" />
        </linearGradient>
        <pattern id="dots" width="5" height="5" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r=".72" fill="#602215" opacity=".38" />
        </pattern>
        <path
          id="tree"
          d="M0 0l-2 10 1-1-3 8 2-1-3 8 3-1-4 8H6l-4-8 3 1-3-8 2 1-3-8 1 1z"
        />
        <filter id="grain">
          <feTurbulence
            baseFrequency=".62"
            numOctaves="3"
            stitchTiles="stitch"
          />
        </filter>
      </defs>
      <path fill="url(#dusk)" d="M0 0h720v260H0z" />
      <g className="stars">
        {Array.from({ length: 68 }, (_, i) => (
          <circle
            key={i}
            cx={150 + ((i * 79) % 563)}
            cy={4 + ((i * 67) % 119)}
            r={0.6 + (i % 4) * 0.35}
            fill="white"
          />
        ))}
      </g>
      <g className="sunrise">
        <circle cx="414" cy="119" r="79" fill="#fff2c6" />
        <path
          d="M353 103Q390 108 447 107L530 109H315Z M305 118L415 121H315Z"
          fill="#ffcd8e"
          opacity=".85"
        />
      </g>
      <g fill="none" stroke="#fff8df" opacity=".78">
        <circle cx="414" cy="119" r="94" strokeDasharray="2 5" />
        <path d="M414 0V201M170 119H720" opacity=".56" strokeDasharray="3 6" />
        <path
          d="M191 222Q344 -77 673 53"
          strokeDasharray="6 6"
          className="trajectory"
        />
      </g>
      <g fill="#fffbea">
        {[
          [248, 71],
          [557, 53],
          [667, 86],
          [315, 25],
          [510, 98],
        ].map(([x, y]) => (
          <path
            key={x}
            transform={"translate(" + x + " " + y + ")"}
            d="M0 -7Q0 0 6 0Q0 0 0 7Q0 0 -6 0Q0 0 0 -7"
          />
        ))}
      </g>
      <circle className="comet" cx="0" cy="0" r="4" fill="#fff" />
      <g fill="#52312c" className="birds">
        {[
          [308, 77],
          [324, 69],
          [336, 83],
          [298, 93],
        ].map(([x, y], i) => (
          <path
            key={x}
            transform={
              "translate(" + x + " " + y + ") scale(" + (1 - i * 0.13) + ")"
            }
            d="M-8 -3Q-2 -3 0 0Q2 -5 10 -5Q4 -4 0 3Q-3 -1 -8 -3"
          />
        ))}
      </g>
      {ranges.map((d, i) => (
        <g key={i}>
          <path
            d={d}
            fill={["#fc994e", "#ee6637", "#c4432b", "#8e3026", "#282328"][i]}
          />
          <path d={d} fill="url(#dots)" />
        </g>
      ))}
      <g fill="#282328">
        {Array.from({ length: 85 }, (_, i) => {
          const x = 461 + ((i * 23.723) % 266);
          const y =
            x < 581
              ? 231 - (x - 461) * 0.46
              : x < 638
                ? 171
                : 182 - (x - 638) * 0.21;
          const h = (0.2 + ((i * 7) % 19) / 24) * (x > 658 ? 1.6 : 0.78);
          return (
            <use
              key={i}
              href="#tree"
              transform={
                "translate(" + x + " " + (y + 4 - h * 30) + ") scale(" + h + ")"
              }
            />
          );
        })}
      </g>
      <g className="balloons">
        {[
          [534, 52, 1],
          [610, 90, 0.58],
        ].map(([x, y, k]) => (
          <g
            key={x}
            transform={"translate(" + x + " " + y + ") scale(" + k + ")"}
          >
            <path
              d="M-6 17Q-24 -1 -19 -14C-13 -33 13 -33 19 -14Q24 -1 6 17Z"
              fill="#522c2f"
            />
            <path d="M-4 17Q-20 -13 0 -28Q20 -13 4 17Z" fill="#ffcc85" />
            <path
              d="M0 -28Q-6 -3 -1 17H1Q6 -3 0 -28 M-5 20H5V26H-5Z"
              fill="#522c2f"
            />
          </g>
        ))}
      </g>
      <g className="observatory" transform="translate(581 143)" fill="#27232a">
        <path d="M-44 33V-5H37V33Z M-50 -7H43V-2H-50Z M-37 -9A34 34 0 0 1 31 -9Z" />
        <path d="M-35 -9A33 33 0 0 1 -4 -42Q-25 -35 -25 -9Z" fill="#f78a41" />
        <path d="M-1 -43Q-14 -34 -12 -9H-19Q-19 -34 -5 -43Z" fill="#93402e" />
        <path d="M-38 -7H37 M-44 15H35" stroke="#df703c" strokeWidth="1.5" />
        <path d="M-40 -25L-65 -46L-59 -54L-27 -37Z M-69 -45L-59 -58L-55 -55L-65 -42Z" />
        <path d="M-53 -49l17 12" stroke="#ffa65c" strokeWidth="2" />
        <path
          d="M-39 0H-24V12H-39Z M-19 0H-11V12H-19Z M-6 0H2V12H-6Z M7 0H15V12H7Z"
          fill="#ffa253"
        />
        <path d="M34 31V9H66V37H30 M35 7H69V11H35Z M50 6V-25H52V6" />
        <circle cx="51" cy="-25" r="2.5" fill="#fff4c9" />
      </g>
      <g className="beacon" transform="translate(580 166)" fill="#282328">
        <path d="M-17 0L-8 -56H8L17 0Z M-11 -70H11V-53H-11Z M-16 -72L0 -85L16 -72Z M-14 -51H14V-48H-14Z" />
        <path fill="#ffda8f" d="M-8 -67H8V-56H-8Z M-10 -39H10L12 -26H-12Z" />
        <path fill="#fff6c5" opacity=".45" d="M-8 -66L-123 -99V-50L-8 -58Z" />
      </g>
      <path
        d="M0 0h720v260H0z"
        filter="url(#grain)"
        opacity=".13"
        style={{ mixBlendMode: "multiply" }}
      />
      <path fill="url(#mist)" d="M0 0h720v260H0z" />
    </svg>
  );
});
