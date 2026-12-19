// sampleDeck.js: a fixed set of 24 flashcards for trying FlashQuiz without a PDF,
// and for testing study and quiz features on known cards in later milestones.
//
// All the text was written for this project (it is not copied from any source).
// Each card quotes a sentence from the sample "pages" below, so the same
// validator that checks generated cards can check these too.
//
// Three cards are unsuitable for quizzes, because no other card can supply believable
// wrong answers for them. Two are the only cards in their category ("law" and
// "comparison"), and one is the only "used for" question. They stay in the study
// deck. The other 21 cards become quiz questions (see questionBank.js).

export const sampleDeckTitle = "FlashQuiz sample deck: engineering basics";

// Ids of the cards that questionBank.js leaves out of quizzes (checked by the tests).
export const sampleCardsUnsuitableForQuiz = ["sample-5", "sample-18", "sample-22"];

// [id, category, term, question, answer, page, source sentence]
const cardData = [
  // Page 1: materials and mechanics
  ["sample-1", "definition", "stress", "What is stress?", "The internal force acting per unit area of a material.", 1,
    "Stress is the internal force acting per unit area of a material."],
  ["sample-2", "definition", "strain", "What is strain?", "The ratio of the change in length to the original length.", 1,
    "Strain is the ratio of the change in length to the original length."],
  ["sample-3", "definition", "Young's modulus", "What is Young's modulus?",
    "The ratio of stress to strain within the linear elastic region of a material.", 1,
    "Young's modulus is the ratio of stress to strain within the linear elastic region of a material."],
  ["sample-4", "definition", "ductility", "What is ductility?",
    "The ability of a material to undergo large plastic deformation before fracture.", 1,
    "Ductility is the ability of a material to undergo large plastic deformation before fracture."],
  ["sample-5", "law", "Hooke's law", "What does Hooke's law state?",
    "The extension of a spring is proportional to the applied force, up to the limit of proportionality.", 1,
    "Hooke's law states that the extension of a spring is proportional to the applied force, up to the limit of proportionality."],
  ["sample-6", "numerical fact", "density of water", "What is the density of water?", "Approximately 1000 kg/m³ at 4 °C.", 1,
    "The density of water is approximately 1000 kg/m³ at 4 °C."],
  ["sample-7", "numerical fact", "acceleration due to gravity at the Earth's surface",
    "What is the acceleration due to gravity at the Earth's surface?", "Approximately 9.81 m/s².", 1,
    "The acceleration due to gravity at the Earth's surface is approximately 9.81 m/s²."],
  ["sample-8", "fact", "force", "What is the SI unit of force?", "The newton.", 1, "The SI unit of force is the newton."],
  ["sample-9", "fact", "pressure", "What is the SI unit of pressure?", "The pascal.", 1, "The SI unit of pressure is the pascal."],

  // Page 2: electricity
  ["sample-10", "acronym", "AC", "What does AC stand for?", "Alternating current.", 2, "AC stands for alternating current."],
  ["sample-11", "acronym", "DC", "What does DC stand for?", "Direct current.", 2, "DC stands for direct current."],
  ["sample-12", "acronym", "LED", "What does LED stand for?", "Light-emitting diode.", 2, "LED stands for light-emitting diode."],
  ["sample-13", "acronym", "PCB", "What does PCB stand for?", "Printed circuit board.", 2, "PCB stands for printed circuit board."],
  ["sample-14", "definition", "electric current", "What is electric current?", "The rate of flow of electric charge.", 2,
    "Electric current is the rate of flow of electric charge."],
  ["sample-15", "definition", "capacitor", "What is a capacitor?", "A component that stores energy in an electric field.", 2,
    "A capacitor is a component that stores energy in an electric field."],
  ["sample-16", "fact", "electrical resistance", "What is the SI unit of electrical resistance?", "The ohm.", 2,
    "The SI unit of electrical resistance is the ohm."],
  ["sample-17", "numerical fact", "mains voltage in Australia", "What is the mains voltage in Australia?", "230 V.", 2,
    "The mains voltage in Australia is 230 V."],
  ["sample-18", "comparison", "inductor and resistor", "How does an inductor differ from a resistor?",
    "An inductor stores energy in a magnetic field.", 2,
    "Unlike a resistor, an inductor stores energy in a magnetic field."],

  // Page 3: computing and energy
  ["sample-19", "acronym", "RAM", "What does RAM stand for?", "Random Access Memory.", 3, "RAM stands for Random Access Memory."],
  ["sample-20", "definition", "kinetic energy", "What is kinetic energy?", "The energy possessed by a moving object.", 3,
    "Kinetic energy is the energy possessed by a moving object."],
  ["sample-21", "definition", "efficiency", "What is efficiency?", "The ratio of useful energy output to total energy input.", 3,
    "Efficiency is the ratio of useful energy output to total energy input."],
  ["sample-22", "fact", "multimeter", "What is a multimeter used for?", "To measure voltage, current and resistance.", 3,
    "A multimeter is used to measure voltage, current and resistance."],
  ["sample-23", "numerical fact", "speed of sound in dry air at 20 °C", "What is the speed of sound in dry air at 20 °C?",
    "About 343 m/s.", 3, "The speed of sound in dry air at 20 °C is about 343 m/s."],
  ["sample-24", "fact", "power", "What is power measured in?", "Watts.", 3, "Power is measured in watts."],
];

const pageHeadings = ["Materials and mechanics", "Electricity", "Computing and energy"];

// The sample "document": three pages, each a heading followed by its sentences.
export const sampleDocument = {
  title: sampleDeckTitle,
  fileName: "Sample deck",
  pageCount: pageHeadings.length,
  isSample: true,
  pages: pageHeadings.map((heading, index) => ({
    pageNumber: index + 1,
    text: [
      heading,
      cardData
        .filter((card) => card[5] === index + 1)
        .map((card) => card[6])
        .join(" "),
    ].join("\n"),
  })),
};

// The cards, in the same shape as generated ones. Each call returns fresh copies,
// so changing one deck in memory can never change the sample itself.
export function createSampleFlashcards() {
  return cardData.map(([id, category, term, question, answer, page, sourceText]) => ({
    id,
    category,
    term,
    question,
    answer,
    sourceText,
    startPage: page,
    endPage: page,
    qualityScore: 100,
    qualityNotes: ["Written by hand for the sample deck"],
  }));
}
