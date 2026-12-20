import {
  createSoilSample,
  deleteSoilSample,
  getSoilSampleById as fetchSoilSampleById,
  getSoilSamples,
} from "./api";

const ACTIVE_SAMPLE_KEY = "smart_soil_active_sample_id";

function formatDate(value) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? null
    : new Intl.DateTimeFormat("en-GB").format(date);
}

function formatTime(value) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? null
    : new Intl.DateTimeFormat("en-LK", {
        hour: "2-digit",
        minute: "2-digit",
      }).format(date);
}

function normalizeSample(sample) {
  const sensorData = sample.sensorData || {};
  return {
    ...sample,
    ...sensorData,
    date: sample.date || formatDate(sample.timestamp),
    time: sample.time || formatTime(sample.timestamp),
    fertility: sample.fertilityStatus ?? null,
    nutrientStatus: sample.nutrientStatus || {},
  };
}

export async function getAllSamples() {
  const response = await getSoilSamples();
  return response.data.map(normalizeSample);
}

export async function getSampleById(sampleId) {
  const response = await fetchSoilSampleById(sampleId);
  return normalizeSample(response.data);
}

export async function getActiveSample(samples) {
  const records = samples || await getAllSamples();
  const activeId = localStorage.getItem(ACTIVE_SAMPLE_KEY);
  return records.find(
    sample => sample.sampleId.toLowerCase() === activeId?.toLowerCase(),
  ) || records[0] || null;
}

export function setActiveSample(sampleId) {
  localStorage.setItem(ACTIVE_SAMPLE_KEY, sampleId);
  window.dispatchEvent(
    new CustomEvent("soil_sample_changed", { detail: { sampleId } }),
  );
}

export async function saveSample(sample) {
  const response = await createSoilSample(sample);
  const saved = normalizeSample(response.data);
  setActiveSample(saved.sampleId);
  window.dispatchEvent(
    new CustomEvent("soil_data_updated", { detail: { sample: saved } }),
  );
  return saved;
}

export async function deleteSample(sampleId) {
  await deleteSoilSample(sampleId);
  if (localStorage.getItem(ACTIVE_SAMPLE_KEY)?.toLowerCase() === sampleId.toLowerCase()) {
    localStorage.removeItem(ACTIVE_SAMPLE_KEY);
  }
  window.dispatchEvent(
    new CustomEvent("soil_data_updated", { detail: { sampleId } }),
  );
}
