import type { Recipe } from "./api";

// Authored teaching example. Never used in the processing path.
const moments = [
  [
    "Gajar ko mota kaddukas karna.",
    "Grate the carrots on the coarse side of a grater.",
    "Look for distinct strands, not a wet paste.",
  ],
  [
    "Bas thoda sa ghee, itna.",
    "Warm a little ghee in a wide pan over medium heat. Add the carrots and stir.",
    "Tilt the pan. A thin film should coat the base without pooling.",
  ],
  [
    "Rang gehra ho jaaye, tab doodh daalna.",
    "Sauté until the carrots soften, then pour in the milk.",
    "The orange turns deeper and the strands bend easily. There should be no puddle of carrot juice.",
  ],
  [
    "Doodh sookh jaaye, phir cheeni.",
    "Simmer, stirring often. When the milk has reduced, mix in the sugar.",
    "Drag the spoon across the base. The trail stays open for a moment.",
  ],
  [
    "Ab elaichi aur badam. Ho gaya!",
    "Stir until the extra liquid evaporates. Turn off the heat, add crushed cardamom and finish with almonds.",
    "The halwa glistens and pulls away from the sides in soft clumps.",
  ],
];
export const sample: Recipe = {
  id: "example",
  method: "sample",
  title: "Gajar ka Halwa",
  cook: "Dadi",
  revision: 1,
  state: "ready",
  phase: "",
  updated: 0,
  error: null,
  frames: 0,
  duration: 0,
  ingredients: [
    ["Carrots", "500 g"],
    ["Ghee", "A thin coating"],
    ["Whole milk", "2 cups"],
    ["Sugar", "¼ cup"],
    ["Cardamom", "3 pods"],
    ["Almonds", "A few, sliced"],
  ].map(([name, amount]) => ({ name, amount })),
  transcript: [],
  sources: moments.map(([quote], i) => ({
    quote,
    start: 0,
    end: 0,
    matched: false,
    caption: "",
    suggested: 0,
    flags:
      i === 1
        ? [
            "“Thoda sa” means a little. The tilt of the pan tells you when to stop.",
          ]
        : [],
  })),
  steps: moments.map(([, instruction, cue], source) => ({
    instruction,
    cue,
    source,
    moment: 0,
    checked: true,
  })),
};
