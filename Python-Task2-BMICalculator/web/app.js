"use strict";

const form = document.querySelector("#bmi-form");
const ageField = document.querySelector("#age");
const weightField = document.querySelector("#weight");
const weightUnit = document.querySelector("#weight-unit");
const heightUnit = document.querySelector("#height-unit");
const heightCentimetres = document.querySelector("#height-cm");
const heightFeet = document.querySelector("#height-ft");
const heightInches = document.querySelector("#height-in");
const metricHeight = document.querySelector(".height-cm");
const imperialHeight = document.querySelector(".height-imperial");
const formError = document.querySelector("#form-error");
const calculateButton = document.querySelector("#calculate-button");
const resultSection = document.querySelector("#results");
const resultCard = document.querySelector("#result-card");
const resultKicker = document.querySelector("#result-kicker");
const bmiValue = document.querySelector("#bmi-value");
const bmiCategory = document.querySelector("#bmi-category");
const bmiInterpretation = document.querySelector("#bmi-interpretation");
const stageAdvice = document.querySelector("#stage-advice");
const stageAdviceTitle = document.querySelector("#stage-advice-title");
const stageAdviceCopy = document.querySelector("#stage-advice-copy");
const resultMeter = document.querySelector("#result-meter");
const meterTrack = document.querySelector("#meter-track");
const teenNote = document.querySelector("#teen-note");
const teenGuidance = document.querySelector("#teen-guidance");
const liveAnnouncement = document.querySelector("#live-announcement");
const menuToggle = document.querySelector(".menu-toggle");
const navLinks = document.querySelector("#primary-menu");

document.querySelector("#current-year").textContent = new Date().getFullYear();

function syncHeightUnits(clearValues = false) {
  const usesFeet = heightUnit.value === "ft";
  metricHeight.hidden = usesFeet;
  imperialHeight.hidden = !usesFeet;
  heightCentimetres.required = !usesFeet;
  heightFeet.required = usesFeet;
  heightInches.required = usesFeet;

  if (clearValues) {
    heightCentimetres.value = "";
    heightFeet.value = "";
    heightInches.value = "";
  }
}

function clearResult() {
  resultSection.hidden = true;
  resultCard.removeAttribute("data-category");
  resultCard.removeAttribute("data-age-band");
  formError.textContent = "";
  liveAnnouncement.textContent = "";
}

function showValidationError(message, field) {
  formError.textContent = message;
  if (field) {
    field.focus();
  }
}

function rejectInput(message, field) {
  const error = new Error(message);
  error.field = field;
  throw error;
}

function readFormValues() {
  const age = Number(ageField.value);
  const enteredWeight = Number(weightField.value);

  if (!ageField.value || !Number.isInteger(age) || age < 1 || age > 120) {
    rejectInput("Please enter an age from 1 to 120 in whole years.", ageField);
  }
  if (!weightField.value || !Number.isFinite(enteredWeight) || enteredWeight <= 0) {
    rejectInput("Please enter a weight greater than zero.", weightField);
  }

  let heightMetres;
  if (heightUnit.value === "cm") {
    const centimetres = Number(heightCentimetres.value);
    if (!heightCentimetres.value || !Number.isFinite(centimetres) || centimetres <= 0) {
      rejectInput("Please enter a height greater than zero.", heightCentimetres);
    }
    heightMetres = centimetres / 100;
  } else {
    const feet = Number(heightFeet.value);
    const inches = Number(heightInches.value || "0");
    if (
      !heightFeet.value ||
      !Number.isFinite(feet) ||
      !Number.isFinite(inches) ||
      feet < 0 ||
      inches < 0 ||
      inches >= 12 ||
      feet * 12 + inches <= 0
    ) {
      rejectInput(
        "Enter feet and inches greater than zero; inches must be less than 12.",
        heightFeet,
      );
    }
    heightMetres = (feet * 12 + inches) * 0.0254;
  }

  const weightKg = weightUnit.value === "lbs"
    ? enteredWeight / 2.2046226218
    : enteredWeight;

  return { age, weight_kg: weightKg, height_m: heightMetres };
}

