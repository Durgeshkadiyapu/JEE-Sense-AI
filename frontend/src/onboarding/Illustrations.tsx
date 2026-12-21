export const icons = {
  book: "M12 6Q7 3 2 5V19Q7 17 12 20Q17 17 22 19V5Q17 3 12 6V20M5 9l4 1m6 0 4-1",
  cap: "M1 9L12 4 23 9 12 14ZM5 11v6q7 5 14 0v-6m3-1v7",
  repeat: "M3 11a9 9 0 1 1 3 8M3 5v6h6M12 7v6l3 2",
  target: "M19 9a8 8 0 1 1-4-4M16 12a4 4 0 1 1-4-4M12 12l9-9m-4 4V3m0 4h4",
  time: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2",
  physics:
    "M12 11h.1M4 4C-1 9 15 25 20 20S9-1 4 4ZM20 4C25 9 9 25 4 20S15-1 20 4Z",
  chem: "M8 3h8M10 3v7L4 20q0 1 1 1h14q1 0 1-1l-6-10V3M8 14h8",
  math: "M2 12h4l3 8 5-16h8M15 12l6 6m0-6-6 6",
  mix: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  check: "M4 12l5 5L20 6",
};
export function Chalk() {
  return (
    <div className="chalk" aria-hidden="true">
      <svg
        style={{ top: "17%", left: "2%", width: "8%" }}
        viewBox="0 0 110 110"
      >
        <g transform="translate(55 55) rotate(-11)">
          <ellipse rx="50" ry="16" />
          <ellipse rx="50" ry="16" transform="rotate(60)" />
          <ellipse rx="50" ry="16" transform="rotate(120)" />
          <circle r="4" fill="currentColor" />
        </g>
      </svg>
      <i style={{ left: "2%", bottom: "25%", transform: "rotate(-15deg)" }}>
        F = ma
      </i>
      <i style={{ right: "1.4%", top: "29%", transform: "rotate(13deg)" }}>
        E = mc²
      </i>
      <b style={{ left: "6%", top: "45%" }}>✧</b>
      <b style={{ right: "5%", top: "55%" }}>✦</b>
      <svg
        style={{ bottom: "11%", right: "1%", width: "10%" }}
        viewBox="0 0 130 115"
      >
        <path d="M12 93L92 17l19 87Z M75 33l12 12 10-9M34 94q-1-12-8-13" />
      </svg>
    </div>
  );
}
export function Brand() {
  return (
    <div className="brand">
      <svg viewBox="0 0 44 44" fill="currentColor">
        <path d="M2 13Q12 14 20 22V40Q12 33 2 33ZM42 13Q32 14 24 22V40Q32 33 42 33ZM22 0Q23 9 32 10Q23 11 22 20Q21 11 12 10Q22 9 22 0" />
      </svg>
      JEE Sense <span>AI</span>
    </div>
  );
}
export function Art() {
  return (
    <svg
      className="art"
      aria-hidden="true"
      viewBox="0 0 430 290"
      stroke="#174437"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    >
      <defs>
        <pattern
          id="inked"
          width="5"
          height="5"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(32)"
        >
          <path d="M1 0V6" strokeOpacity=".43" strokeWidth="1.4" />
        </pattern>
        <path
          id="star"
          d="M0-14Q1-1 11 0Q1 1 0 14Q-1 1-11 0Q-1-1 0-14Z"
          fill="#ffda55"
          strokeWidth="2"
        />
      </defs>
      <g strokeWidth="3">
        <path d="M118 42l-8-17m20 12 1-19m175 22 9-15m-3 27 19-6M29 164l-14-6m12 17-17 3m391-15 15-8m-10 19 13 1" />
        <path
          strokeWidth="1.5"
          d="M42 272c45 13 54-18 30-14s-3 28 28 24m251-6q19 8 42-5"
          strokeDasharray="5 6"
        />
      </g>
      <use href="#star" transform="translate(45 52) scale(.8)" />
      <use href="#star" transform="translate(380 37)" />
      <use href="#star" transform="translate(37 224) scale(.65)" />
      <use href="#star" transform="translate(401 231) scale(.8)" />
      <path
        d="M53 228l-2-92q0-11 11-11h305q12 0 12 11l-3 92"
        fill="#e0a842"
        strokeWidth="2.7"
      />
    </svg>
  );
}
export function Pocket() {
  return (
    <svg
      viewBox="0 0 330 96"
      aria-hidden="true"
      preserveAspectRatio="none"
      stroke="#174437"
      strokeWidth="2.5"
      strokeLinejoin="round"
    >
      <path
        d="M2 12Q2 2 13 2H99C117 2 110 15 131 15H199C220 15 213 2 231 2H317Q328 2 328 12L323 81Q322 94 310 94H20Q8 94 7 81Z"
        fill="#ffda55"
      />
      <path
        d="M11 13H98Q111 25 132 25H198Q218 25 232 13H319L314 81Q314 85 308 85H22Q16 85 16 81Z"
        fill="none"
        strokeWidth="1.3"
        strokeDasharray="4 5"
        opacity=".66"
      />
    </svg>
  );
}
export const pictures = [
  [
    <g key="0">
      <path d="M17 85h83M26 95V14m-4 7 4-7 4 7M93 81l7 4-7 4" />
      <path d="M26 85L83 27V85Z" fill="#fffef5" />
      <path d="M26 85L83 27V85Z" fill="url(#inked)" />
      <path d="M26 85L83 27" strokeWidth="4" />
      <circle cx="83" cy="27" r="5" fill="#f8bd2c" />
      <text x="10" y="21">
        v
      </text>
      <text x="97" y="101">
        t
      </text>
    </g>,
    <g key="1">
      <g transform="rotate(-10 56 60)">
        <path
          d="M42 73C41 59 26 58 26 37a29 29 0 0 1 58 0C84 57 69 61 68 73Z"
          fill="#fffefa"
        />
        <path
          d="M59 8Q94 26 63 65L58 74h10Q70 62 80 53Q97 20 59 8"
          fill="url(#inked)"
          stroke="none"
        />
        <path d="M50 74l-7-35 8 6 5-9 5 9 8-6-8 35" />
        <path d="M43 73H68L65 90H46Z" fill="#a3d3bc" />
        <path
          d="M41 79l28-2m-26 8 25-2M50 91q6 11 11-1M11 37h8m-2-21 7 7m-9 39 8-6m69-19h10m-14-16 7-7m-6 43 9 6"
          strokeWidth="3"
        />
      </g>
    </g>,
    <g key="2">
      <ellipse
        cx="57"
        cy="51"
        rx="41"
        ry="29"
        transform="rotate(-28 57 51)"
        fill="#fff9de"
      />
      <ellipse
        cx="57"
        cy="51"
        rx="28"
        ry="19"
        transform="rotate(-28 57 51)"
        fill="url(#inked)"
      />
      <path d="M57 51V8m-5 6 5-6 5 6M57 51l30-14M22 74q28 22 69-10m-9 0h9v9" />
      <circle cx="87" cy="37" r="6" fill="#ffbe35" />
      <text x="68" y="23">
        ω
      </text>
    </g>,
    <g key="3">
      <g transform="rotate(-35 55 56)">
        <rect x="8" y="39" width="94" height="32" rx="4" fill="#fffde9" />
        <path d="M16 39v15m10-15v8m10-8v15m10-15v8m10-8v15m10-15v8m10-8v15m10-15v8m10-8v15" />
        <circle cx="18" cy="62" r="3" />
      </g>
    </g>,
  ],
  [
    <g key="0">
      <g transform="translate(56 51)">
        <ellipse rx="48" ry="17" />
        <ellipse rx="48" ry="17" transform="rotate(60)" />
        <ellipse rx="48" ry="17" transform="rotate(120)" />
        <circle r="10" fill="#ffda55" />
        <g fill="#fffeee">
          <circle cx="46" cy="5" r="5" />
          <circle cx="-29" cy="35" r="5" />
          <circle cx="-19" cy="-38" r="5" />
        </g>
      </g>
    </g>,
    <g key="1">
      <path d="M18 39l5 50H89L94 39" fill="#fffdf3" />
      <path d="M21 55q14-4 35 1t36-1l-3 34H23Z" fill="#79c6aa" />
      <path d="M36 70V15h40v55" />
      <path d="M31 33h10v45H31zm40 0h10v45H71Z" fill="#ffda55" />
      <circle cx="56" cy="15" r="11" fill="#fffdf3" />
      <path d="M52 12l4 7 4-7M51 63h8m-4-4v8" />
      <circle cx="54" cy="79" r="3" fill="#fffef8" />
    </g>,
    <g key="2">
      <path d="M56 45L19 68m37-23 37 23m-37-23v40" strokeWidth="7" />
      <circle cx="56" cy="40" r="19" fill="#ffdc61" />
      <text x="49" y="47">
        N
      </text>
      <g fill="#fffdf2">
        <circle cx="19" cy="68" r="12" />
        <circle cx="93" cy="68" r="12" />
        <circle cx="56" cy="85" r="12" />
      </g>
      <path d="M51 11h1m8 0h1" strokeWidth="5" />
    </g>,
    <g key="3">
      <path d="M42 19v30L17 87q-3 9 8 9h62q9 0 8-9L70 49V19Z" fill="#fffef7" />
      <path
        d="M37 61q9-5 19 0t19-1l15 28q1 3-3 3H24q-3 0-1-3Z"
        fill="#77c69f"
      />
      <rect x="37" y="14" width="38" height="8" rx="4" fill="#fffef7" />
      <path d="M70 43h-9m14 14h-8m15 13H72m-29-3 2-1" />
      <g fill="#ffda55">
        <circle cx="48" cy="75" r="6" />
        <circle cx="58" cy="46" r="4" />
        <circle cx="55" cy="6" r="4" />
        <circle cx="76" cy="2" r="2.5" />
      </g>
    </g>,
  ],
  [
    <g key="0">
      <circle cx="39" cy="55" r="30" fill="#fffdf1" />
      <circle cx="74" cy="55" r="30" fill="#fffdf1" />
      <path
        d="M56.5 30.6a30 30 0 0 1 0 48.8 30 30 0 0 1 0-48.8Z"
        fill="#ffca40"
      />
      <text x="17" y="23">
        A
      </text>
      <text x="80" y="23">
        B
      </text>
    </g>,
    <g key="1">
      <path d="M29 17H18v70h11m53 0h11V17H82" strokeWidth="4" />
      <g style={{ fontSize: "27px" }}>
        <text x="31" y="44">
          2
        </text>
        <text x="65" y="44">
          1
        </text>
        <text x="31" y="77">
          3
        </text>
        <text x="65" y="77">
          4
        </text>
      </g>
    </g>,
    <g key="2">
      <path d="M9 84h96M24 97V9M25 79Q50 77 71 19L90 52" fill="none" />
      <path d="M36 84V75Q54 56 71 19V84Z" fill="#fffdec" />
      <path d="M36 84V75Q54 56 71 19V84Z" fill="url(#inked)" />
      <text x="30" y="99">
        a
      </text>
      <text x="66" y="99">
        b
      </text>
    </g>,
    <g key="3">
      <path
        d="M10 70H103M33 96V8m-4 5 4-5 4 5M22 19Q56 149 93 19"
        fill="none"
      />
      <circle cx="41" cy="70" r="4" fill="#ffda55" />
      <circle cx="73" cy="70" r="4" fill="#ffda55" />
      <text x="48" y="28">
        x²
      </text>
    </g>,
  ],
];
