const statusText = document.querySelector("#status-text");
const micButton = document.querySelector("#mic-button");
const micCaption = document.querySelector("#mic-caption");
const permissionNote = document.querySelector("#permission-note");
const conversationHistory = document.querySelector("#conversation-history");
const speakReplyButton = document.querySelector("#speak-reply");
const actions = document.querySelector("#actions");
const commandForm = document.querySelector("#command-form");
const commandInput = document.querySelector("#command-input");
const clearButton = document.querySelector("#clear-conversation");
const checkAiButton = document.querySelector("#check-ai");
const healthStatus = document.querySelector("#health-status");
const reminderPanel = document.querySelector("#reminders-panel");
const reminderList = document.querySelector("#reminder-list");
const emailReview = document.querySelector("#email-review");
const emailStatus = document.querySelector("#email-status");
const speechSynthesisAvailable = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

let recognition = null;
let listening = false;
let reminderTimers = new Map();
let audioContext = null;
let latestResponse = "";

function unlockAudio() {
  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextClass) return;
  try {
    if (!audioContext) audioContext = new AudioContextClass();
    if (audioContext.state === "suspended") audioContext.resume();
  } catch {
    // Spoken reminders and their visible display remain available.
  }
}

function setStatus(text, isListening = false) {
  statusText.textContent = text;
  document.body.classList.toggle("is-listening", isListening);
  micButton.setAttribute("aria-pressed", String(isListening));
  if (recognition) micButton.setAttribute("aria-label", isListening ? "Stop listening" : "Start listening");
  micCaption.textContent = isListening ? "Listening… tap to stop" : "Tap the microphone to speak";
}

function speak(text) {
  if (!speechSynthesisAvailable || !text) return false;
  const utterance = new SpeechSynthesisUtterance(String(text));
  utterance.lang = navigator.language || "en-US";
  utterance.rate = 1;
  utterance.onstart = () => setStatus("Speaking reply");
  utterance.onend = () => {
    if (statusText.textContent === "Speaking reply") setStatus("Ready");
  };
  utterance.onerror = (event) => {
    if (event.error !== "canceled" && event.error !== "interrupted") {
      permissionNote.textContent = "The browser could not play the spoken reply. Press Play answer aloud, or check your sound output.";
      setStatus("Reply shown as text");
    }
  };
  window.speechSynthesis.cancel();
  window.speechSynthesis.resume();
  window.speechSynthesis.speak(utterance);
  return true;
}

function addLink(parent, label, url) {
  const link = document.createElement("a");
  link.href = url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = label;
  parent.append(link);
}

function renderActions(items = []) {
  actions.replaceChildren();
  for (const item of items) {
    const card = document.createElement("div");
    card.className = "action-card";
    if (item.type === "search" && typeof item.url === "string") {
      card.append(document.createTextNode(`Search prepared for “${item.query}”. `));
      addLink(card, "Open search results", item.url);
    } else if (item.type === "reminder") {
      card.textContent = `Reminder set: ${item.text} · ${new Date(item.due_at).toLocaleString()}`;
      scheduleReminder(item);
      showPendingReminder(item);
    } else if (item.type === "news") {
      const heading = document.createElement("strong");
      heading.textContent = `Latest headlines for “${item.query}”`;
      card.append(heading);
      const list = document.createElement("ul");
      for (const article of item.articles || []) {
        const row = document.createElement("li");
        addLink(row, article.title, article.url);
        const details = document.createElement("span");
        details.textContent = ` — ${article.source}${article.date ? ` · indexed ${article.date}` : ""}`;
        row.append(details);
        list.append(row);
      }
      if (!item.articles?.length) {
        const empty = document.createElement("p");
        empty.textContent = "No recent matching headlines were returned.";
        card.append(empty);
      }
      card.append(list);
    } else if (item.type === "weather" && !item.error) {
      card.textContent = `${item.city}, ${item.country}: ${item.temperature_c}°C, ${item.condition}. Updated ${item.updated}.`;
    } else if (item.type === "email_draft") {
      card.textContent = `Email draft prepared for ${item.to}. Review it below before sending.`;
    } else if (item.type === "custom") {
      card.textContent = item.message || "Custom command completed.";
    } else if (item.type === "source" && typeof item.url === "string") {
      card.append(document.createTextNode("Source: "));
      addLink(card, item.title || item.url, item.url);
    }
    if (card.textContent || card.childNodes.length) actions.append(card);
  }
}

function renderConversation(messages = []) {
  conversationHistory.replaceChildren();
  const visibleMessages = messages.filter(
    (message) =>
      (message.role === "user" || message.role === "assistant") &&
      typeof message.content === "string",
  );
  if (!visibleMessages.length) {
    const empty = document.createElement("li");
    empty.className = "conversation-empty";
    empty.textContent = "Your conversation will appear here.";
    conversationHistory.append(empty);
    return;
  }

  for (const message of visibleMessages) {
    const item = document.createElement("li");
    item.className = `conversation-message ${message.role}-message`;
    const role = document.createElement("span");
    role.className = "message-role";
    role.textContent = message.role === "user" ? "You" : "Assistant";
    const content = document.createElement("p");
    content.className = "message-content";
    content.textContent = message.content;
    item.append(role, content);
    conversationHistory.append(item);
  }
  conversationHistory.scrollTop = conversationHistory.scrollHeight;
}

