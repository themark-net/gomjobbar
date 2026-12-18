const origin = document.getElementById("origin");
const token = document.getElementById("token");
const note = document.getElementById("note");

chrome.storage.sync.get({ origin: "http://127.0.0.1:8765", token: "" }).then((saved) => {
  origin.value = saved.origin || "http://127.0.0.1:8765";
  token.value = saved.token || "";
});

document.getElementById("save").addEventListener("click", async () => {
  await chrome.storage.sync.set({
    origin: origin.value.trim() || "http://127.0.0.1:8765",
    token: token.value.trim(),
  });
  note.textContent = "Saved. Run gomjobbar capture serve with the same token.";
});
