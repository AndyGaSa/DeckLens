import { locale } from "./language.js?v=25";

let pending, expires = 0;
const labels = {
  es: ["Calculando precios…", "Precios no disponibles", "Coste estimado", "Parcial",
    "Sin precio", "Más cara", "Líder", "Personajes", "Eventos", "Escenarios", "Otras",
    "Menor precio de mercado por código · Sin envío"],
  en: ["Loading prices…", "Prices unavailable", "Estimated cost", "Partial",
    "Unpriced", "Most expensive", "Leader", "Characters", "Events", "Stages", "Other",
    "Lowest market price per code · Shipping excluded"],
  ja: ["価格を取得中…", "価格情報なし", "概算合計", "一部のみ",
    "価格不明", "最高単価", "リーダー", "キャラクター", "イベント", "ステージ", "その他",
    "カード番号別の最低市場価格 · 送料別"],
};

export function summarize(counts, cents, kind) {
  const groups = new Map();
  let total = 0, missing = 0, highest = 0;
  for (const [id, qty] of Object.entries(counts)) {
    const type = kind(id);
    if (!groups.has(type)) groups.set(type, { amount: 0, missing: 0 });
    const group = groups.get(type);
    const unit = cents[id];
    if (!Number.isInteger(unit)) {
      missing += qty;
      group.missing += qty;
      continue;
    }
    highest = Math.max(highest, unit);
    total += qty * unit;
    group.amount += qty * unit;
  }
  return { groups, total, missing, highest };
}

export async function showPrices(counts, kind, api) {
  const panel = document.querySelector("#prices");
  if (!Object.keys(counts).length) return;
  const lang = locale();
  const [loading, unavailable, title, partial, unknown, top, ...names] = labels[lang.slice(0, 2)];
  panel.textContent = loading;
  if (!pending || Date.now() >= expires) {
    expires = Infinity;
    pending = api("prices").catch(() => null).then(result => {
      expires = Date.now() + (result && !result.partial ? 21600000 : 60000);
      return result;
    });
  }
  const data = await pending;
  if (!panel.isConnected) return;
  if (!data || !Object.keys(data.cents).length) {
    panel.textContent = unavailable;
    return;
  }
  const { groups, total, missing, highest } = summarize(counts, data.cents, kind);
  const format = new Intl.NumberFormat(lang, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const money = n => n ? "$" + format.format(n / 100) : "—";
  const types = ["Leader", "Character", "Event", "Stage", "Other"];
  const details = types.map((type, i) => {
    const group = groups.get(type);
    if (!group) return "";
    return `<span>${names[i]} <b>${money(group.amount)}</b>${group.missing ? " *" : ""}</span>`;
  }).join("");
  panel.innerHTML = `<div class="between"><b>${title} · USD</b><strong>${money(total)}</strong></div>
    ${missing || data.partial ? `<b>${partial}${missing ? " · * " + unknown + " × " + missing : ""}</b>` : ""}
    <div class="priceGroups">${details}</div><small>OPTCG API · ${names[5]}</small>`;
  const distinct = new Set(Object.keys(counts).map(id => data.cents[id]).filter(Number.isInteger));
  for (const row of document.querySelectorAll("#list [data-price]")) {
    const unit = data.cents[row.dataset.price];
    const qty = Number(row.dataset.qty);
    row.textContent = unit ? `${money(unit)} × ${qty} = ${money(unit * qty)}` : unknown;
    if (unit === highest && distinct.size > 1) {
      row.classList.add("highest");
      row.textContent += " · " + top;
    }
  }
}