function renderResult(result) {
  const isAdult = result.is_adult;
  resultSection.hidden = false;
  resultCard.dataset.ageBand = isAdult ? "adult" : "under-20";
  resultCard.style.setProperty("--marker-position", `${Math.max(0, Math.min(100, (result.bmi - 15) / 25 * 100))}%`);
  resultKicker.textContent = isAdult ? "ADULT SCREENING RANGE" : "BMI VALUE — NOT CLASSIFIED";
  bmiValue.textContent = result.bmi.toFixed(2);
  bmiCategory.textContent = isAdult ? result.category : "Age-specific interpretation needed";
  bmiInterpretation.textContent = result.interpretation;
  stageAdvice.hidden = !isAdult;
  resultMeter.hidden = !isAdult;
  teenNote.hidden = isAdult;
  teenGuidance.textContent = isAdult ? "" : result.interpretation;

  if (isAdult) {
    resultCard.dataset.category = result.category;
    stageAdvice.dataset.category = result.category;
    stageAdviceTitle.textContent = result.guidance_title;
    stageAdviceCopy.textContent = result.stage_guidance;
    meterTrack.setAttribute(
      "aria-label",
      `BMI ${result.bmi.toFixed(2)} shown on adult screening ranges; ${result.category}`,
    );
  } else {
    resultCard.removeAttribute("data-category");
    stageAdvice.removeAttribute("data-category");
    stageAdviceTitle.textContent = "";
    stageAdviceCopy.textContent = "";
    meterTrack.removeAttribute("aria-label");
  }

  liveAnnouncement.textContent = isAdult
    ? `Your BMI is ${result.bmi.toFixed(2)}, in the ${result.category} adult screening range.`
    : `Your BMI value is ${result.bmi.toFixed(2)}. Adult categories do not apply under age 20.`;
  resultSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function calculate(event) {
  event.preventDefault();
  clearResult();

  let payload;
  try {
    payload = readFormValues();
  } catch (error) {
    showValidationError(error.message, error.field);
    return;
  }

  calculateButton.disabled = true;
  calculateButton.classList.add("is-loading");
  calculateButton.setAttribute("aria-busy", "true");
  calculateButton.setAttribute("aria-label", "Calculating BMI");
  liveAnnouncement.textContent = "Calculating BMI.";
  formError.textContent = "";

  try {
    const [response] = await Promise.all([
      fetch("/api/calculate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
      new Promise((resolve) => window.setTimeout(resolve, 400)),
    ]);
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.error || "We could not calculate BMI. Please check your details.");
    }
    renderResult(result);
  } catch (error) {
    formError.textContent = error instanceof TypeError
      ? "We couldn't reach the calculator. Please check your connection and try again."
      : error.message;
  } finally {
    calculateButton.disabled = false;
    calculateButton.classList.remove("is-loading");
    calculateButton.removeAttribute("aria-busy");
    calculateButton.removeAttribute("aria-label");
  }
}

function resetCalculator() {
  window.requestAnimationFrame(() => {
    syncHeightUnits();
    clearResult();
    formError.textContent = "";
  });
}

form.addEventListener("submit", calculate);
form.addEventListener("reset", resetCalculator);
form.addEventListener("input", clearResult);
form.addEventListener("change", clearResult);
heightUnit.addEventListener("change", () => {
  syncHeightUnits(true);
  clearResult();
});
menuToggle.addEventListener("click", () => {
  const isOpen = menuToggle.getAttribute("aria-expanded") === "true";
  menuToggle.setAttribute("aria-expanded", String(!isOpen));
  menuToggle.setAttribute("aria-label", isOpen ? "Open navigation menu" : "Close navigation menu");
  navLinks.classList.toggle("is-open", !isOpen);
});
navLinks.addEventListener("click", (event) => {
  if (event.target.closest("a")) {
    menuToggle.setAttribute("aria-expanded", "false");
    menuToggle.setAttribute("aria-label", "Open navigation menu");
    navLinks.classList.remove("is-open");
  }
});

syncHeightUnits();