async function submitCommand(command) {
  const cleaned = command.trim();
  if (!cleaned) {
    permissionNote.textContent = "Type a command or use the microphone first.";
    commandInput.focus();
    return;
  }

  permissionNote.textContent = "";
  setStatus("Thinking…");
  try {
    const result = await fetch("/api/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command: cleaned }),
    });
    const data = await result.json();
    if (!result.ok) {
      const details = [data.category, data.http_status ? `HTTP ${data.http_status}` : null, data.request_id ? `request ${data.request_id}` : null]
        .filter(Boolean)
        .join(" · ");
      throw new Error(`${data.error || "The command could not be processed."}${details ? ` (${details})` : ""}`);
    }
    latestResponse = data.response;
    renderConversation(data.history);
    renderActions(data.actions || []);
    speakReplyButton.hidden = !speechSynthesisAvailable;
    if (speechSynthesisAvailable) {
      const started = speak(latestResponse);
      if (!started) setStatus("Reply shown as text");
    } else {
      setStatus("Reply shown as text");
    }
    await refreshState();
  } catch (error) {
    permissionNote.textContent = error.message || "Something went wrong. Please try again.";
    setStatus("Assistant unavailable");
  }
}

async function loadConversation() {
  try {
    const result = await fetch("/api/conversation");
    if (!result.ok) throw new Error("Conversation history could not be loaded.");
    const data = await result.json();
    renderConversation(data.messages);
  } catch {
    permissionNote.textContent = "Could not load conversation history. Reload the page to try again.";
  }
}

function formatReminder(item) {
  return `${item.text} — ${new Date(item.due_at).toLocaleString()}`;
}

function showReminder(item, alarm = true) {
  const row = document.getElementById(`reminder-${item.id}`) || document.createElement("li");
  row.id = `reminder-${item.id}`;
  row.textContent = `Reminder: ${item.text}`;
  row.setAttribute("role", "status");
  if (!row.isConnected) reminderList.prepend(row);
  reminderPanel.hidden = false;
  if (alarm) {
    speak(`Reminder: ${item.text}`);
    playAlarm();
  }
}

function showPendingReminder(item) {
  const row = document.getElementById(`reminder-${item.id}`) || document.createElement("li");
  row.id = `reminder-${item.id}`;
  row.textContent = item.notified
    ? `Reminder: ${item.text}`
    : `Scheduled: ${formatReminder(item)}`;
  if (!row.isConnected) reminderList.append(row);
  reminderPanel.hidden = false;
}

function playAlarm() {
  try {
    if (!audioContext) return;
    const context = audioContext;
    [0, 0.22, 0.44].forEach((offset) => {
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      oscillator.frequency.value = 740;
      gain.gain.setValueAtTime(0.0001, context.currentTime + offset);
      gain.gain.exponentialRampToValueAtTime(0.12, context.currentTime + offset + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, context.currentTime + offset + 0.16);
      oscillator.connect(gain);
      gain.connect(context.destination);
      oscillator.start(context.currentTime + offset);
      oscillator.stop(context.currentTime + offset + 0.18);
    });
  } catch {
    // Speech and the visible reminder remain available if browser audio is blocked.
  }
}

function scheduleReminder(item) {
  if (!item.id || reminderTimers.has(item.id)) return;
  const delay = Math.max(0, Number(item.due_timestamp) * 1000 - Date.now());
  const timer = window.setTimeout(() => claimDueReminders(), Math.min(delay, 2147483647));
  reminderTimers.set(item.id, timer);
}

async function claimDueReminders() {
  try {
    const result = await fetch("/api/reminders/claim", { method: "POST" });
    if (!result.ok) return;
    const data = await result.json();
    for (const item of data.reminders || []) {
      reminderTimers.delete(item.id);
      showReminder(item, true);
    }
  } catch {
    // The next poll retries if the server is temporarily unavailable.
  }
}

function showEmailDraft(draft) {
  if (!draft) {
    emailReview.hidden = true;
    return;
  }
  emailReview.hidden = false;
  document.querySelector("#email-to").textContent = draft.to;
  document.querySelector("#email-subject").textContent = draft.subject;
  document.querySelector("#email-body").textContent = draft.body;
  emailStatus.textContent = "This message has not been sent.";
  const confirmButton = document.querySelector("#confirm-email");
  confirmButton.onclick = async () => {
    confirmButton.disabled = true;
    emailStatus.textContent = "Sending to the local test inbox…";
    try {
      const result = await fetch("/api/email/confirm", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft_id: draft.id }),
      });
      const data = await result.json();
      emailStatus.textContent = data.message || data.error || "Email could not be sent.";
      if (result.ok) await refreshState();
      else confirmButton.disabled = false;
    } catch {
      emailStatus.textContent = "Could not reach the local app. The draft is still pending.";
      confirmButton.disabled = false;
    }
  };
}

