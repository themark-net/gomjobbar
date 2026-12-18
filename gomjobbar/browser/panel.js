/* Side panel. Journal skills, not a resume. Never submits. */

function gjNoteApplication(application) {
  const state = window.__gjPanelState;
  if (!state || !application) return;
  state.application = application;
  const status = document.querySelector("#gj-panel .gj-status");
  if (status) status.textContent = statusLine(state);
  const save = document.querySelector("#gj-panel .gj-save");
  if (save) save.remove();
}

function statusLine(state) {
  const parts = [];
  if (state.filled) parts.push("Filled " + state.filled);
  if (state.blank) parts.push(state.blank + " still blank");
  if (state.posting && state.posting.saved) parts.push("Description kept");
  const matched = (state.skills && state.skills.matched_count) || 0;
  if (matched) parts.push(matched + " skills already known");
  if (state.application) parts.push(state.application.stage);
  return parts.join(" · ") || "Nothing new on this screen.";
}

function gjRenderPanel(state) {
  if (window !== window.top) return;
  gjEnsureStyle();
  let panel = document.getElementById("gj-panel");
  if (!panel) {
    panel = document.createElement("aside");
    panel.id = "gj-panel";
    (document.body || document.documentElement).appendChild(panel);
  }
  panel.replaceChildren();
  window.__gjPanelState = state;

  const head = document.createElement("header");
  const brand = document.createElement("div");
  brand.className = "gj-brand";
  brand.textContent = "Gom-Jobbar";
  const close = document.createElement("button");
  close.type = "button";
  close.className = "gj-close";
  close.textContent = "Close";
  close.addEventListener("click", () => panel.remove());
  head.append(brand, close);

  const kicker = document.createElement("p");
  kicker.className = "gj-kicker";
  kicker.textContent = "Only asks when something is missing. Never submits.";

  const title = document.createElement("h2");
  title.textContent = state.title || document.title || "This page";
  const host = document.createElement("p");
  host.className = "gj-host";
  host.textContent = state.host || location.host;

  const status = document.createElement("p");
  status.className = "gj-status";
  status.textContent = statusLine(state);

  const blocks = [head, kicker, title, host, status];
  const asks = (state.skills && state.skills.asks) || [];
  if (asks.length) {
    const skillBlock = document.createElement("section");
    const skillHead = document.createElement("h3");
    skillHead.textContent = "Do you have these?";
    skillBlock.appendChild(skillHead);
    for (const pin of asks) {
      const row = document.createElement("div");
      row.className = "gj-pin";
      const box = document.createElement("input");
      box.type = "checkbox";
      const text = document.createElement("span");
      text.textContent = pin.name;
      box.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        if (box.disabled) return;
        box.checked = true;
        box.disabled = true;
        text.textContent = "Saving " + pin.name + "…";
        chrome.runtime.sendMessage({
          type: "gj-post",
          path: "/skills/pin",
          payload: { name: pin.name, same_as: "" },
        }).then((resp) => {
          if (!resp || resp.ok === false) {
            box.checked = false;
            box.disabled = false;
            text.textContent = (resp && resp.error) || "Not saved. Is capture serve running?";
            return;
          }
          row.remove();
          if (!skillBlock.querySelector(".gj-pin")) skillBlock.remove();
        });
      });
      row.append(box, text);
      skillBlock.appendChild(row);
    }
    blocks.push(skillBlock);
  }

  const knownDescription = state.posting && state.posting.saved;
  if (!knownDescription && !state.description) {
    const missing = document.createElement("p");
    missing.className = "gj-count";
    missing.textContent = "Open the job description, then click the icon.";
    blocks.push(missing);
  }

  const app = state.application;
  const foot = document.createElement("footer");
  if (!app && (knownDescription || state.description)) {
    const save = document.createElement("button");
    save.type = "button";
    save.className = "gj-fill gj-save";
    save.textContent = "Save job";
    save.addEventListener("click", () => {
      chrome.runtime.sendMessage({
        type: "gj-post",
        path: "/jobs/track",
        payload: { url: location.href, title: state.title || document.title, description: state.description || "" },
      }).then((resp) => {
        if (resp && resp.application) gjNoteApplication(resp.application);
        save.remove();
      });
    });
    foot.appendChild(save);
  }
  if (app && app.stage !== "submitted" && app.stage !== "tracked") {
    const done = document.createElement("button");
    done.type = "button";
    done.className = "gj-secondary";
    done.textContent = "Mark submitted";
    done.addEventListener("click", () => {
      chrome.runtime.sendMessage({
        type: "gj-post",
        path: "/jobs/stage",
        payload: { url: app.url || location.href, stage: "submitted" },
      }).then((resp) => {
        if (resp && resp.application) {
          state.application = resp.application;
          done.remove();
          status.textContent = statusLine(state);
        }
      });
    });
    foot.appendChild(done);
  }
  if (foot.childNodes.length) blocks.push(foot);
  panel.append(...blocks);
}

