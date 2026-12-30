import { locale } from "./language.js?v=26";

let pending,
  expires = 0;
const labels = {
  es: [
    "Coste estimado",
    "Parcial",
    "Sin precio",
    "Precio unitario",
    "Ver precios y enlaces a Cardmarket en Limitless",
  ],
  en: [
    "Estimated cost",
    "Partial",
    "Unpriced",
    "Unit price",
    "View prices and Cardmarket links on Limitless",
  ],
  ja: ["概算合計", "一部のみ", "価格不明", "単価", "Limitlessで価格とCardmarketへのリンクを表示"],
};

export function marketLink(id) {
  if (!/^[A-Z0-9]+-\d{3}$/.test(id)) return "";
  const lang = locale().slice(0, 2);
  const url = `https://onepiece.limitlesstcg.com/cards/${id}`;
  return `<a class="priceTag" data-price="${id}" href="${url}" target="_blank" rel="noopener noreferrer" title="${labels[lang][4]} · ${id}">Limitless</a>`;
}

export async function showPrices(counts, api) {
  const panel = document.querySelector("#prices");
  if (!Object.keys(counts).length) return;
  const lang = locale();
  const [estimate, partial, unavailable, unit, search] = labels[lang.slice(0, 2)];
  if (!pending || Date.now() >= expires) {
    expires = Infinity;
    pending = api("prices")
      .catch(() => null)
      .then((result) => {
        expires = Date.now() + (result && !result.partial ? 21600000 : 60000);
        return result;
      });
  }
  const data = await pending;
  if (!panel.isConnected) return;
  const cents = data?.cents || {};
  const format = new Intl.NumberFormat(lang, {
    style: "currency",
    currency: "USD",
    currencyDisplay: "narrowSymbol",
  });
  const money = (n) => format.format(n / 100);
  let total = 0,
    missing = 0;
  for (const [id, qty] of Object.entries(counts)) {
    if (cents[id]) total += cents[id] * qty;
    else missing += qty;
  }
  const incomplete = missing || data?.partial;
  panel.textContent = total ? money(total) + (incomplete ? " · " + partial : "") : unavailable;
  panel.title = [estimate, panel.textContent, "OPTCG API · USD", missing ? unavailable + " × " + missing : ""]
    .filter(Boolean)
    .join(" · ");
  panel.setAttribute("aria-label", panel.title);

  for (const link of document.querySelectorAll("#list [data-price]")) {
    const id = link.dataset.price;
    const price = cents[id];
    if (price) link.textContent = money(price);
    link.title = [price ? unit + " " + money(price) + " · OPTCG API · USD" : unavailable, search, id].join(
      " · ",
    );
    link.setAttribute("aria-label", link.title);
  }
}
