export const steps = [
  [
    "Preparation stage",
    "Where are you in your JEE journey?",
    "Choose your stage to see sample questions.",
    [
      ["Class 11", "I’m building my foundations", "book"],
      ["Class 12", "I’m balancing boards and JEE", "cap"],
      ["Drop year", "I’m preparing for another attempt", "repeat"],
    ],
  ],
  [
    "Subject focus",
    "What would you like to practice?",
    "Choose one subject or try a little of each.",
    [
      ["Physics", "", "physics"],
      ["Chemistry", "", "chem"],
      ["Mathematics", "", "math"],
      ["Balanced mix", "All three subjects", "mix"],
    ],
  ],
  [
    "Session length",
    "How much time do you have?",
    "You can change your daily goal later in Settings.",
    [
      ["10 minutes", "4 questions"],
      ["20 minutes", "8 questions"],
      ["30 minutes", "12 questions"],
      ["45 minutes", "18 questions"],
    ],
  ],
] as const;
export const topics = [
  ["Motion in a Straight Line", "Atomic Structure", "Sets"],
  ["Current Electricity", "Electrochemistry", "Matrices"],
  ["Rotational Motion", "Chemical Bonding", "Definite Integrals"],
  ["Units and Measurements", "Mole Concept", "Quadratics"],
];
export const samples = [
  [
    [
      "A car starts from rest with a constant acceleration of 3 m/s². How far does it travel in 4 seconds?",
      "24 m. The area under the velocity–time graph is ½ × 4 × 12.",
    ],
    [
      "How many orbitals are there in the third shell of an atom?",
      "9 orbitals. A shell with principal quantum number n contains n² orbitals.",
    ],
    [
      "If A contains 8 elements, B contains 6 and they share 3, how many are in their union?",
      "11 elements. Subtract the overlap once, giving 8 + 6 − 3.",
    ],
  ],
  [
    [
      "Two resistors, 6 Ω and 3 Ω, are connected in parallel across 12 V. Find the total current.",
      "6 A. The branch currents are 12/6 = 2 A and 12/3 = 4 A. Add them.",
    ],
    [
      "How many moles of copper form when 1 mole of electrons reduces Cu²⁺ ions to copper metal?",
      "0.5 mol. Each Cu²⁺ ion needs two electrons, so 1 mole of electrons deposits half a mole of copper.",
    ],
    [
      "A matrix has rows (2, 1) and (3, 4). What is its determinant?",
      "5. Multiply the diagonal entries and subtract the other diagonal product, giving 2 × 4 − 1 × 3.",
    ],
  ],
  [
    [
      "A solid disc and a thin ring have equal mass and radius. Which has the larger moment of inertia about its central axis perpendicular to its plane?",
      "The ring. Its moment of inertia is MR², twice the value ½MR² for the disc.",
    ],
    [
      "Why is NH₃ trigonal pyramidal?",
      "Nitrogen has three bonding pairs and one lone pair. The three bonds form a pyramid around the central nitrogen.",
    ],
    [
      "What is the integral of x² from 1 to 3?",
      "26/3. Evaluate x³/3 at the limits and subtract, giving (27 − 1)/3.",
    ],
  ],
  [
    [
      "A length is measured as 0.04050 m. How many significant figures does it have?",
      "Four. The leading zeros only locate the decimal point. The zero between 4 and 5 and the final zero both count.",
    ],
    [
      "How many molecules are there in 9 g of water? Use 18 g/mol as its molar mass.",
      "About 3.01 × 10²³ molecules. Divide 9 by 18 to obtain half a mole, then multiply by Avogadro’s constant.",
    ],
    [
      "What is the sum of the roots of x² − 7x + 10 = 0?",
      "7. The sum is −b/a, so it equals −(−7)/1.",
    ],
  ],
];
