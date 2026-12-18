# Phase I — Wireframes (phone capture · same inbox · one-path)

**Status:** Design DoD 2026-09-19 PT  
**Streamlit-mappable lab; phone = thin PWA/companion.** No Jobs/Fit nav on phone.

---

## 1. Phone — Capture home (empty / READY)

```
┌─ Jobbar Capture ──────────────────┐
│ ● Connected · READY               │
│                                   │
│ Capture to your Jobbar inbox.     │
│ Voice · photo · PDF · file        │
│                                   │
│ ┌─────────┐ ┌─────────┐           │
│ │  🎤     │ │  📷     │           │
│ │ Voice   │ │ Photo   │           │
│ └─────────┘ └─────────┘           │
│ ┌─────────┐ ┌─────────┐           │
│ │  📄     │ │  📎     │           │
│ │ PDF     │ │ File    │           │
│ └─────────┘ └─────────┘           │
│                                   │
│ Recent lands (peek)               │
│ Nothing landed yet from this      │
│ phone.                            │
│                                   │
│ Lab tip: Process → Apply → Jobs   │
│ happens in Jobbar on your desk.   │
└───────────────────────────────────┘
```

Primary = capture affordances. No bottom-nav Jobs/Fit.

---

## 2. Phone — Voice capture → Land

```
┌─ Voice note ──────────────────────┐
│ ● Recording… 0:12                 │
│ [ ■ Stop ]                        │
│                                   │
│ Title (optional)                  │
│ [ standup thought____________ ]   │
│                                   │
│ [ Land in inbox ]←primary         │
│ [ Discard ]                       │
└───────────────────────────────────┘

┌─ Landing… ────────────────────────┐
│ Landing in inbox…                 │
│ (Land disabled)                   │
└───────────────────────────────────┘

┌─ Landed ──────────────────────────┐
│ PASS · Landed in inbox            │
│ 🎤 voice · landed                 │
│ “standup thought”                 │
│                                   │
│ Continue in Jobbar lab:           │
│ Process → Apply → Jobs            │
│                                   │
│ [ Capture another ]←primary       │
│ [ Peek inbox ]                    │
└───────────────────────────────────┘
```

---

## 3. Phone — Photo / PDF land

```
┌─ Photo of doc ────────────────────┐
│ ┌─ preview ─────────────────────┐ │
│ │  (offer letter crop)          │ │
│ └───────────────────────────────┘ │
│ kind: photo                       │
│ [ Land in inbox ]←primary         │
│ [ Retake ]  [ Cancel ]            │
└───────────────────────────────────┘

┌─ PDF ─────────────────────────────┐
│ resume.pdf · 240 KB               │
│ [ Land in inbox ]←primary         │
└───────────────────────────────────┘
```

---

## 4. Phone — FAIL states

### Auth FAIL

```
┌─ Jobbar Capture ──────────────────┐
│ ○ Auth FAIL                       │
│ FAIL auth — cannot land to        │
│ Jobbar store.                     │
│ Next: re-pair token / open        │
│ companion on lab host.            │
│ [ Open pair settings ]←primary    │
│ Capture controls disabled         │
└───────────────────────────────────┘
```

### Network FAIL

```
│ FAIL land — host unreachable.     │
│ Next: check VPN/LAN/companion;    │
│ retry. Item not marked landed.    │
│ [ Retry Land ]←primary  [ Queue ] │
│ (Queue only if honest: “queued    │
│  locally — not landed”)           │
```

### Store / home FAIL (host-side echoed)

```
│ FAIL user-space home — journal    │
│ store unwritable on host.         │
│ Next: open Setup in Jobbar lab.   │
│ [ Dismiss ]                       │
```

### Permission / format

```
│ FAIL — microphone permission      │
│ denied / file too large / type.   │
│ Next: grant permission or pick    │
│ another file.                     │
```

---

## 5. Phone — optional inbox peek (thin)