async function refreshState() {
  try {
    const result = await fetch("/api/state");
    if (!result.ok) return;
    const data = await result.json();
    const reminders = data.reminders || [];
    reminderPanel.hidden = reminders.length === 0 && reminderList.childElementCount === 0;
    for (const reminder of reminders) {
      showPendingReminder(reminder);
      if (!reminder.notified) scheduleReminder(reminder);
    }
    showEmailDraft((data.pending_emails || [])[0]);
  } catch {
    // Normal command input remains available while state refresh retries later.
  }
}

if (Recognition) {
  recognition = new Recognition();
  recognition.lang = navigator.language || "en-US";
  recognition.continuous = false;
  recognition.interimResults = false;

  recognition.onstart = () => {
    listening = true;
    permissionNote.textContent = "Your browser handles speech recognition; its speech service may process the audio. This app receives only the transcript.";
    setStatus("Listening", true);
  };

  recognition.onresult = (event) => {
    const phrase = event.results?.[0]?.[0]?.transcript || "";
    if (phrase) submitCommand(phrase);
    else permissionNote.textContent = "No speech was detected. Try again or type your command.";
  };

  recognition.onerror = (event) => {
    const messages = {
      "not-allowed": "Microphone access was blocked. Allow microphone access in your browser’s site settings, then try again.",
      "service-not-allowed": "This browser does not allow its speech service here. Try another browser or type your command.",
      "audio-capture": "No microphone was found. Connect or enable a microphone, or type your command.",
      network: "The browser speech service could not connect. Check your connection or type your command.",
      "no-speech": "No speech was detected. Try again or type your command.",
    };
    permissionNote.textContent = messages[event.error] || `Speech recognition error: ${event.error}. You can type your command instead.`;
    listening = false;
    setStatus("Microphone unavailable");
  };

  recognition.onend = () => {
    listening = false;
    if (statusText.textContent === "Listening") setStatus("Ready");
  };
} else {
  micButton.disabled = true;
  micButton.setAttribute("aria-label", "Speech recognition unavailable");
  micCaption.textContent = "Speech recognition is not available in this browser";
  permissionNote.textContent = "This browser cannot listen to speech. You can type a command below.";
}

if (!speechSynthesisAvailable) {
  permissionNote.textContent = "This browser cannot speak replies automatically. Responses will appear on screen.";
}

if (Recognition && !window.isSecureContext && location.hostname !== "localhost") {
  permissionNote.textContent = "Microphone access usually requires HTTPS. Use a secure connection or type your command.";
}

speakReplyButton.addEventListener("click", () => {
  unlockAudio();
  speak(latestResponse);
});

micButton.addEventListener("click", () => {
  if (!recognition) return;
  unlockAudio();
  permissionNote.textContent = "";
  if (listening) {
    recognition.stop();
    listening = false;
    setStatus("Ready");
    return;
  }
  try {
    recognition.start();
  } catch (error) {
    permissionNote.textContent = error.name === "InvalidStateError"
      ? "Speech recognition is already starting. Please wait a moment."
      : "Could not start the microphone. Check browser permissions or type your command.";
  }
});

commandForm.addEventListener("submit", (event) => {
  event.preventDefault();
  unlockAudio();
  if (listening && recognition) recognition.stop();
  submitCommand(commandInput.value);
});

clearButton.addEventListener("click", async () => {
  if (!window.confirm("Clear this browser session’s conversation history and assistant context?")) return;
  clearButton.disabled = true;
  try {
    const result = await fetch("/api/conversation/reset", { method: "POST" });
    if (!result.ok) throw new Error();
    latestResponse = "";
    renderConversation([]);
    actions.replaceChildren();
    speakReplyButton.hidden = true;
    window.speechSynthesis?.cancel();
    setStatus("Ready");
    permissionNote.textContent = "Conversation history and context cleared. Pending reminders and email drafts remain.";
  } catch {
    permissionNote.textContent = "Could not clear the conversation. Please try again.";
  } finally {
    clearButton.disabled = false;
  }
});

checkAiButton.addEventListener("click", async () => {
  checkAiButton.disabled = true;
  healthStatus.className = "health-note";
  healthStatus.textContent = "Checking the configured AI model with one short request…";
  try {
    const result = await fetch("/api/health/check", { method: "POST" });
    const data = await result.json();
    const succeeded = data.api_request_succeeded ? "succeeded" : "did not succeed";
    const requestId = data.request_id ? ` Request ID: ${data.request_id}.` : "";
    healthStatus.textContent = `AI check: ${succeeded}. ${data.message || ""}${requestId}`;
    healthStatus.classList.toggle("success", Boolean(data.api_request_succeeded));
    healthStatus.classList.toggle("error", !data.api_request_succeeded);
  } catch {
    healthStatus.textContent = "Could not reach the local assistant server. No API key was shown.";
    healthStatus.classList.add("error");
  } finally {
    checkAiButton.disabled = false;
  }
});

document.querySelectorAll(".example").forEach((button) => {
  button.addEventListener("click", () => {
    commandInput.value = button.dataset.command;
    commandInput.focus();
  });
});

loadConversation();
refreshState();
window.setInterval(claimDueReminders, 5000);