function gjEnsureStyle() {
  if (document.getElementById("gj-panel-style")) return;
  const style = document.createElement("style");
  style.id = "gj-panel-style";
  style.textContent = [
    "#gj-panel{position:fixed;z-index:2147483646;top:16px;right:16px;width:min(380px,calc(100vw - 32px));max-height:calc(100vh - 32px);overflow:auto;background:#fbf8f3;color:#1c1915;border:1px solid #e4dccb;border-radius:16px;box-shadow:0 18px 50px rgba(40,28,10,.18);padding:16px 16px 18px;font:14px/1.45 ui-sans-serif,system-ui,sans-serif}",
    "#gj-panel header{display:flex;justify-content:space-between;align-items:center}",
    "#gj-panel .gj-brand{font-weight:700;letter-spacing:-.02em}",
    "#gj-panel .gj-close{border:0;background:transparent;color:#6b645b;font:inherit;cursor:pointer}",
    "#gj-panel .gj-kicker{margin:.2rem 0 .8rem;color:#6b4f00;font-size:12px;font-weight:650}",
    "#gj-panel h2{margin:0;font-size:1.15rem;line-height:1.25}",
    "#gj-panel .gj-host{margin:.2rem 0 .9rem;color:#6b645b;font-size:12px}",
    "#gj-panel h3{margin:0 0 .35rem;font-size:.78rem;letter-spacing:.04em;text-transform:uppercase;color:#6b645b}",
    "#gj-panel section{margin:0 0 1rem}",
    "#gj-panel .gj-count{margin:.1rem 0 .55rem}",
    "#gj-panel .gj-chips{display:flex;flex-wrap:wrap;gap:6px}",
    "#gj-panel .gj-chip{background:#e5f3eb;color:#0d5c3d;border-radius:999px;padding:.15rem .55rem;font-size:12px;font-weight:650}",
    "#gj-panel .gj-pin{display:flex;gap:.45rem;align-items:flex-start;margin:.28rem 0;font-size:13px}",
    "#gj-panel .gj-pages{margin:.2rem 0 0;padding-left:1.1rem;color:#3a342c;font-size:12px}",
    "#gj-panel details{margin-top:.55rem;color:#5c564e}",
    "#gj-panel .gj-quiet{margin:.35rem 0 0;font-size:12px}",
    "#gj-panel .gj-desc{margin:0;white-space:pre-wrap;color:#3a342c;max-height:28vh;overflow:auto}",
    "#gj-panel footer{display:flex;flex-direction:column;gap:.55rem}",
    "#gj-panel .gj-status{margin:0;color:#5c564e;font-size:13px}",
    "#gj-panel .gj-fill{border:0;border-radius:10px;background:#0d5c3d;color:#fff;font:inherit;font-weight:700;padding:.7rem .8rem;cursor:pointer}",
    "#gj-panel .gj-fill:disabled{opacity:.55;cursor:default}",
    "#gj-panel .gj-secondary{border:1px solid #d9d0c2;border-radius:10px;background:#fff;color:#1c1915;font:inherit;font-weight:650;padding:.55rem .8rem;cursor:pointer}",
  ].join("");
  (document.head || document.documentElement).appendChild(style);
}