```
┌─ Recent lands ────────────────────┐
│ Same Jobbar inbox (peek)          │
│ ┌───────────────────────────────┐ │
│ │ 🎤 voice  landed  2m ago      │ │
│ │ 🖼 photo  landed  1h ago      │ │
│ │ 📄 pdf    stored  yesterday   │ │
│ └───────────────────────────────┘ │
│ Read-only. Process in lab.        │
│ [ Back to Capture ]←primary       │
│                                   │
│ (No “Open Jobs” / “Fit” buttons)  │
└───────────────────────────────────┘
```

If peek cannot load: show connection FAIL; do **not** invent a local-only fake inbox as “the” store.

---

## 6. Streamlit Capture/Home — same inbox (mobile visible)

```
┌─ Capture / Home ────────────────────────────────────────────┐
│ ┌─ Drop zone ─────────────────────────────────────────────┐ │
│ │  Drop voice · photo · PDF · file   (lab still works)    │ │
│ └─────────────────────────────────────────────────────────┘ │
│ [ Poll email ]                                              │
│                                                             │
│ Inbox · 5 items                                             │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ 🎤 voice  landed  “standup thought”  · mobile  [Process]│ │
│ │ 🖼 photo  landed  “offer letter”     · mobile  [Process]│ │
│ │ 📄 pdf    landed  “resume.pdf”       · mobile  [Process]│ │
│ │ ✉ email  stored  “Senior Go @ …”              [Apply…] │ │
│ │ 📄 pdf    stored  “lab-drop.pdf”     · upload [Apply…] │ │
│ └─────────────────────────────────────────────────────────┘ │
│ [ Preview apply selected ]                                  │
└─────────────────────────────────────────────────────────────┘
```

Provenance chip `mobile` required when source is phone. Status machine unchanged from Phase G.

---

## 7. Catch→Jobs path unchanged (lab)

```
┌─ After Process + Apply (L>0) ───────────────────────────────┐
│ PASS · experiences added · 1 mailbox lead ready on Jobs.    │
│ [ Continue to Jobs ]←primary                                │
└─────────────────────────────────────────────────────────────┘

┌─ Jobs ──────────────────────────────────────────────────────┐
│ Mailbox leads (primary)                                     │
│ · Senior Go Engineer  …                                     │
│ [ Use this lead ]                                           │
│ (paste URL · Discover secondary — Phase D unchanged)        │
└─────────────────────────────────────────────────────────────┘
```

Fit → Tailor → Handoff (+ Fill packs) wireframes unchanged from C–H. Phone does not redraw them.

---

## 8. Empty / loading / error / needs-judgment (lab — mobile row)

### Processing

```
│ 🎤 voice  processing  “standup thought” · mobile            │
│ Processing capture (compute tier)…                          │
```

### Compute FAIL

```
│ FAIL compute tier — capture→store blocked …                 │
│ Next: Setup → Retest … Item left landed.                    │
│ [ Open Setup ]←primary   [ Retry Process ]                  │
```

### Needs judgment

```
│ 🖼 photo  needs_judgment · mobile                           │
│ REVIEW — OCR thin / ambiguous. Edit extract or retry.       │
│ [ Save extract ]←primary   [ Retry Process ]                │
```

### Lab empty (no items)

```
│ Nothing in your inbox yet. Drop a voice note, photo, PDF,   │
│ or file — Poll email — or land from your phone.             │
```

(Delta vs G: mention phone as land source; do not invent a Mobile tab.)

---

## 9. Forbidden phone chrome (anti-wireframe)

Do **not** ship:

```
┌─ ❌ second nav world ─────────────┐
│ [Today] [Jobs] [Fit] [Packs]      │
│ mini closed-loop strip            │
│ “Submit application”              │
└───────────────────────────────────┘
```

---

## 10. Setup (lab) — mobile land READY chip (optional)

```
│ Mobile land endpoint                                            │
│ ● READY · HTTPS land accepting captures                         │
│ ○ FAIL · companion down / token invalid — Next: …               │
│ [ Retest land endpoint ]                                        │
```

Operate-or-FAIL: if chip claims READY, a test land fixture must succeed.
