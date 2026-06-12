// Named pitch landmarks for click-to-calibrate, in ATHENA pitch metres:
// origin at the centre spot, x toward the right goal (as seen on a standard
// pitch map), y = +34 at the FAR touchline (top of your image), y = -34 at the
// NEAR touchline (bottom of your image). Standard 105 x 68 m pitch assumed.
//
// "Left"/"Right" mean the goals as they appear in YOUR video frame;
// "near"/"far" are relative to the camera.
export const LANDMARK_GROUPS = [
  {
    group: "Corner flags",
    items: [
      { id: "corner-ln", label: "Left goal — near corner", x: -52.5, y: -34 },
      { id: "corner-lf", label: "Left goal — far corner", x: -52.5, y: 34 },
      { id: "corner-rn", label: "Right goal — near corner", x: 52.5, y: -34 },
      { id: "corner-rf", label: "Right goal — far corner", x: 52.5, y: 34 },
    ],
  },
  {
    group: "Halfway line & centre",
    items: [
      { id: "half-near", label: "Halfway line × near touchline", x: 0, y: -34 },
      { id: "half-far", label: "Halfway line × far touchline", x: 0, y: 34 },
      { id: "centre", label: "Centre spot", x: 0, y: 0 },
      { id: "circle-near", label: "Centre circle × halfway (near)", x: 0, y: -9.15 },
      { id: "circle-far", label: "Centre circle × halfway (far)", x: 0, y: 9.15 },
    ],
  },
  {
    group: "Left penalty area",
    items: [
      { id: "lbox-fn", label: "Left box — front corner (near)", x: -36, y: -20.16 },
      { id: "lbox-ff", label: "Left box — front corner (far)", x: -36, y: 20.16 },
      { id: "lbox-gn", label: "Left box — on goal line (near)", x: -52.5, y: -20.16 },
      { id: "lbox-gf", label: "Left box — on goal line (far)", x: -52.5, y: 20.16 },
      { id: "l6-fn", label: "Left 6-yard box — front corner (near)", x: -47, y: -9.16 },
      { id: "l6-ff", label: "Left 6-yard box — front corner (far)", x: -47, y: 9.16 },
      { id: "lpen", label: "Left penalty spot", x: -41.5, y: 0 },
    ],
  },
  {
    group: "Right penalty area",
    items: [
      { id: "rbox-fn", label: "Right box — front corner (near)", x: 36, y: -20.16 },
      { id: "rbox-ff", label: "Right box — front corner (far)", x: 36, y: 20.16 },
      { id: "rbox-gn", label: "Right box — on goal line (near)", x: 52.5, y: -20.16 },
      { id: "rbox-gf", label: "Right box — on goal line (far)", x: 52.5, y: 20.16 },
      { id: "r6-fn", label: "Right 6-yard box — front corner (near)", x: 47, y: -9.16 },
      { id: "r6-ff", label: "Right 6-yard box — front corner (far)", x: 47, y: 9.16 },
      { id: "rpen", label: "Right penalty spot", x: 41.5, y: 0 },
    ],
  },
];

export const ALL_LANDMARKS = LANDMARK_GROUPS.flatMap((g) => g.items);

export function landmarkById(id) {
  return ALL_LANDMARKS.find((l) => l.id === id) || null;
}
