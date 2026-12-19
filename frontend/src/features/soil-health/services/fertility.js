
// Prototype reference thresholds.
// Must be validated using agricultural references.

export const SOIL_THRESHOLDS = {
  nitrogen: {
    min: 80,
    max: 120,
    weight: 0.30,
    unit: "mg/kg",
    name: "Nitrogen",
  },
  phosphorus: {
    min: 30,
    max: 45,
    weight: 0.25,
    unit: "mg/kg",
    name: "Phosphorus",
  },
  potassium: {
    min: 60,
    max: 80,
    weight: 0.25,
    unit: "mg/kg",
    name: "Potassium",
  },
  ph: {
    min: 5.5,
    max: 6.5,
    weight: 0.20,
    unit: "pH",
    name: "Soil pH",
  },
};

function analyzeParameter(key, value) {
  const reference = SOIL_THRESHOLDS[key];

  let status;
  let score;

  if (value < reference.min) {
    status = key === "ph" ? "Too Acidic" : "Low";

    score = key === "ph"
      ? 100 - (reference.min - value) * 25
      : (value / reference.min) * 100;

  } else if (value > reference.max) {
    status = key === "ph" ? "Too Alkaline" : "Excess";

    score = key === "ph"
      ? 100 - (value - reference.max) * 25
      : (reference.max / value) * 100;

  } else {
    status = "Suitable";
    score = 100;
  }

  score = Math.round(
    Math.max(0, Math.min(100, score))
  );

  return {
    parameter: key,
    name: reference.name,
    value,
    unit: reference.unit,
    minimum: reference.min,
    maximum: reference.max,
    status,
    score,
    weight: reference.weight,
  };
}

export function assessFertility({
  nitrogen,
  phosphorus,
  potassium,
  ph,
}) {
  const rawValues = {
    nitrogen,
    phosphorus,
    potassium,
    ph,
  };

  const invalid = Object.values(rawValues).some(
    (value) =>
      value === null ||
      value === undefined ||
      typeof value === "boolean" ||
      String(value).trim() === "" ||
      !Number.isFinite(Number(value)) ||
      Number(value) < 0
  );

  if (invalid || Number(ph) > 14) {
    return {
      level: "Unknown",
      score: null,
      nutrientAnalysis: [],
      deficiencies: [],
      excesses: [],
      limitingParameters: [],
      message: "Invalid or missing sensor readings.",
    };
  }

  const nutrientAnalysis = Object.entries(
    rawValues
  ).map(([key, value]) =>
    analyzeParameter(key, Number(value))
  );

  const score = Math.round(
    nutrientAnalysis.reduce(
      (total, item) =>
        total + item.score * item.weight,
      0
    )
  );

  let level;

  if (score < 50) {
    level = "Low";
  } else if (score < 75) {
    level = "Medium";
  } else {
    level = "High";
  }

  const deficiencies = nutrientAnalysis
    .filter((item) => item.status === "Low")
    .map((item) => item.name);

  const excesses = nutrientAnalysis
    .filter((item) => item.status === "Excess")
    .map((item) => item.name);

  const limitingParameters = nutrientAnalysis
    .filter((item) => item.status !== "Suitable")
    .sort((a, b) => a.score - b.score)
    .map((item) => item.name);

  return {
    level,
    score,
    nutrientAnalysis,
    deficiencies,
    excesses,
    limitingParameters,
    message:
      limitingParameters.length === 0
        ? "All measured parameters are within the prototype reference ranges."
        : "Potential limiting parameters identified.",
  };
}
