/* Injected on the toolbar click. Pre-fills fields. Never clicks submit. */

const SKIP = new Set([
  "password", "hidden", "file", "submit", "button", "reset", "image", "color", "range", "search",
]);

function kindOf(el) {
  const raw = (el.getAttribute("type") || el.tagName || "text").toLowerCase();
  if (raw === "textarea") return "text";
  if (raw === "select" || raw === "select-one") return "select";
  return raw;
}

function labelFor(el) {
  const aria = el.getAttribute("aria-label");
  if (aria && aria.trim()) return aria.trim();
  const labelledby = el.getAttribute("aria-labelledby");
  if (labelledby) {
    const text = labelledby.split(/\s+/).map((id) => {
      const node = document.getElementById(id);
      return node ? node.innerText : "";
    }).join(" ").trim();
    if (text) return text;
  }
  if (el.id) {
    const lab = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
    if (lab && lab.innerText.trim()) return lab.innerText.trim();
  }
  const wrap = el.closest("label");
  if (wrap && wrap.innerText.trim()) return wrap.innerText.trim();
  const prev = el.previousElementSibling;
  if (prev && prev.innerText && prev.innerText.trim().length < 240) return prev.innerText.trim();
  return (el.getAttribute("placeholder") || "").trim();
}

function visible(el) {
  if (el.disabled) return false;
  const type = (el.getAttribute("type") || "").toLowerCase();
  if (SKIP.has(type)) return false;
  return el.getClientRects().length > 0;
}

function describe(el) {
  return {
    label: labelFor(el).slice(0, 240),
    name: (el.getAttribute("name") || "").slice(0, 120),
    input_type: kindOf(el),
    autocomplete: (el.getAttribute("autocomplete") || "").slice(0, 80),
  };
}

function collect(doc) {
  const out = [];
  const seenRadio = new Set();
  for (const el of doc.querySelectorAll("input, textarea, select")) {
    if (!visible(el)) continue;
    const type = kindOf(el);
    if (SKIP.has(type)) continue;
    if (type === "radio") {
      const key = el.name || el.id || "";
      if (!key || seenRadio.has(key)) continue;
      seenRadio.add(key);
    }
    out.push({ el, ...describe(el) });
    if (out.length >= 80) break;
  }
  return out;
}

function isOpaque(value) {
  const text = String(value || "").trim();
  return text.length >= 16 && /^[0-9a-f-]+$/i.test(text);
}

function shownSelection(el) {
  const root = el.closest("[data-automation-id='selectWidget'], [data-automation-id='multiselectInputContainer']") || el.parentElement;
  if (!root) return "";
  const label = (labelFor(el) || "").trim().toLowerCase();
  const nodes = root.querySelectorAll(
    "[data-automation-id='promptSelectionLabel'], [data-automation-id='selectedItem'], [data-automation-id='promptOption'], button",
  );
  for (const node of nodes) {
    const text = (node.innerText || "").trim().split("\n")[0].trim();
    if (!text || text.length > 180 || isOpaque(text)) continue;
    if (text.toLowerCase() === label) continue;
    return text;
  }
  return "";
}

function readValue(el) {
  const type = kindOf(el);
  if (type === "checkbox") return el.checked ? (el.value && el.value !== "on" ? el.value : "yes") : "";
  if (type === "radio") {
    const group = el.name ? document.querySelectorAll(`input[type="radio"][name="${CSS.escape(el.name)}"]`) : [el];
    for (const node of group) {
      if (!node.checked) continue;
      const raw = node.value || "yes";
      if (!isOpaque(raw)) return raw;
      const lab = labelFor(node);
      return lab && !isOpaque(lab) ? lab : "";
    }
    return "";
  }
  if (type === "select") {
    const option = el.selectedOptions && el.selectedOptions[0];
    const text = option ? (option.text || option.innerText || "").trim() : "";
    if (text && !isOpaque(text)) return text;
    return shownSelection(el);
  }
  const raw = el.value || "";
  if (!isOpaque(raw)) return raw;
  return shownSelection(el);
}

function writeValue(el, value) {
  const type = kindOf(el);
  if (type === "checkbox") {
    const want = String(value).trim().toLowerCase();
    el.checked = want === "yes" || want === "true" || want === "1" || want === String(el.value || "").toLowerCase();
    return;
  }
  if (type === "radio" && el.name) {
    const group = document.querySelectorAll(`input[type="radio"][name="${CSS.escape(el.name)}"]`);
    const want = String(value).trim().toLowerCase();
    for (const node of group) {
      const optionLabel = labelFor(node).toLowerCase();
      node.checked = node.value.toLowerCase() === want || optionLabel === want;
    }
    return;
  }
  if (type === "select") {
    const want = String(value).trim().toLowerCase();
    for (const option of el.options) {
      const text = (option.innerText || "").trim().toLowerCase();
      if (option.value.toLowerCase() === want || text === want) {
        el.value = option.value;
        return;
      }
    }
    return;
  }
  const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const desc = Object.getOwnPropertyDescriptor(proto, "value");
  if (desc && desc.set) desc.set.call(el, value);
  else el.value = value;
}

