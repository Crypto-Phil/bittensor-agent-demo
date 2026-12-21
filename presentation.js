"use strict";

const CHAPTERS = ["Challenge", "Fund", "Swap", "Bridge", "Mint", "Spend", "Ask", "Answer"];
const slides = [...document.querySelectorAll(".slide")];
const chapters = document.getElementById("chapters");
const previousBtn = document.getElementById("previousBtn");
const nextBtn = document.getElementById("nextBtn");
const banner = document.getElementById("statusBanner");
const syncIndicator = document.querySelector(".live-indicator");
let current = 0;

function byId(id) { return document.getElementById(id); }
function text(id, value, fallback = "Awaiting verified data") {
  byId(id).textContent = value === undefined || value === null || value === "" ? fallback : String(value);
}
function amountWithUnit(id, amount, unit) {
  const node = byId(id);
  const value = String(amount || "").replace(new RegExp(`\\s*${unit}$`, "i"), "");
  const small = document.createElement("small");
  small.textContent = unit;
  node.replaceChildren(document.createTextNode((value || "—") + " "), small);
}
function numericPart(value) { return String(value || "").trim().split(/\s+/)[0]; }
function statusLabel(stage, complete = "Verified") {
  return stage?.status === "complete" ? complete :
    stage?.status === "active" ? "In progress" :
    stage?.status === "failed" ? "Needs attention" : "Awaiting proof";
}
function validHttpUrl(raw) {
  try {
    const url = new URL(raw);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch { return null; }
}
function evidenceLink(id, url, label) {
  const node = byId(id);
  const valid = validHttpUrl(url);
  node.hidden = !valid;
  if (valid) { node.href = valid; node.title = valid; node.textContent = label; }
}
function formatChecked(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Balance snapshot" :
    `Checked ${date.toLocaleTimeString(undefined, {hour: "2-digit", minute: "2-digit"})}`;
}

function updateProof(data) {
  const stages = data.stages || {};
  const wallets = data.wallets || {};
  const holdings = data.holdings || {};
  const output = data.output || {};
  text("fundStatus", statusLabel(stages.wallet, "Verified on Base"));
  text("swapStatus", statusLabel(stages.swap, "Confirmed on Base"));
  text("bridgeStatus", statusLabel(stages.bridge, "Delivered on Finney"));
  text("mintStatus", statusLabel(stages.mint, "Confirmed on Finney"));
  text("spendStatus", statusLabel(stages.spend, "On-chain spend verified"));
  text("askStatus", statusLabel(stages.inference, "HTTP 200"));

  const fundedEth = Number(numericPart(stages.wallet?.amount));
  amountWithUnit("fundAmount", Number.isFinite(fundedEth) && stages.wallet?.amount ? fundedEth.toFixed(9) : "", "ETH");
  byId("fundAmount").title = stages.wallet?.amount || "";
  text("baseAddress", wallets.base);
  text("fundFooter", stages.wallet?.summary, "Awaiting wallet funding");
  const swapQuantity = Number(numericPart(stages.swap?.amount));
  text("swapAmount", Number.isFinite(swapQuantity) && stages.swap?.amount ? swapQuantity.toFixed(9) : "");
  text("bridgeAmount", stages.bridge?.amount);
  text("coldAddress", wallets.coldkey);
  text("mintAmount", String(stages.mint?.amount || "").replace(/\s*gamma$/i, " γ"));
  text("creditCreated", holdings.engyCreditedUsd ? `$${holdings.engyCreditedUsd}` : "");
  text("spendGammaLeft", String(holdings.gamma || "").replace(/\s*gamma$/i, " γ"));
  text("modelName", output.model);
  text("requestCost", output.costUsd ? `$${output.costUsd}` : "");
  text("answerCondition", output.answer?.condition, "A conditional setup based on the verified ANT prices.");
  for (const [id, field] of [["entryPrice", "entry"], ["stopPrice", "stop"], ["targetPrice", "target"]]) {
    text(id, output.answer?.[field] ? `$${output.answer[field]}` : "");
  }
  text("gammaLeft", String(holdings.gamma || "").replace(/\s*gamma$/i, " γ"));
  text("engyLeft", holdings.engyCreditUsd ? `$${holdings.engyCreditUsd}` : "");
  text("finneyLeft", holdings.finneyTao);
  text("baseLeft", holdings.baseEth);
  text("creditUsed", holdings.engyUsedUsd ? `$${holdings.engyUsedUsd}` : "");
  text("balanceTime", formatChecked(holdings.checkedAt));
  text("fullAnswer", String(output.text || "").replace(/\*\*/g, ""), "No answer recorded yet.");

  evidenceLink("swapLink", stages.swap?.txUrl, "View swap on BaseScan ↗");
  const messageId = stages.bridge?.messageId;
  evidenceLink("ccipLink", /^0x[a-fA-F0-9]{64}$/.test(messageId || "") ?
    `https://ccip.chain.link/msg/${messageId}` : "", "Open CCIP Explorer ↗");
  evidenceLink("mintLink", stages.mint?.txUrl, "View mint extrinsic ↗");
  evidenceLink("spendLink", stages.spend?.txUrl, "View gamma spend ↗");

  syncIndicator.classList.add("synced");
  text("syncState", data.demo ? "Demo data" : "Evidence synced");
  banner.hidden = true;
}
async function syncProof() {
  try {
    const response = await fetch(`status.json?t=${Date.now()}`, {cache: "no-store"});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (!data || typeof data !== "object") throw new Error("Invalid status file");
    updateProof(data);
  } catch (error) {
    syncIndicator.classList.remove("synced");
    text("syncState", "Status unavailable");
    banner.textContent = `Could not refresh status.json (${error.message}). Serve this folder at http://127.0.0.1:8766/.`;
    banner.hidden = false;
  }
}
function slideFromHash() {
  const match = location.hash.match(/^#slide-(\d+)$/);
  return match ? Math.max(0, Math.min(slides.length - 1, Number(match[1]) - 1)) : 0;
}
function showSlide(index, updateHash = true) {
  current = Math.max(0, Math.min(slides.length - 1, index));
  slides.forEach((slide, i) => {
    slide.hidden = i !== current;
    if (i === current) slide.querySelector(".slide-content")?.scrollTo(0, 0);
  });
  [...chapters.children].forEach((button, i) => {
    if (i === current) button.setAttribute("aria-current", "step");
    else button.removeAttribute("aria-current");
  });
  text("slideCounter", `${String(current + 1).padStart(2, "0")} / ${String(slides.length).padStart(2, "0")}`);
  previousBtn.disabled = current === 0;
  nextBtn.disabled = current === slides.length - 1;
  nextBtn.textContent = current === 0 ? "Start the proof →" :
    current === slides.length - 2 ? "Reveal the answer →" : "Next step →";
  if (updateHash) history.replaceState(null, "", `#slide-${current + 1}`);
}
CHAPTERS.forEach((label, index) => {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "chapter";
  button.setAttribute("aria-label", `Go to ${label} slide`);
  const dot = document.createElement("span");
  dot.className = "chapter-dot";
  dot.setAttribute("aria-hidden", "true");
  button.append(dot, document.createTextNode(label));
  button.addEventListener("click", () => showSlide(index));
  chapters.append(button);
});
previousBtn.addEventListener("click", () => showSlide(current - 1));
nextBtn.addEventListener("click", () => showSlide(current + 1));
byId("syncBtn").addEventListener("click", syncProof);
byId("fullscreenBtn").addEventListener("click", async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch (error) {
    banner.textContent = `Fullscreen unavailable: ${error.message}`;
    banner.hidden = false;
  }
});
document.addEventListener("fullscreenchange", () => {
  byId("fullscreenBtn").textContent = document.fullscreenElement ? "⤢" : "⛶";
});
document.addEventListener("keydown", event => {
  if (event.altKey || event.ctrlKey || event.metaKey || /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || "")) return;
  if (event.key === " " && /BUTTON|A|SUMMARY/.test(document.activeElement?.tagName || "")) return;
  if (["ArrowRight", "PageDown", " "].includes(event.key)) { event.preventDefault(); showSlide(current + 1); }
  if (["ArrowLeft", "PageUp"].includes(event.key)) { event.preventDefault(); showSlide(current - 1); }
  if (event.key === "Home") { event.preventDefault(); showSlide(0); }
  if (event.key === "End") { event.preventDefault(); showSlide(slides.length - 1); }
  if (event.key.toLowerCase() === "f" && !event.repeat) byId("fullscreenBtn").click();
});
window.addEventListener("hashchange", () => showSlide(slideFromHash(), false));
showSlide(slideFromHash(), false);
syncProof();
setInterval(syncProof, 5000);
