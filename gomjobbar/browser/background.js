async function settings() {
  return chrome.storage.sync.get({
    origin: "http://127.0.0.1:8765",
    token: "",
  });
}

async function post(path, payload) {
  const { origin, token } = await settings();
  if (!token) {
    return { ok: false, error: "Set the land token in the extension options." };
  }
  const base = String(origin || "").replace(/\/$/, "");
  let response;
  try {
    response = await fetch(base + path, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + token,
      },
      body: JSON.stringify(payload || {}),
    });
  } catch (err) {
    return { ok: false, error: "Gom-Jobbar is not reachable. Run capture serve." };
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    return { ok: false, error: data.error || "HTTP " + response.status };
  }
  return data;
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (!message) return false;
  if (message.type === "gj-post" && message.path) {
    post(message.path, message.payload || {}).then(sendResponse);
    return true;
  }
  if (message.type !== "fills-match" && message.type !== "fills-commit") {
    return false;
  }
  const path = message.type === "fills-match" ? "/fills/match" : "/fills/commit";
  const payload = message.type === "fills-match"
    ? { fields: message.fields || [], page: message.page || {} }
    : { observations: message.observations || [] };
  post(path, payload).then(sendResponse);
  return true;
});

chrome.action.onClicked.addListener(async (tab) => {
  if (!tab.id) return;
  try {
    await chrome.scripting.executeScript({
      target: { tabId: tab.id, allFrames: true },
      files: ["panel.js", "content.js"],
    });
  } catch (err) {
    console.error("gom-jobbar fill failed", err);
  }
});