function applyFill(el, fill) {
  if (!fill || fill.mode === "none" || !fill.value) return false;
  if (readValue(el) && !el.dataset.gjPrev) return false;
  el.dataset.gjFp = fill.fingerprint || "";
  el.dataset.gjMode = fill.mode || "exact";
  el.dataset.gjSource = fill.source_id || "";
  el.dataset.gjSuppress = "1";
  writeValue(el, fill.value);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
  el.dataset.gjPrev = readValue(el);
  el.dataset.gjSuppress = "";
  el.style.outline = fill.mode === "assumed" ? "1px dashed #8a6a12" : "1px solid #2f6f4e";
  return true;
}

function toast(text) {
  if (window !== window.top) return;
  const el = document.createElement("div");
  el.textContent = text;
  el.setAttribute(
    "style",
    "position:fixed;z-index:2147483647;bottom:12px;right:12px;background:#1c1a16;color:#f4ecd8;padding:8px 12px;font:13px/1.3 sans-serif;border-radius:6px;max-width:280px;",
  );
  (document.body || document.documentElement).appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

function onEdit(ev) {
  const el = ev.target;
  if (!el || !el.dataset || el.dataset.gjSuppress === "1") return;
  if (!el.matches || !el.matches("input, textarea, select")) return;
  const value = readValue(el);
  const previous = el.dataset.gjPrev || "";
  if (!value || value === previous) return;
  const described = describe(el);
  chrome.runtime.sendMessage({
    type: "fills-commit",
    observations: [{
      label: described.label,
      name: described.name,
      input_type: described.input_type,
      autocomplete: described.autocomplete,
      fingerprint: el.dataset.gjFp || "",
      value,
      previous_value: previous,
      mode: el.dataset.gjMode || "typed",
      source_id: el.dataset.gjSource || "",
      context: { url: location.href, host: location.host, title: document.title },
    }],
  }).then((resp) => {
    if (resp && resp.ok) {
      el.dataset.gjPrev = value;
      el.dataset.gjMode = "exact";
      capturePage([{ el, label: described.label }]);
    }
  });
}

const JD_SELECTORS = [
  '[data-automation-id="jobPostingDescription"]',
  '[data-automation-id="jobPostingDescriptionText"]',
  ".job-description",
  "[data-testid='job-description']",
  ".posting-description",
];

function cleanedText(el) {
  return (el.innerText || "").replace(/[ \t]+\n/g, "\n").replace(/[ \t]{2,}/g, " ").trim();
}

function descriptionFrom(doc) {
  if (!doc) return "";
  for (const sel of JD_SELECTORS) {
    const el = doc.querySelector(sel);
    if (!el) continue;
    const text = cleanedText(el);
    if (text.length >= 180) return text.slice(0, 12000);
  }
  const heads = doc.querySelectorAll("h1, h2, h3");
  for (const head of heads) {
    const label = (head.innerText || "").trim().toLowerCase();
    if (!/job description|about the (job|role)|role description|what you.ll do/.test(label)) continue;
    const block = head.closest("section, article, div") || head.parentElement;
    if (!block) continue;
    const text = cleanedText(block);
    if (text.length >= 180) return text.slice(0, 12000);
  }
  return "";
}

function pageDescription() {
  if (window !== window.top) return "";
  let best = descriptionFrom(document);
  for (const frame of document.querySelectorAll("iframe")) {
    try {
      const text = descriptionFrom(frame.contentDocument);
      if (text.length > best.length) best = text;
    } catch (err) {
      /* cross-origin frame */
    }
  }
  return best;
}

function fillPage() {
  const fields = collect(document);
  const description = pageDescription();
  if (!fields.length && description.length < 180) {
    toast("No application fields or job description on this screen.");
    return;
  }
  chrome.runtime.sendMessage({
    type: "fills-match",
    page: {
      url: location.href,
      host: location.host,
      title: document.title,
      description,
    },
    fields: fields.map((field) => ({
      label: field.label,
      name: field.name,
      input_type: field.input_type,
      autocomplete: field.autocomplete,
    })),
  }).then((resp) => {
    if (!resp || resp.ok === false) {
      toast((resp && resp.error) || "Gom-Jobbar unreachable.");
      return;
    }
    let filled = 0;
    let blank = 0;
    (resp.fills || []).forEach((fill, index) => {
      if (fields[index] && applyFill(fields[index].el, fill)) filled += 1;
    });
    fields.forEach((field) => {
      if (!readValue(field.el)) blank += 1;
    });
    capturePage(fields);
    if (typeof gjRenderPanel === "function") {
      gjRenderPanel({
        title: document.title,
        host: location.host,
        description,
        posting: resp.posting,
        skills: resp.skills,
        application: resp.application,
        filled,
        blank,
      });
    }
    const old = document.getElementById("gj-posting");
    if (old) old.remove();
  });
}

function capturePage(fields) {
  const rows = [];
  for (const field of fields || []) {
    const value = readValue(field.el);
    if (!value) continue;
    rows.push({
      label: field.label || "",
      fingerprint: (field.el && field.el.dataset && field.el.dataset.gjFp) || "",
      value,
    });
  }
  if (!rows.length) return;
  chrome.runtime.sendMessage({
    type: "gj-post",
    path: "/jobs/pages",
    payload: {
      url: location.href,
      page_url: location.href,
      title: document.title,
      fields: rows,
    },
  }).then((saved) => {
    if (!saved || !saved.application || typeof gjNoteApplication !== "function") return;
    gjNoteApplication(saved.application);
  });
}

if (!globalThis.__gjFillBound) {
  globalThis.__gjFillBound = true;
  document.addEventListener("change", onEdit, true);
}
fillPage();
