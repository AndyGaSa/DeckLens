"use strict";
function deckText(rows) {
  const totals = new Map(), leaders = new Set();
  for (const {code, qty, kind} of rows) {
    totals.set(code, (totals.get(code) ?? 0) + qty);
    if (kind === "Leader") leaders.add(code);
  }
  return [...totals].sort(([a],[b]) => Number(leaders.has(b)) - Number(leaders.has(a)))
    .map(([code, qty]) => qty + "x" + code).join("\n") + "\n";
}
if (typeof module !== "undefined" && module.exports) module.exports = {deckText};
if (typeof document !== "undefined") {
const by = (id) => document.getElementById(id);
const owner = sessionStorage.getItem("lab-v6-key") ?? Array.from(
  crypto.getRandomValues(new Uint8Array(32)), (x) => x.toString(16).padStart(2, "0")).join("");
sessionStorage.setItem("lab-v6-key", owner);
let file, preview, rows = [], pending = false;
const say = (text) => { by("message").textContent = text; };
async function api(path, body) {
  const response = await fetch(path, {method: "POST", body, headers: {"X-DeckLens-Key": owner}});
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Solicitud no válida.");
  return result;
}
function control(label, type, value) {
  const wrap = document.createElement("label");
  const field = document.createElement("input");
  field.type = type;
  field.value = value;
  wrap.append(label, field);
  return [wrap, field];
}
function render() {
  by("items").replaceChildren();
  by("export").disabled = !rows.length;
  rows.forEach((row) => {
    const form = document.createElement("form");
    const [cl, code] = control("Código ", "text", row.code);
    const [ql, qty] = control(" Cantidad ", "number", row.qty);
    qty.min = "1"; qty.max = "50"; qty.required = true;
    code.pattern = "[A-Z0-9]{1,8}-[0-9]{3}"; code.required = true;
    const [sl, share] = control(" Comparto la corrección durante 90 días ", "checkbox", "yes");
    const [kl, crop] = control(" Consiento también guardar el recorte de la carta ", "checkbox", "yes");
    crop.disabled = true;
    share.disabled = !row.ticket;
    share.addEventListener("change", () => { crop.disabled = !share.checked; if (!share.checked) crop.checked = false; });
    const button = document.createElement("button");
    button.textContent = "Aplicar corrección";
    form.append(cl, ql, sl, kl, button);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (pending) return;
      pending = true;
      button.disabled = true;
      try {
        if (row.ticket) {
          const values = new FormData();
          values.set("ticket", row.ticket);
          values.set("code", code.value);
          values.set("qty", qty.value);
          values.set("share", share.checked ? "yes" : "no");
          values.set("crop_consent", share.checked && crop.checked ? "yes" : "no");
          if (share.checked && crop.checked) values.set("file", file);
          const result = await api("/api/local/correct", values);
          row.kind = result.kind;
          delete row.ticket;
        }
        row.code = code.value;
        row.qty = Number(qty.value);
        render();
        say("Corrección aplicada.");
      } catch (error) { say(error.message); }
      finally { pending = false; button.disabled = false; }
    });
    by("items").append(form);
  });
}
by("scan").onclick = async () => {
  if (pending) return;
  file = by("photo").files[0];
  if (!file) return;
  pending = true;
  rows = [];
  render();
  try {
    const values = new FormData();
    values.set("file", file);
    rows = (await api("/api/scan", values)).rows;
    if (preview) URL.revokeObjectURL(preview);
    preview = URL.createObjectURL(file);
    by("preview").src = preview;
    by("preview").hidden = false;
    render();
  } catch (error) { say(error.message); }
  finally { pending = false; }
};
by("export").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([deckText(rows)], {type: "text/plain"}));
  a.download = "decklens-corrected.txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
};
by("forget").onclick = async () => {
  if (pending) return;
  try {
    await api("/api/local/forget", new FormData());
    rows.forEach((row) => delete row.ticket);
    render();
    say("Aportaciones borradas.");
  } catch (error) { say(error.message); }
};

}
