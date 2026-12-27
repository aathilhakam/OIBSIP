const form = document.querySelector("#generator-form");
const passwordOutput = document.querySelector("#password");
const copyButton = document.querySelector("#copy");
const message = document.querySelector("#message");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  message.textContent = "Generating…";
  message.classList.remove("error");

  const data = new FormData(form);
  const payload = {
    length: Number(data.get("length")),
    use_uppercase: form.elements.use_uppercase.checked,
    use_lowercase: form.elements.use_lowercase.checked,
    use_numbers: form.elements.use_numbers.checked,
    use_symbols: form.elements.use_symbols.checked,
    exclude_ambiguous: form.elements.exclude_ambiguous.checked,
  };

  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Could not generate password.");
    passwordOutput.value = result.password;
    copyButton.disabled = false;
    message.textContent = "Password generated.";
  } catch (error) {
    message.textContent = error.message;
    message.classList.add("error");
  }
});

copyButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(passwordOutput.value);
    message.textContent = "Copied to clipboard.";
    message.classList.remove("error");
  } catch {
    message.textContent = "Clipboard access is unavailable in this browser.";
    message.classList.add("error");
  }
});
