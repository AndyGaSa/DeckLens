import { showPrices, marketLink } from "./prices.js?v=4";
import { selection, rectify } from "./quad.js?v=22";
import { tr, locale, initLanguage } from "./language.js?v=26";
const $ = (s) => document.querySelector(s),
  root = $("#root"),
  modal = $("#dialog");
const paths = {
  scan: "M3 9V5q0-2 2-2h4m6 0h4q2 0 2 2v4M3 15v4q0 2 2 2h4m6 0h4q2 0 2-2v-4M2 12h20",
  cup: "M7 3h10v7a5 5 0 0 1-10 0zM7 5H3q0 7 4 7m10-7h4q0 7-4 7m-5 3v5m-4 1h8",
  bookmark: "M6 3H18Q19 3 19 5V21L12 16L5 21V5Q5 3 6 3Z",
  help: "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3q-1 .4-1 2m0 3h.01",
  upload: "M12 16V3m-5 5 5-5 5 5M4 14v5q0 2 2 2h12q2 0 2-2v-5",
  x: "M3 3h5l13 18h-5zM21 3l-7.5 8M3 21l7.5-8",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  back: "M20 12H4m6-6-6 6 6 6",
  close: "M6 6l12 12M6 18 18 6",
  copy: "M9 9h12v12H9zM5 15H3V3h12v2",
  download: "M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5",
  plus: "M4 12h16M12 4v16",
  minus: "M5 12h14",
  image: "M3 4h18v16H3zM3 17l5-5 4 4 4-5 5 5M15 8a1 1 0 1 0 2 0a1 1 0 1 0-2 0",
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  external: "M13 4h7v7m0-7L10 14m-1-9H4v15h15v-5",
  share: "M12 16V3m-5 5 5-5 5 5M5 11H3v10h18V11h-2",
  check: "M4 12l5 5L20 6",
  rotate: "M4 10a8 8 0 1 1 1 7M4 4v6h6",
  eye: "M2 12q10-16 20 0Q12 28 2 12M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  trash: "M3 6h18M9 6V3h6v3m-10 0 2 15h10l2-15M10 10v7m4-7v7",
};
const icon = (k) =>
  '<svg class="ic" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  paths[k] +
  '"/></svg>';
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon)));
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const get = (k) => JSON.parse(localStorage.getItem("dl." + k) || "[]");
const put = (k, v) =>
  localStorage.setItem(
    "dl." + k,
    JSON.stringify(v, (key, value) => (["ticket", "suggestion"].includes(key) ? undefined : value)),
  );
let cards,
  feed,
  records = [],
  deck,
  tab = "X",
  saved = get("saved"),
  seq = 0,
  timer;
const card = (id) => cards[id] || { name: id || tr("Sin líder"), color: "", key: id };
const art = (id) => "/card/" + encodeURIComponent(card(id).key);
const leader = (id) => card(id).kind === "Leader";
// Backend supplies the limit from the same rule used by scanning and publishing.
// The verified exceptions below are also available on offline/older catalogs.
const copyLimit = (id) =>
  card(id).copyLimit ??
  (leader(id) ? 1 : ["OP01-075", "OP08-072", "OP16-042", "OP18-093"].includes(id) ? 50 : 4);
const validLimits = (obj) => Object.entries(obj).every(([id, n]) => n <= copyLimit(id));
const remainingCopies = (id, except) =>
  copyLimit(id) -
  deck.items.filter((c) => c !== except && !c.excluded && c.id === id).reduce((n, c) => n + c.qty, 0);
function limitLoadedItems(items) {
  // Old saved scans may predate the rule; preserve excess groups for review.
  const used = {};
  for (const c of [...items].sort(
    (a, b) => Number(Boolean(a.review)) - Number(Boolean(b.review)) || (b.matches || 0) - (a.matches || 0),
  )) {
    if (c.excluded) continue;
    const available = copyLimit(c.id) - (used[c.id] || 0);
    if (c.qty > available) {
      c.rawQty = c.rawQty ?? c.qty;
      c.review = true;
      c.reason = "Límite de copias por código";
      if (available > 0) c.qty = available;
      else c.excluded = true;
    }
    if (!c.excluded) used[c.id] = (used[c.id] || 0) + c.qty;
  }
}
function copyLimitNotice() {
  toast(tr("Esta carta ya alcanza el máximo de copias."));
}

const dots = (id) =>
  '<span class="dots">' +
  (card(id).color || "")
    .split(" ")
    .map(
      (c) =>
        '<i class="dot" style="background:' +
        ({
          Red: "#ea5657",
          Green: "#38b37a",
          Purple: "#9864df",
          Blue: "#4196e3",
          Yellow: "#f8c943",
          Black: "#26313e",
        }[c] || "#ddd") +
        '"></i>',
    )
    .join("") +
  "</span>";
const date = (s) =>
  s
    ? new Date(s).toLocaleDateString(locale(), {
        day: "numeric",
        month: "short",
      })
    : "";
const counts = (items) =>
  items
    .filter((x) => !x.excluded)
    .reduce((a, c) => {
      a[c.id] = (a[c.id] || 0) + c.qty;
      return a;
    }, {});
const rows = (obj) => Object.entries(obj).sort(([a], [b]) => Number(leader(b)) - Number(leader(a)));
const txt = (obj) =>
  rows(obj)
    .map(([id, q]) => q + "x" + id)
    .join("\n");
const total = (obj) => rows(obj).reduce((n, [id, q]) => n + (leader(id) ? 0 : q), 0);
const complete = (obj) => {
  const leaders = Object.keys(obj).filter(leader);
  return total(obj) === 50 && leaders.length === 1 && obj[leaders[0]] === 1 && validLimits(obj);
};
const fromList = (obj) => rows(obj).map(([id, qty]) => ({ id, qty }));
const btn = (a, k, t) =>
  '<button class="icon" data-a="' + a + '" title="' + t + '" aria-label="' + t + '">' + icon(k) + "</button>";
function toast(s) {
  clearTimeout(timer);
  $("#toast").textContent = s;
  $("#toast").style.display = "block";
  timer = setTimeout(() => ($("#toast").style.display = "none"), 4200);
}
async function api(url, body) {
  const secret = /^(scan\?|read$|learning(?:\/forget)?$)/.test(url) ? learningKey() : null;
  const auth = secret ? { "X-DeckLens-Key": secret } : {};
  if (url === "read" || url === "community/review") {
    const key = publicKey(url === "read" && body?.share_public);
    if (key) auth["X-DeckLens-Publisher"] = key;
  }
  const res = await fetch(
    "/api/" + url,
    body
      ? {
          method: "POST",
          ...(url === "community/review" ? { keepalive: true } : {}),
          ...(body instanceof FormData
            ? { body, headers: auth }
            : {
                body: JSON.stringify(body),
                headers: { ...auth, "Content-Type": "application/json" },
              }),
        }
      : {},
  );
  if (!res.ok) {
    const msg = await res.json().catch(() => ({}));
    const error = Error(
      typeof msg.detail === "string" ? tr(msg.detail) : tr("No se pudo completar la operación."),
    );
    error.status = res.status;
    throw error;
  }
  return res.json();
}
function dialog(title, body) {
  modal.innerHTML =
    '<div class="between"><h2>' +
    esc(title) +
    "</h2>" +
    btn("close", "close", tr("Cerrar")) +
    "</div>" +
    body;
  if (!modal.open) modal.showModal();
}
modal.onclick = (e) => {
  if (
    e.target.closest("[data-a=close]") ||
    (e.target === modal && e.clientX < modal.getBoundingClientRect().left)
  )
    modal.close();
};
$("#help").onclick = () =>
  dialog(
    tr("Cómo funciona"),
    `<p><b>${tr("1. Sube una imagen o pega un enlace de X.")}</b> ${tr("El escáner busca las cartas en la foto, incluso con el mazo girado. En capturas digitales intenta leer también los códigos y las cantidades.")}</p><p><b>${tr("2. Revisa las copias.")}</b> ${tr("Pulsa la imagen para ampliar la carta o el nombre para corregirla. Las cartas de otro color quedan apartadas si se detecta un líder. Los dados, reflejos, premios y cartas tapadas pueden requerir corrección.")}</p><p><b>${tr("3. Copia o descarga.")}</b> ${tr("El TXT combina artes del mismo código y coloca el líder primero. También puedes guardar tu lista en este navegador.")}</p>`,
  );
$("#about").onclick = () => {
  dialog(
    tr("Datos y privacidad"),
    `<p>${tr("Al ampliar una carta, el servidor consulta su código en Bandai u OPTCG API. Contamos los escaneos con resultados sin guardar el contenido del mazo en el contador.")}</p><p>${tr("El servidor que ejecuta DeckLens procesa tu foto en memoria con OpenCV, MobileNetV2 y FAISS. No la envía a un servicio de IA. Los mazos que guardas permanecen en este navegador.")}</p><p>${tr("Los enlaces públicos se consultan a través de FxTwitter o VxTwitter y las imágenes de X se almacenan en el servidor. El catálogo procede de OPTCG API y Bandai. Listas del metajuego de")} <a href="https://gumgum.gg" target="_blank" rel="noopener"><b>GumGum.gg ↗</b></a>.</p><p>${tr("Proyecto de aficionados sin afiliación oficial. Las ilustraciones y fotografías pertenecen a sus titulares. Las listas de ejemplo tienen una transcripción manual separada del análisis automático.")}</p><p>${privacy()}</p>${learningKey() ? `<button class="ghost" id="forget">${tr("Borrar mis aportaciones")}</button>` : ""}`,
  );
  if ($("#forget"))
    $("#forget").onclick = async (e) => {
      if (!confirm(tr("¿Borrar todas las aportaciones de este navegador?"))) return;
      e.target.disabled = true;
      try {
        await api("learning/forget", {});
        localStorage.removeItem("dl.learnKey");
        for (const b of [deck, ...builds])
          for (const item of [
            ...(b?.items || []),
            ...(b?.scan?.items || []),
            ...(b?.scan?.missingFronts || []),
          ])
            delete item.suggestion;
        modal.close();
        if ($("#list")) update();
        toast(tr("Aportaciones borradas"));
      } catch (error) {
        e.target.disabled = false;
        toast(error.message);
      }
    };
};
function demo() {
  const examples = feed.posts.filter((d) => d.scan?.items?.some((c) => c.quad) && d.file && d.scan_key);
  return examples.find((d) => d.scan.mode === "photo") || examples[0];
}
function hero() {
  return `<section class="hero"><div>
<div class="eyebrow">One Piece Card Game</div>
<h1>${tr("Tu mazo, en")} <em>TXT.</em></h1>
<p>${tr("Convierte una foto o captura de tu mazo en una lista para importar al simulador.")}</p>
<div class="actions"><button class="primary" data-a="upload">${icon("upload")}${tr("Subir imagen")}</button><button class="ghost" data-a="link">${icon("x")}${tr("Pegar enlace de X")}</button></div>
<div class="hint">${tr("O arrastra aquí una imagen · JPG, PNG o WebP")}</div>${demo() ? `<button class="demo" data-a="demo">${tr("Probar con un ejemplo")} ${icon("arrow")}</button>` : ""}</div></section>`;
}
function tile(d, i) {
  const list = d.manual?.deck || d.deck;
  const id = d.manual?.leader || d.leader,
    name = card(id).name,
    photo = d.file && d.scan?.mode !== "digital",
    win = d.place === "Ganador";
  const cover = d.file
    ? `<img loading="lazy" alt="${tr("Mazo de")} ${esc(d.author)}" class="${d.scan?.rotation === 1 ? "rotated" : "vertical"}" src="/photo/${esc(d.file)}?small=true">`
    : `<div class="fan">${[
        ...Object.keys(d.deck)
          .filter((k) => k !== id)
          .slice(0, 2),
        id,
      ]
        .map((k) => '<img loading="lazy" src="' + art(k) + '" alt="">')
        .join("")}</div>`;
  return `<article class="tile" data-i="${i}" tabindex="0" role="link" aria-label="Abrir ${esc(name)}">
 <div class="cover">${cover}<div class="badges"><span class="badge ${win ? "win" : ""}">${win ? icon("cup") : ""}${esc(tr(d.place))}</span>${d.file ? `<span class="badge type">${icon(photo ? "image" : "grid")}${photo ? tr("Foto") : tr("Captura")}</span>` : ""}</div></div>
 <div class="details"><div class="between"><h3 class="row">${esc(name)} ${dots(id)}</h3>${btn("quick", "copy", tr("Copiar lista TXT"))}</div>
 <div class="gray">${esc(tr(d.manual ? "Revisión manual de la comunidad" : d.event))}${total(list) !== 50 ? " · " + total(list) + "/50" : ""}</div>
 <div class="profile">${d.file ? icon("x") + " @" : ""}${esc(d.savedId ? tr("Guardado") : d.author || tr("Anónimo"))}<span class="spacer"></span><small>${date(d.post?.date || d.date)}</small>${icon("arrow")}</div></div></article>`;
}
function gallery(list) {
  records = list;
  return list.length
    ? '<div class="grid">' + list.map(tile).join("") + "</div>"
    : `<div class="empty">${tr("No hay mazos para esta búsqueda.")}</div>`;
}
function home() {
  root.innerHTML =
    hero() +
    '<div id="community"></div>' +
    `<div class="between title"><h2 class="row">${icon("cup")}${tr("Mazos de torneo")}</h2><a class="more" href="#torneos">${tr("Ver todos")} ${icon("arrow")}</a></div>` +
    gallery([...feed.posts].sort((a, b) => (b.place === "Ganador") - (a.place === "Ganador")).slice(0, 3));
  const target = $("#community");
  api("stats")
    .then((data) => {
      if (!data || !target.isConnected) return;
      target.innerHTML = `<span><b>${data.scans.toLocaleString(locale())}</b> ${tr("escaneos con resultados")}</span><span><b>${data.corrections.toLocaleString(locale())}</b> ${tr("correcciones activas")}</span>`;
    })
    .catch(() => {});
}
function metaDecks() {
  return feed.meta.map((m) => ({
    ...m,
    leader: m.leader_id,
    place: m.placement === 1 ? "Ganador" : "Top " + m.placement,
    event: (m.event_name || m.tournament_type) + " · " + m.country,
    source: "GumGum",
  }));
}
function tournaments() {
  root.innerHTML = `<div class="between"><h1>${tr("Torneos")}</h1><button class="primary" data-a="link">${icon("x")}${tr("Importar de X")}</button></div>
 <div class="tabs">${["X", "GumGum"].map((t) => '<button data-tab="' + t + '" class="' + (tab === t ? "on" : "") + '">' + (t === "X" ? tr("Publicaciones de X") : "Meta · GumGum") + "</button>").join("")}</div>
 <div class="between"><span class="gray">${tab === "X" ? tr("Ejemplos revisados, aportes públicos e importaciones de este navegador.") : tr("Listas públicas recientes de GumGum.gg.")}</span><button class="smallbtn" data-a="${tab === "X" ? "profiles" : "refresh"}">${icon("rotate")}${tab === "X" ? tr("Consultar perfiles") : tr("Actualizar")}</button></div>
 <div class="filters"><input id="query" type="search" placeholder="${tr("Buscar líder, jugador o evento…")}" aria-label="${tr("Buscar mazos")}"><select id="rank" aria-label="${tr("Resultado")}"><option>${tr("Todos los resultados")}</option><option value="Ganador">${tr("Ganador")}</option><option>Top 8</option><option>Top 32</option><option>Top 64</option><option value="Comunidad">${tr("Comunidad")}</option><option value="Construcción">${tr("Construcción")}</option></select>${tab === "X" ? `<select id="kind" aria-label="${tr("Formato")}"><option>${tr("Todos los formatos")}</option><option>${tr("Fotos")}</option><option>${tr("Capturas")}</option></select>` : ""}</div>
 <div id="gallery"></div>`;
  function filter() {
    let list =
        tab === "X"
          ? [...feed.posts, ...get("imported")]
              .filter((d, i, all) => all.findIndex((r) => r.file === d.file) === i)
              .sort((a, b) => Date.parse(b.post?.date) - Date.parse(a.post?.date))
          : metaDecks(),
      q = $("#query").value.toLowerCase(),
      r = $("#rank").selectedIndex,
      f = $("#kind")?.selectedIndex;
    $("#gallery").innerHTML = gallery(
      list.filter(
        (d) =>
          (!r || d.place === $("#rank").value) &&
          (!f || d.scan?.mode === (f === 1 ? "photo" : "digital")) &&
          [
            d.author,
            d.event,
            tr(d.event),
            d.manual?.leader || d.leader,
            card(d.manual?.leader || d.leader).name,
          ]
            .join(" ")
            .toLowerCase()
            .includes(q),
      ),
    );
  }
  root.querySelector(".filters").oninput = filter;
  filter();
}
const visitEvents = new Set();
function visitStage(event) {
  if (event === "attempts" && !visitEvents.has("opens")) visitStage("opens");
  if (visitEvents.has(event)) return;
  visitEvents.add(event);
  let source;
  if (event === "opens") {
    try {
      const host = new URL(document.referrer).hostname;
      source = ["x.com", "www.x.com", "twitter.com", "www.twitter.com", "t.co"].includes(host)
        ? "x"
        : host === "github.com"
          ? "github"
          : host === location.hostname
            ? "direct"
            : "other";
    } catch {
      source = "direct";
    }
  }
  fetch("/api/activity/event", {
    method: "POST",
    keepalive: true,
    credentials: "omit",
    referrerPolicy: "no-referrer",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ event, source }),
  }).catch(() => {});
}
function activityView() {
  root.innerHTML = `<div class="title"><h1>${tr("Estadísticas")}</h1>
    <p class="gray">${tr("Uso de DeckLens por día. Las aperturas no son personas únicas.")}</p></div>
    <div id="activityReport" class="panel" role="status">${tr("Cargando estadísticas…")}</div>`;
  const panel = $("#activityReport");
  const fields = [
    ["opens", "Aperturas de la web"],
    ["attempts", "Empezaron un escaneo"],
    ["results", "Obtuvieron un resultado"],
    ["exports", "Copiaron o descargaron TXT"],
  ];
  api("activity")
    .then((data) => {
      if (!panel.isConnected) return;
      const available = data.days.filter((d) => !data.started || d.day >= data.started);
      const total = (key, n) => available.slice(-n).reduce((sum, d) => sum + (d[key] || 0), 0);
      const num = (n) => n.toLocaleString(locale());
      const date = (d) =>
        new Date(d + "T12:00:00Z").toLocaleDateString(locale(), {
          weekday: "short",
          month: "short",
          day: "numeric",
          timeZone: "UTC",
        });
      const percentage = (n, denominator) => (denominator ? `${Math.round((n * 100) / denominator)}%` : "—");
      const signals = [
        ["partial", "Resultado incompleto"],
        ["empty", "Sin cartas detectadas"],
        ["error_import", "Problema al importar X"],
        ["error_file", "Archivo no válido"],
        ["error_busy", "Servidor ocupado"],
        ["error_other", "Otro error"],
      ];
      const sources = [
        ["from_x", "X"],
        ["from_github", "GitHub"],
        ["from_direct", "Directo o sin origen"],
        ["from_other", "Otros"],
      ];
      panel.innerHTML = `
      <div class="activity-grid">${fields.map(([key, label], i) => `<section><b>${num(total(key, 7))}</b><span>${tr(label)}</span><small>${i ? percentage(total(key, 7), total(fields[i - 1][0], 7)) + " · " + tr("del paso anterior") : tr("Últimos 7 días")} · ${tr("Hoy")}: ${num(total(key, 1))}</small></section>`).join("")}</div>
      <p class="small">${data.started ? tr("Datos desde") + " " + esc(date(data.started)) : tr("El registro empieza ahora.")} · UTC. ${tr("El trabajo automático no cuenta como uso.")}</p>
      <div class="activity-grid activity-breakdown">
        <section><h2>${tr("Dónde se atascan")}</h2><ul>${signals.map(([k, label]) => `<li>${tr(label)}: <strong>${num(total(k, 7))}</strong></li>`).join("")}</ul></section>
        <section><h2>${tr("De dónde llegan")}</h2><ul>${sources.map(([k, label]) => `<li>${tr(label)}: <strong>${num(total(k, 7))}</strong></li>`).join("")}</ul><p class="small">${tr("Nuevos mazos compartidos")}: ${num(total("shared", 7))} · ${tr("Correcciones aportadas")}: ${num(total("labels", 7))}</p></section>
      </div>
      <div class="activity-table"><table><caption>${tr("Actividad de los últimos 14 días")}</caption><thead><tr><th scope="col">${tr("Día")}</th>${fields.map(([, label]) => `<th scope="col">${tr(label)}</th>`).join("")}</tr></thead><tbody>${available
        .slice()
        .reverse()
        .map(
          (d) =>
            `<tr><th scope="row">${esc(date(d.day))}</th>${fields.map(([k]) => `<td>${num(d[k])}</td>`).join("")}</tr>`,
        )
        .join("")}</tbody></table></div>`;
      const edits = [
        ["lists", "Listas editadas"],
        ["added", "Códigos añadidos"],
        ["removed", "Códigos retirados"],
        ["raised", "Cantidades aumentadas"],
        ["lowered", "Cantidades reducidas"],
      ];
      function transitions(mode) {
        const pairs = [];
        for (let a = 1; a <= 4; a++)
          for (let b = 1; b <= 4; b++) {
            const n = total(`edit_${mode}_${a}_${b}`, 7);
            if (a !== b && n) pairs.push({ a, b, n });
          }
        const separate = total("edit_" + mode + "_separate", 7);
        if (!pairs.length && !separate) return "";
        return `<h3>${tr("Detectadas → finales")}</h3><ul>${pairs
          .sort((x, y) => y.n - x.n)
          .map(({ a, b, n }) => `<li>${a} → ${b} · <strong>${num(n)}</strong></li>`)
          .join("")}</ul>
        ${separate ? `<p>${tr("Aumentos con copias separadas")} · ${num(separate)}</p>` : ""}`;
      }
      panel.insertAdjacentHTML(
        "beforeend",
        `<h2>${tr("Cambios de la comunidad · 7 días")}</h2>
      <p class="small">${tr("Correcciones contabilizadas automáticamente. Pueden incluir ajustes de mazo.")}</p>
      <div class="activity-grid activity-breakdown">${["photo", "digital"]
        .map(
          (mode) =>
            `<section><h2>${tr(mode === "photo" ? "Foto del mazo" : "Captura digital")}</h2>
        <ul>${edits.map(([key, label]) => `<li>${tr(label)} · <strong>${num(total("edit_" + mode + "_" + key, 7) || 0)}</strong></li>`).join("")}</ul>${transitions(mode)}</section>`,
        )
        .join("")}</div>`,
      );
      if (data.quantity) {
        const q = data.quantity;
        const reasons = {
          sources: "Faltan fuentes independientes.",
          split: "Faltan fotos independientes o variedad de cantidades.",
          evidence: "Faltan mejoras verificadas.",
          regression: "Se descartó el ajuste por una predicción incorrecta.",
          ready: "Sugerencias activas. Tú decides si aplicarlas.",
        };
        panel.insertAdjacentHTML(
          "beforeend",
          `<section class="panel activity-worker">
        <h2>${tr("Conteo de pilas físicas")}</h2><p>${tr(reasons[q.status])}</p>
        <p>${tr("Fuentes independientes")} · ${num(q.authors)}/${num(q.minAuthors)}
        <br>${tr("Fotos de entrenamiento")} · ${num(q.training)}/${num(q.minTraining)}
        <br>${tr("Fotos de validación")} · ${num(q.validation)}/${num(q.minValidation)}
        <br>${tr("Mejoras verificadas")} · ${num(q.improvements)}/${num(q.minImprovements)}</p>
        <p class="small">${tr("Los mínimos se aplican tras separar fuentes y cartas. Los cambios anónimos no entrenan el modelo.")}</p></section>`,
        );
      }
      if (data.catalogSync) {
        const c = data.catalogSync;
        panel.insertAdjacentHTML(
          "beforeend",
          `<section class="panel activity-worker">
        <h2>${tr("Catálogo oficial")}</h2>
        <p>${tr("Última comprobación completa")} · ${c.lastDiscovery ? esc(new Date(c.lastDiscovery * 1000).toLocaleString(locale())) : "—"}</p>
        <p>${tr("Imágenes nuevas indexadas")} · ${num(c.images || 0)} · ${tr("Pendientes")} · ${num(c.pending || 0)} · ${tr("Errores")} · ${num(c.errors || 0)}</p>
      </section>`,
        );
      }
      if (data.worker) {
        const w = data.worker;
        const d = w.development;
        if (d)
          panel.insertAdjacentHTML(
            "beforeend",
            `<section class="panel activity-worker">
        <h2>${tr("Fotos de desarrollo de X")}</h2>
        <p>${tr("Evaluadas")} · ${num(d.checked + d.verified)}/${num(d.total)}
        <br>${tr("Con regiones utilizables")} · ${num(d.verified)}
        <br>${tr("Pendientes de reintento")} · ${num(d.retry)}</p>
        <p class="small">${tr("Se comprueban enlaces directos aunque falle la consulta de perfiles.")}</p></section>`,
          );
        panel.insertAdjacentHTML(
          "beforeend",
          `<section class="panel activity-worker"><h2>${tr("Aprendizaje en segundo plano")}</h2><p>${tr("Fuentes verificadas")}: ${num(w.verified)} · ${tr("Enlaces pendientes")}: ${num(w.pending)}</p><p>${tr("Ejemplos utilizables")}: ${num(w.samples)} · ${tr("Ajuste validado")}: ${tr((data.quantity ? data.quantity.status === "ready" : w.promoted) ? "Sí" : "Todavía no")}</p><p class="small">${w.enabled ? tr("Activado en ratos libres") : tr("Desactivado")}${w.last_run ? " · " + tr("Último ciclo") + ": " + esc(new Date(w.last_run * 1000).toLocaleString(locale())) : ""}${w.source_available === false ? " · " + tr("X no respondió en la última comprobación") : ""}</p>${w.quality?.photos ? `<h3>${tr("Pruebas con fotos de referencia")}</h3><p>${num(w.quality.exact)}/${num(w.quality.photos)} ${tr("listas exactas")}. ${tr("Códigos omitidos")}: ${num(w.quality.missing_codes)} · ${tr("Códigos de más")}: ${num(w.quality.extra_codes)} · ${tr("Cantidades erróneas")}: ${num(w.quality.wrong_counts)}.</p><p class="small">${tr("Son fotos conocidas, no una prueba con mazos nuevos.")}</p>` : ""}</section>`,
        );
      }
    })
    .catch((e) => {
      if (panel.isConnected) panel.textContent = e.message;
    });
}
function route() {
  seq++;
  window.scrollTo(0, 0);
  const h = location.hash || "#inicio";
  document.querySelectorAll("#navlinks a").forEach((a) => a.classList.toggle("active", a.hash === h));
  if (h.startsWith("#mazo/")) {
    const entry = feed.posts.find((x) => x.file === h.slice(6) + ".jpg");
    if (entry) {
      history.replaceState(null, "", "/#torneos");
      tournaments();
      return openDeck(entry);
    }
    const current = seq;
    const slug = h.slice(6);
    if (!/^\d{10,22}-[0-3]$/.test(slug)) return tournaments();
    root.innerHTML = '<div class="loading"><span class="spinner"></span></div>';
    api("shared/" + slug)
      .then((entry) => {
        if (seq !== current) return;
        if (!feed.posts.some((x) => x.file === entry.file)) feed.posts.push(entry);
        history.replaceState(null, "", "/#torneos");
        tournaments();
        openDeck(entry);
      })
      .catch(() => {
        if (seq !== current) return;
        toast(tr("Este mazo público ya no está disponible."));
        tournaments();
      });
    return;
  }
  if (h === "#estadisticas") activityView();
  else if (h === "#torneos") tournaments();
  else if (h === "#guardados")
    root.innerHTML =
      `<h1>${tr("Guardados")}</h1><p class="gray" style="margin:12px 0 24px">${tr("Tus listas se guardan en este navegador.")}</p>` +
      (saved.length
        ? gallery(saved)
        : `<div class="empty"><h2>${tr("Aún no hay mazos guardados")}</h2><a href="#inicio" class="btn primary">${tr("Escanear un mazo")}</a></div>`);
  else if (h === "#lista" && deck) editor();
  else home();
}
function publicKey(create = false) {
  try {
    let key = localStorage.getItem("dl.publisherKey");
    if (!key && create) {
      key = Array.from(crypto.getRandomValues(new Uint8Array(32)), (v) =>
        v.toString(16).padStart(2, "0"),
      ).join("");
      localStorage.setItem("dl.publisherKey", key);
    }
    return key;
  } catch {
    return null;
  }
}
function mergePublic(data) {
  if (!data?.entries?.length) return;
  if (data.canReview && publicKey()) {
    const own = [data.entries[0].post.id, ...get("publicOwned")];
    put("publicOwned", [...new Set(own)].slice(0, 120));
  }
  for (const entry of data.entries) {
    if (!entry.leader && !entry.manual) continue;
    if (
      entry.manual &&
      feed.posts.some((e) => e.file === entry.file && e.manual?.version > entry.manual.version)
    )
      continue;
    const i = feed.posts.findIndex((other) => other.file === entry.file);
    if (i < 0) feed.posts.push(entry);
    else if (feed.posts[i].community) feed.posts[i] = entry;
  }
}
function publicDeck(entry, live, publicEdit = true) {
  if (!entry.community || entry.publicView) return entry;
  const original = entry.items.map((c, publicIndex) => {
    const current = live?.items.find(
      (l) => c.id === l.id && c.qty === l.qty && c.quad && JSON.stringify(c.quad) === JSON.stringify(l.quad),
    );
    return { ...current, ...c, publicIndex };
  });
  const corrected = entry.manual?.groups.map((g) => {
    const group = original[g.index];
    return {
      ...group,
      publicIndex: g.index,
      id: g.code,
      qty: g.qty,
      key: card(g.code).key,
      excluded: false,
      review: false,
      suggestion: undefined,
    };
  });
  return {
    ...entry,
    publicView: true,
    publicEdit,
    event: entry.manual ? "Revisión manual de la comunidad" : entry.event,
    leader: entry.manual?.leader || entry.leader,
    raw: !corrected,
    items: structuredClone(corrected || original),
    scan: { ...entry.scan, items: original },
    deck: entry.manual?.deck || entry.deck,
    reference: entry.manual?.deck,
    reviewedItems: corrected,
  };
}
let builds = [];
function openDeck(d, group) {
  d = publicDeck(d);
  builds = (
    group ||
    (d.post
      ? [...feed.posts, ...get("imported")]
          .filter((x) => x.post?.id === d.post.id)
          .filter((x, i, entries) => entries.findIndex((y) => y.file === x.file) === i)
      : [])
  ).map((b) => publicDeck(b));
  deck = structuredClone(d);
  deck.items = deck.items || fromList(deck.deck);
  if (ownsPublicReview(deck)) {
    const draft = get("pendingReviews").find(
      (r) => r.file === deck.file && r.version === (deck.manual?.version || 0),
    );
    if (draft) {
      deck.items = draft.items;
      deck.rotation = draft.rotation;
      deck.localEdits = true;
      queuePublicReview();
    }
  }
  limitLoadedItems(deck.items);
  deck.rotation = deck.rotation ?? deck.scan?.rotation ?? 0;
  if (location.hash !== "#lista") location.hash = "lista";
  else route();
}
function linkDialog(value = "") {
  dialog(
    tr("Importar de X"),
    `<p>${tr("Usa un post público. Se analizarán todas las imágenes. Si hay varios mazos, podrás elegir cada uno por separado.")}</p><form><label for="url">${tr("Enlace de la publicación")}</label><input id="url" required type="url" value="${esc(value)}" placeholder="${tr("https://x.com/usuario/status/…")}"><label class="share-public"><input type="checkbox" id="sharePublic" checked> <span>${tr("Compartir en Torneos. Las correcciones del mazo se guardarán para todos.")}</span></label><button class="primary" id="analyzePost">${tr("Analizar publicación")}</button></form><small>${tr("La lectura de X depende de servicios públicos. Si falla, sube la captura.")}</small>`,
  );
  $("#url").focus();
  $("#sharePublic").onchange = () => {
    $("#analyzePost").textContent = tr($("#sharePublic").checked ? "Analizar y compartir" : "Solo analizar");
  };
  $("#sharePublic").onchange();
  modal.querySelector("form").onsubmit = (e) => {
    e.preventDefault();
    const url = $("#url").value.trim();
    const sharePublic = $("#sharePublic").checked;
    modal.close();
    analyze(null, url, "auto", sharePublic);
  };
}
let scanProgress;
function showProgress(scan) {
  const title = tr(scan.stage);
  root.innerHTML = `<div class="loading scan-progress">
    <div class="shuffle" aria-hidden="true"><i></i><i></i><i></i></div>
    <h2 role="status">${title}</h2>
    ${feed.prints ? `<p>${tr("Catálogo")} · ${feed.prints.toLocaleString(locale())} ${tr("imágenes de referencia")}</p>` : ""}
    <div class="scan-track" role="progressbar" aria-label="${tr("Progreso estimado")}"><span></span></div>
    <div class="scan-stats"><span></span><time></time></div>
    <button data-a="cancel">${tr("Cancelar")}</button></div>`;
  updateProgress(scan);
}
function updateProgress(scan) {
  const seconds = (performance.now() - scan.start) / 1000;
  // The scan endpoint only reports completion. Slow down as the wait grows.
  const value = scan.done ? 100 : Math.floor(6 + (91 * seconds) / (seconds + scan.pace));
  const track = $(".scan-track");
  track.setAttribute("aria-valuenow", value);
  track.firstElementChild.style.width = value + "%";
  $(".scan-stats span").textContent = (scan.done ? "" : tr("Progreso estimado") + " · ") + value + "%";
  $(".scan-stats time").textContent = Math.floor(seconds) + " s";
}
async function analyze(file, url, mode = "auto", sharePublic = false) {
  const id = ++seq;
  visitStage("attempts");
  const scan = (scanProgress = {
    start: performance.now(),
    pace: (url ? 5 : 3) + Math.random(),
    stage: url ? "Leyendo las fotos de X" : "Buscando cartas",
  });
  showProgress(scan);
  const timer = setInterval(() => {
    if (seq !== id || !$(".scan-track")) clearInterval(timer);
    else updateProgress(scan);
  }, 250);
  window.scrollTo(0, 0);
  try {
    let data;

    if (file) {
      const form = new FormData();
      form.append("file", file);
      data = await api("scan?mode=" + mode, form);
    } else data = await api("read", { url, share_public: sharePublic });
    if (seq !== id) return;
    const { post: p, alternatives = [], shared, ...primary } = data;
    const readings = [primary, ...alternatives];
    if (readings.some((scan) => scan.items.some((item) => !cards[item.id]))) {
      try {
        scan.stage = "Actualizando el catálogo";
        $(".scan-progress h2").textContent = tr(scan.stage);
        cards = await api("catalog");
      } catch {
        /* Keep the last catalog. */
      }
      if (seq !== id) return;
    }
    if (readings.some((r) => r.items.some((c) => !c.excluded))) {
      visitStage("results");
      if (!readings.some((r) => complete(counts(r.items)))) visitStage("partial");
    } else visitStage("empty");
    mergePublic(shared);
    if (shared?.status === "added") toast(tr("Enlace añadido a Torneos."));
    if (shared?.status === "ineligible" || shared?.status === "unavailable")
      toast(tr("Escaneo disponible. El enlace no se añadió a Torneos."));
    const scans = [primary, ...alternatives].sort((a, b) => (a.file || "").localeCompare(b.file || ""));
    const builds = scans.map((scan, i) => {
      const build = makeBuild(scan, p, file, i, scans.length);
      const entry = shared?.entries.find((d) => d.file === scan.file);
      return entry && (!scan.kaizoku || entry.manual) ? publicDeck(entry, build, sharePublic) : build;
    });
    for (const entry of shared?.entries || []) {
      if (!builds.some((b) => b.file === entry.file)) builds.push(publicDeck(entry, undefined, sharePublic));
    }
    const imports = builds.filter((x) => x.post && !x.reference);
    if (imports.length) {
      try {
        put("imported", [...imports, ...get("imported").filter((x) => x.post?.id !== p.id)].slice(0, 35));
      } catch {
        toast(tr("No hay espacio en el navegador para el historial. Puedes descargar el TXT."));
      }
    }
    const selected = url?.match(/\/photo\/([1-4])/);
    scan.done = true;
    scan.stage = "Análisis completado";
    $(".scan-progress h2").textContent = tr(scan.stage);
    updateProgress(scan);
    await new Promise((resolve) => setTimeout(resolve, 250));
    if (seq !== id) return;
    openDeck(
      builds.find((x) => selected && x.file === p.id + "-" + (Number(selected[1]) - 1) + ".jpg") ||
        builds.find((x) => x.file === primary.file) ||
        builds[0],
      builds,
    );
  } catch (e) {
    if (id === seq) {
      visitStage(
        e.status === 429
          ? "error_busy"
          : url
            ? "error_import"
            : [413, 422].includes(e.status)
              ? "error_file"
              : "error_other",
      );
      route();
      toast(e.message);
    }
  } finally {
    clearInterval(timer);
  }
}
function makeBuild(data, p, file, i, n) {
  const obj = counts(data.items);
  const d = {
    scan: data,
    items: structuredClone(data.items),
    deck: obj,
    leader: Object.keys(obj).find(leader),
    file: data.file,
    post: p,
    raw: true,
    upload: file,
    place: p?.text.match(/\b(?:won|winner|champion|1st|ganador|victoria|win report)\b/i)
      ? "Ganador"
      : p?.text.match(/\btop\s*(\d{1,3})\b/i)?.[1]
        ? "Top " + p.text.match(/\btop\s*(\d{1,3})\b/i)[1]
        : "Importado",
    event: p?.text.split("\n")[0].slice(0, 70) || "Mi escaneo",
    author: p?.author,
    url: p ? "https://x.com/" + p.author + "/status/" + p.id : null,
  };
  if (p) {
    const ref = feed.posts.find((x) => x.post?.id === p.id && x.file === data.file);
    if (ref?.id && ref.scan_key) {
      d.reference = ref.deck;
      d.event = ref.event;
      d.place = ref.place;
      d.variant = ref.variant;
    } else if (n > 1) {
      d.variant = String.fromCharCode(65 + i);
      d.event += " · " + d.variant;
    }
  }
  return d;
}
function shareable(d) {
  return (
    /^\d{10,22}-[0-3]\.jpg$/.test(d.file || "") &&
    Boolean((d.community && (d.leader || d.manual)) || feed.posts.some((p) => p.file === d.file && p.leader))
  );
}
async function shareDeck(d) {
  if (!shareable(d)) return;
  if (ownsPublicReview(d) && reviewQueues.get(d.file)?.pending) {
    return toast(tr("Espera a que se guarde la revisión pública."));
  }
  const link = new URL("/mazo/" + d.file.slice(0, -4), location.origin).href;
  const title = card(d.manual?.leader || d.leader).name + " · DeckLens";
  // A share URL represents the public snapshot, not any private local edits.
  if (navigator.share) {
    try {
      await navigator.share({ title, text: tr("Mazo y lista TXT en DeckLens"), url: link });
      return;
    } catch (e) {
      if (e.name === "AbortError") return;
    }
  }
  try {
    await navigator.clipboard.writeText(link);
    toast(tr("Enlace del mazo copiado."));
  } catch {
    dialog(tr("Compartir mazo"), '<input readonly value="' + esc(link) + '">');
    modal.querySelector("input").select();
  }
}
function postContext(d) {
  if (!d.post) return "";
  const media = (d.post.media || (d.post.photos || []).map((p) => p.file)).filter(
    (name) => name !== d.file && /^\d{10,22}-[0-3]\.jpg$/.test(name),
  );
  if (!d.post.text && !media.length) return "";
  return `<details class="panel post-context" ${d.community ? "open" : ""}>
    <summary>${tr("Publicación de @")}${esc(d.author)}</summary>
    ${d.post.text ? `<p style="white-space:pre-line">${esc(d.post.text)}</p>` : ""}
    ${
      media.length
        ? `<div class="post-media">${media
            .map(
              (name, i) =>
                `<a href="/photo/${esc(name)}" target="_blank" rel="noopener noreferrer"
        aria-label="${tr("Ver foto del post")} ${i + 1}"><img loading="lazy"
        src="/photo/${esc(name)}?small=true" alt="${tr("Ver foto del post")} ${i + 1}"></a>`,
            )
            .join("")}</div>`
        : ""
    }
  </details>`;
}
function editor() {
  const d = deck,
    src = d.file ? "/photo/" + d.file : d.upload ? URL.createObjectURL(d.upload) : "";
  const ref = d.reference || (!d.upload && d.scan && d.id ? d.deck : null);
  root.innerHTML = `<div class="between"><button class="subtle" data-a="back">${icon("back")}${tr("Volver")}</button><div class="scan-sources"><button class="smallbtn" data-a="upload">${icon("upload")}${tr("Subir otra imagen")}</button><button class="smallbtn" data-a="link">${icon("x")}${tr("Pegar enlace de X")}</button></div><button class="smallbtn" data-a="new-scan">${icon("plus")}${tr("Nuevo escaneo")}</button></div>
 <div class="title editTitle"><h1 id="name"></h1><p class="gray">${esc(tr(d.event))} ${d.url ? `· <a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">${d.post ? "@" + esc(d.author) : "GumGum"} ${icon("external")}</a>` : ""}</p></div>
 ${builds.length > 1 ? `<div class="tabs variants" aria-label="${tr("Mazos de la publicación")}">${builds.map((b, i) => `<button data-build="${i}" class="${d.file === b.file ? "on" : ""}">${tr("Mazo")} ${esc(b.variant || i + 1)} · ${esc(card(b.leader).name)}</button>`).join("")}</div>` : ""}
 <div class="workspace"><section>
 ${
   src
     ? `<div class="panel visual"><div class="between"><b>${d.scan?.mode === "digital" ? tr("Captura digital") : tr("Foto del mazo")}</b><div class="row">${btn("rotate", "rotate", tr("Girar imagen"))}<button class="smallbtn" data-a="zoom">${icon("eye")}${tr("Ampliar")}</button></div></div><div id="canvas"></div><div id="cornerPreview"></div><div id="resolution"></div><div id="missingFronts"></div><button class="smallbtn" data-a="pick-front">${tr("Buscar en la foto")}</button>
 ${d.post ? `<div class="thumbs">${d.post.photos.map((p, i) => '<button data-photo="' + i + `" title="${tr("Analizar imagen")} ` + (i + 1) + '"><img alt="" src="/photo/' + p.file + '?small=true"></button>').join("")}</div><p class="small">${tr("Pulsa otra foto para analizarla por separado.")}</p>` : ""}
 ${d.upload ? `<div class="row"><select id="mode" aria-label="${tr("Tipo de imagen")}"><option value="auto">${tr("Automático")}</option><option value="photo">${tr("Foto de mesa")}</option><option value="digital">${tr("Captura digital")}</option><option value="corner">${tr("Captura ×N")}</option></select><button data-a="rescan">${tr("Reanalizar")}</button></div>` : ""}</div>`
     : '<div class="panel fanview" id="fanview"></div>'
 }
  ${postContext(d)}
 <div id="compare"></div></section>
 <section class="panel deck">
 ${ref ? `<div class="tabs"><button class="${!d.raw ? "on" : ""}" data-a="transcribed">${tr("Revisión manual")}</button><button class="${d.raw ? "on" : ""}" data-a="raw">${tr("Lectura automática")}</button></div>` : ""}
 <div class="between"><h2>${tr("Lista del mazo")}</h2><button class="smallbtn" data-a="add">${icon("plus")}${tr("Añadir")}</button></div>
 <div id="status"></div><div class="tools"><button class="primary" data-a="copy">${icon("copy")}${tr("Copiar")}</button><button data-a="download">${icon("download")}TXT</button><button data-a="save">${icon("bookmark")}${tr("Guardar")}</button>${shareable(d) ? `<button data-a="share" title="${tr("Compartir versión pública")}">${icon("share")}${tr("Compartir mazo")}</button>` : ""}${d.savedId ? btn("delete", "trash", tr("Eliminar lista")) : ""}</div>
 <div id="publicReview"></div><div id="list"></div></section></div>`;
  if (src) {
    const image = new Image();
    image.onload = () => {
      if (d !== deck || !$("#canvas")) return;
      d.image = image;
      const small = Math.max(image.naturalWidth, image.naturalHeight) < 1200;
      const res = $("#resolution");
      res.innerHTML = `<small>${image.naturalWidth} × ${image.naturalHeight} px</small>`;
      if (d.upload && Number.isInteger(d.scan?.cornerReview)) {
        $("#mode").value = "corner";
        res.insertAdjacentHTML(
          "beforeend",
          d.scan.cornerReview
            ? `<p>${tr("Cartas actualizadas por ×N")}: ${d.scan.cornerReview}. ${tr("Revisa las cantidades antes de exportar.")}</p>`
            : `<p>${tr("No se confirmaron cambios por ×N. Puedes corregir la lista manualmente.")}</p>`,
        );
      } else if (small && d.raw) {
        res.classList.add("low");
        res.insertAdjacentHTML(
          "beforeend",
          `<p>${tr("Con esta resolución pueden perderse cartas o copias.")} ${d.upload ? tr("Prueba el enlace de X para buscar la imagen original.") : tr("Si tienes una foto de mayor resolución, súbela para comparar.")}</p>
        <button class="smallbtn" data-a="new-scan-options">${icon("plus")}${tr("Nuevo escaneo")}</button>`,
        );
      }
      draw();
      if (d.upload && !d.file) URL.revokeObjectURL(src);
    };
    image.src = src;
  }
  update();
}
function showMissing(source) {
  const panel = $("#missingFronts");
  if (!panel) return;
  panel.replaceChildren();
  const suggestions = deck.scan?.missingFronts || [];
  suggestions.forEach((s, index) => {
    if (
      !Object.hasOwn(cards, s.id) ||
      deck.items.some((c) => c.id === s.id) ||
      deck.dismissedFronts?.includes(index)
    )
      return;
    let quad = s.quad;
    for (let n = (deck.rotation - (deck.scan.rotation || 0) + 4) % 4; n > 0; n--)
      quad = quad.map(([x, y]) => [1 - y, x]);
    const row = document.createElement("div");
    row.className = "row";
    const crop = document.createElement("canvas");
    const xs = quad.map((p) => p[0] * source.width),
      ys = quad.map((p) => p[1] * source.height);
    const left = Math.min(...xs),
      top = Math.min(...ys);
    crop.width = 120;
    crop.height = 168;
    const context = crop.getContext("2d");
    context.translate(60, 84);
    const turns = (deck.rotation - (deck.scan.rotation || 0) + 4) % 4;
    context.rotate((-turns * Math.PI) / 2);
    const w = turns % 2 ? 168 : 120,
      h = turns % 2 ? 120 : 168;
    context.drawImage(source, left, top, Math.max(...xs) - left, Math.max(...ys) - top, -w / 2, -h / 2, w, h);
    crop.style.width = "60px";
    crop.setAttribute("aria-label", tr("Tu imagen"));
    const review = document.createElement("button");
    review.className = "smallbtn";
    review.textContent = tr("Revisar") + " · " + card(s.id).name + " " + s.id;
    review.onclick = (event) => {
      event.stopPropagation();
      edit(-1, undefined, [s.id], { ...s, quad });
      $("#find").before(crop);
      crop.style.width = "96px";
      modal.addEventListener("close", draw, { once: true });
    };
    const skip = document.createElement("button");
    skip.className = "subtle";
    skip.textContent = tr("Descartar");
    skip.onclick = (event) => {
      event.stopPropagation();
      (deck.dismissedFronts ||= []).push(index);
      showMissing(source);
    };
    if (!panel.childElementCount) {
      const title = document.createElement("p");
      title.textContent = tr("¿Falta esta carta? Comprueba la imagen y elige las copias.");
      panel.append(title);
    }
    row.append(crop, review, skip);
    panel.append(row);
  });
}

let markedCard;
function draw() {
  const { image: im, rotation: r, items } = deck;
  if (!im || !$("#canvas")) return;
  const canvas = document.createElement("canvas"),
    s = Math.min(1, 2400 / Math.max(im.width, im.height));
  canvas.width = (r % 2 ? im.height : im.width) * s;
  canvas.height = (r % 2 ? im.width : im.height) * s;
  const ctx = canvas.getContext("2d");
  ctx.translate(canvas.width / 2, canvas.height / 2);
  ctx.rotate((r * Math.PI) / 2);
  ctx.drawImage(im, (-im.width * s) / 2, (-im.height * s) / 2, im.width * s, im.height * s);
  $("#canvas").replaceChildren(canvas);
  canvas.onclick = () => {
    markedCard = null;
    $("#canvas .marked")?.classList.remove("marked");
  };
  showMissing(canvas);
  items.forEach((c, i) => {
    if (!c.quad) return;
    const thumb = $(`[data-crop-thumb="${i}"]`);
    if (thumb) drawCardCrop(canvas, c.quad, thumb);
    const [x, y] = c.quad[0];
    const pin = document.createElement("button");
    pin.className = "pin" + (c.excluded ? " off" : "");
    pin.style.left = Math.min(94, Math.max(0, x * 100)) + "%";
    pin.style.top = Math.min(94, Math.max(0, y * 100)) + "%";
    pin.textContent = c.excluded ? "×" : c.qty;
    const label = document.createElement("span");
    label.className = "pinLabel";
    label.textContent = c.qty + "× " + card(c.id).name + " · " + c.id;
    pin.setAttribute("aria-label", label.textContent);
    label.style.left = Math.max(32, Math.min(68, x * 100)) + "%";
    label.style.top = Math.min(94, Math.max(0, y * 100)) + "%";
    if (y < 0.15) label.classList.add("belowPin");
    pin.onpointerenter = pin.onfocus = () => {
      $("#canvas .marked")?.classList.remove("marked");
      pin.classList.add("marked");
    };
    if (c === markedCard) pin.classList.add("marked");
    pin.onclick = () => previewCard(i, true);
    $("#canvas").append(pin, label);
  });
}

function learningKey() {
  try {
    return localStorage.getItem("dl.learnKey");
  } catch {
    return null;
  }
}
function privacy() {
  return (
    tr("Usamos estadísticas anónimas para mejorar el escáner.") +
    " " +
    tr(
      "Sumamos los cambios por tipo de imagen durante 90 días sin enviar códigos, fotos ni identificadores en estos informes. Las revisiones compartidas en Torneos son públicas. Puedes borrar aportaciones visuales anteriores desde este navegador.",
    )
  );
}
function hint(c) {
  const h = c?.suggestion;
  if (!h) return "";
  return tr(h.scope === "personal" ? "Tu corrección" : "Comunidad") + " · " + esc(h.code || h.qty + "×");
}
const reviewQueues = new Map();
function ownsPublicReview(d) {
  return d.community && d.publicEdit && publicKey() && get("publicOwned").includes(d.post.id);
}
function updatePublicReview() {
  const panel = $("#publicReview");
  if (!panel) return;
  panel.replaceChildren();
  if (!ownsPublicReview(deck)) {
    if (deck.community && deck.publicEdit)
      panel.textContent = tr("Solo quien compartió este mazo puede cambiarlo en Torneos.");
    return;
  }
  const message = reviewQueues.get(deck.file)?.message;
  const missing = !Object.keys(counts(deck.items)).some(leader);
  panel.innerHTML = `<p class="small" role="status">${esc(
    tr(
      missing
        ? "Falta el líder. Añádelo para publicar el mazo completo."
        : message || "Compartido en Torneos: tus correcciones se guardan automáticamente.",
    ),
  )}</p>
    ${missing ? `<button id="addLeader" class="smallbtn">${tr("Añadir líder")}</button>` : ""}`;
  if (missing)
    $("#addLeader").onclick = () =>
      edit(-1, undefined, Object.keys(cards).filter(leader).slice(0, 12), null, true);
}
function queuePublicReview() {
  const current = deck;
  current.localEdits = true;
  scheduleEdits(current);
  if (!ownsPublicReview(current)) return;
  try {
    put(
      "pendingReviews",
      [
        {
          file: current.file,
          items: current.items,
          rotation: current.rotation,
          version: current.manual?.version || 0,
        },
        ...get("pendingReviews").filter((r) => r.file !== current.file),
      ].slice(0, 12),
    );
  } catch {
    /* A local storage failure must not block a public save. */
  }
  const obj = counts(current.items);
  const legal = complete(obj);
  const state = reviewQueues.get(current.file) || {};
  reviewQueues.set(current.file, state);
  clearTimeout(state.timer);
  state.draft = legal
    ? {
        deck: current,
        groups: current.items
          .filter((c) => !c.excluded)
          .map((c) => ({
            code: c.id,
            qty: c.qty,
            index: c.publicIndex ?? null,
          })),
      }
    : null;
  state.message = legal
    ? "Guardando cambios en Torneos…"
    : "Los cambios se publicarán al tener un líder y 50 cartas con cantidades válidas.";
  if (legal) flushPublicReview(state);
  updatePublicReview();
}
async function flushPublicReview(state) {
  if (state.pending || !state.draft) return;
  const work = state.draft;
  const current = work.deck;
  state.draft = null;
  state.pending = true;
  let retry = false;
  try {
    const data = await api("community/review", {
      post_id: current.post.id,
      file: current.file,
      version: Math.max(current.manual?.version ?? 0, state.version ?? 0),
      groups: work.groups,
    });
    mergePublic(data);
    const updated = data.entries.find((x) => x.file === current.file);
    if (updated?.manual) {
      state.version = updated.manual.version;
      current.manual = updated.manual;
      try {
        const drafts = get("pendingReviews");
        const mine = drafts.find((r) => r.file === current.file);
        if (mine && mine.version < updated.manual.version) {
          if (!state.draft && state.message === "Guardando cambios en Torneos…") {
            current.localEdits = false;
            put(
              "pendingReviews",
              drafts.filter((r) => r !== mine),
            );
          } else {
            mine.version = updated.manual.version;
            put("pendingReviews", drafts);
          }
        }
      } catch {
        /* Server already acknowledged the revision. */
      }
      current.reviewedItems = publicDeck(updated).reviewedItems;
      current.reference = updated.manual.deck;
      current.leader = updated.manual.leader;
    }
    if (!state.draft && state.message === "Guardando cambios en Torneos…")
      state.message = "Revisión guardada para todos en Torneos.";
  } catch (error) {
    if (
      !state.draft &&
      state.message === "Guardando cambios en Torneos…" &&
      (!error.status || error.status >= 500) &&
      (work.retries || 0) < 2
    ) {
      retry = true;
      state.draft = { ...work, retries: (work.retries || 0) + 1 };
      state.timer = setTimeout(() => flushPublicReview(state), 1800);
    } else if (!state.draft && state.message === "Guardando cambios en Torneos…") {
      state.message = error.message;
    }
  } finally {
    state.pending = false;
    if (deck?.file === current.file) updatePublicReview();
    if (state.draft && !retry) flushPublicReview(state);
  }
}
let checkingRevision = false;
async function syncRevision() {
  const d = deck;
  if (
    checkingRevision ||
    document.hidden ||
    !d?.community ||
    location.hash !== "#lista" ||
    d.localEdits ||
    modal.open ||
    reviewQueues.get(d.file)?.pending
  )
    return;
  checkingRevision = true;
  try {
    const data = await api(
      "community/latest/" +
        d.post.id +
        "?file=" +
        encodeURIComponent(d.file) +
        "&version=" +
        (d.manual?.version || 0),
    );
    if (!data.entries.length || deck !== d || d.localEdits || modal.open || location.hash !== "#lista")
      return;
    mergePublic(data);
    const fresh = publicDeck(data.entries[0], undefined, d.publicEdit);
    const scroll = window.scrollY;
    deck = fresh;
    deck.rotation = fresh.scan.rotation || 0;
    builds = builds.map((b) => (b.file === fresh.file ? fresh : b));
    editor();
    window.scrollTo(0, scroll);
    toast(tr("Revisión actualizada desde Torneos."));
  } catch {
    /* Offline viewers retain their previous list. */
  } finally {
    checkingRevision = false;
  }
}
setInterval(syncRevision, 5000);
document.addEventListener("visibilitychange", syncRevision);
window.addEventListener("hashchange", () => setTimeout(syncRevision, 0));
// Only pristine local uploads can accept a batch. Edits always take precedence.
function cornerPreview() {
  const panel = $("#cornerPreview");
  const owner = deck;
  panel.replaceChildren();
  if (!owner.raw || !owner.scan || owner.cornerDismissed) return;
  function orient(item) {
    const copy = structuredClone(item);
    const turns = (owner.rotation - (owner.scan.rotation || 0) + 4) % 4;
    for (let k = 0; copy.quad && k < turns; k++) copy.quad = copy.quad.map(([x, y]) => [1 - y, x]);
    return copy;
  }
  const signature = (items) =>
    JSON.stringify(items.map((c) => [c.id, c.qty, !!c.excluded, !!c.quantityVerified]));
  if (owner.scan.cornerAuto) {
    const active = !owner.cornerUndone;
    const baseline = active ? owner.scan.items : owner.scan.cornerOriginal;
    if (signature(owner.items) !== signature(baseline)) return;
    panel.innerHTML = `<div class="corner-note"><strong>${tr(active ? "Lectura automática ×N aplicada" : "Lectura ×N deshecha")} · ${owner.scan.cornerAuto}</strong>
      <button class="smallbtn" id="undoCorner">${tr(active ? "Deshacer lectura ×N" : "Volver a aplicar ×N")}</button></div>`;
    $("#undoCorner").onclick = (e) => {
      e.stopPropagation();
      if (deck !== owner || signature(owner.items) !== signature(baseline)) return;
      owner.cornerUndone = active;
      owner.items = (active ? owner.scan.cornerOriginal : owner.scan.items).map(orient);
      update();
    };
    return;
  }
  if (!owner.upload || !owner.scan.cornerChanges?.length) return;
  const pristine = () =>
    deck === owner && signature(owner.items) === signature(owner.cornerApplied || owner.scan.items);
  if (!pristine()) return;
  if (owner.cornerApplied) {
    panel.innerHTML = `<button class="smallbtn" id="undoCorner">${tr("Deshacer lectura ×N")}</button>`;
    $("#undoCorner").onclick = (e) => {
      e.stopPropagation();
      if (!pristine()) return;
      owner.items = owner.scan.items.map(orient);
      delete owner.cornerApplied;
      update();
    };
    return;
  }
  const next = structuredClone(owner.items);
  const changes = owner.scan.cornerChanges;
  for (const { index, item } of changes) {
    if (index > next.length || (index < next.length && next[index].id !== item.id)) return;
    next[index] = orient(item);
  }
  const nextCounts = counts(next);
  if (!validLimits(nextCounts)) return;
  panel.innerHTML = `<div class="corner-note">
    <strong>${tr("Multiplicadores ×N detectados")}</strong>
    <p>${tr("Cartas del mazo")}: ${total(counts(owner.items))} → ${total(nextCounts)}</p>
    <button class="primary" id="previewCorner">${tr("Revisar cambios")} (${changes.length})</button>
    <button class="subtle" id="ignoreCorner">${tr("Descartar")}</button></div>`;
  $("#ignoreCorner").onclick = (e) => {
    e.stopPropagation();
    owner.cornerDismissed = true;
    panel.replaceChildren();
  };
  $("#previewCorner").onclick = (e) => {
    e.stopPropagation();
    dialog(
      tr("Revisar cambios"),
      `
      <p>${tr("Comprueba las cantidades antes de aplicarlas.")}</p>
      <div class="corner-changes">${changes
        .map(
          ({ index, item }) =>
            `<div><span>${esc(card(item.id).name)} <small>${esc(item.id)}</small></span>
           <b>${owner.items[index]?.qty ?? 0} → ${item.qty}</b></div>`,
        )
        .join("")}</div>
      <button class="primary" id="applyCorner">${tr("Aplicar cambios")}</button>`,
    );
    $("#applyCorner").onclick = () => {
      if (!pristine()) return modal.close();
      owner.items = next;
      owner.cornerApplied = next.map(({ id, qty, excluded }) => ({ id, qty, excluded }));
      modal.close();
      update();
    };
  };
}

// These are optional deck totals, never image predictions. Keep separated prints intact.
function quickCounts(items, obj, main, leads) {
  const hints = new Map();
  if (main >= 50) return hints;
  const references = new Map();
  if (leads.length === 1) {
    for (const m of metaDecks()) {
      if (m.id && m.leader === leads[0] && m.deck && total(m.deck) === 50) references.set(m.id, m);
    }
  }
  const refs = [...references.values()];
  const seen = new Set();
  items.forEach(({ id, excluded }, i) => {
    if (excluded || leader(id) || seen.has(id) || copyLimit(id) !== 4) return;
    seen.add(id);
    const current = obj[id],
      limit = Math.min(4, current + 50 - main);
    if (current >= limit) return;
    const buttons = [];
    for (let target = current + 1; target <= limit; target++) {
      const votes = refs.filter((m) => m.deck[id] === target).length;
      const common = votes >= 3 && votes >= 0.6 * refs.length;
      const sample = common
        ? " · " + votes + "/" + refs.length + " " + tr("listas del mismo líder en la muestra.")
        : "";
      const label = esc(card(id).name + " · " + tr("Copias en toda la lista") + " " + target + sample);
      buttons.push(
        `<button data-index="${i}" data-set-total="${target}" class="${common ? "commonCount" : ""}" title="${label}" aria-label="${label}">${target}×${common ? " · " + tr("Habitual") : ""}</button>`,
      );
    }
    hints.set(i, `<div class="quickCounts"><span>＋ ${tr("Total")}</span>${buttons.join("")}</div>`);
  });
  return hints;
}

function update() {
  if ($("#cornerPreview")) cornerPreview();
  updatePublicReview();
  const { items } = deck,
    obj = counts(items),
    main = total(obj),
    leads = Object.keys(obj).filter(leader),
    id = leads[0],
    review = items.filter((c) => c.review && !c.excluded).length;
  $("#name").textContent = card(id).name || tr("Revisar mazo");
  const over = Object.keys(obj).filter((k) => !leader(k) && obj[k] > copyLimit(k));
  $("#status").innerHTML =
    `<div class="row"><span class="tag ${main === 50 ? "ok" : "warn"}">${main}${tr("/50 cartas")}</span>${leads.length === 1 && obj[id] === 1 ? "" : `<span class="tag warn">${leads.reduce((n, k) => n + obj[k], 0)}${tr(" líder")}</span>`}<span class="priceTag" id="prices" aria-live="polite"></span>${review ? '<span class="tag warn">' + review + ` ${tr("por revisar")}</span>` : ""}</div>
 ${over.length ? `<p>${tr("Revisa las copias de")} ` + over.join(", ") + "</p>" : ""}
 ${deck.raw ? `<p>${tr("Comprueba las cantidades, los premios y las cartas tapadas. Pulsa la imagen para ampliar o el nombre para editar.")}</p>` : main !== 50 ? `<p>${tr("Lista parcial. Confirma las cantidades antes de importarla.")}</p>` : ""}`;
  const quick = quickCounts(items, obj, main, leads);
  const line = (
    { id, qty, excluded, review, key, reason, die, unknownCatalog },
    i,
  ) => `<div class="line ${excluded ? "excluded" : ""}"><button class="cardThumb" data-preview="${i}" aria-label="${tr("Ver carta")} · ${esc(card(id).name)}">${unknownCatalog && !Object.hasOwn(cards, id) ? `<canvas data-crop-thumb="${i}" width="78" height="110" aria-label="${esc(id)}"></canvas>` : `<img alt="" src="/card/${esc(key || card(id).key)}">`}</button><div class="cardInfo"><button data-edit="${i}"><span>${esc(card(id).name)}<small>${dots(id)} ${esc(id)} ${review ? tr("· Revisar") : ""} ${die ? tr("· Dado") : ""} ${esc(tr(reason || ""))}</small>${hint(items[i]) ? `<small class="learnHint">${hint(items[i])}</small>` : ""}</span></button>${excluded ? "" : marketLink(id)}</div>
 ${excluded ? '<button data-restore="' + i + `" class="smallbtn">${tr("Incluir")}</button>` : `<div class="step"><button aria-label="${tr("Restar")}" data-delta="-1" data-index="${i}">−</button>${leader(id) ? `<b>${qty}</b>` : `<button data-quantity="${i}" aria-label="${tr("Corregir cantidad")}">${qty}</button>`}<button aria-label="${tr("Sumar")}" data-delta="1" data-index="${i}">+</button></div>`}${btn("exclude", "close", tr("Quitar")).replace("data-a", 'data-index="' + i + '" data-a')}</div>`;
  const indexed = items.map((c, i) => [c, i]);
  $("#list").innerHTML =
    (items.length
      ? indexed
          .filter(([c]) => !c.excluded)
          .sort(([a], [b]) => Number(leader(b.id)) - Number(leader(a.id)))
          .map((pair) => line(...pair) + (quick.get(pair[1]) || ""))
          .join("")
      : `<p>${tr("No se han localizado cartas. Prueba otro encuadre o añade cartas del catálogo.")}</p>`) +
    (items.some((c) => c.excluded)
      ? `<h3>${tr("Apartadas")}</h3>` +
        indexed
          .filter(([c]) => c.excluded)
          .map((pair) => line(...pair))
          .join("")
      : "");
  showPrices(obj, api);
  if ($("#fanview"))
    $("#fanview").innerHTML = items
      .map(
        (c, i) =>
          '<button data-preview="' +
          i +
          '"><img alt="' +
          esc(c.id) +
          '" src="' +
          art(c.id) +
          '"><b>' +
          c.qty +
          "</b></button>",
      )
      .join("");
  const matches = metaDecks().filter((m) => m.leader === id);
  const diff = (m) =>
    Object.keys({ ...obj, ...m.deck }).reduce((n, k) => n + Math.abs((obj[k] || 0) - (m.deck[k] || 0)), 0);
  matches.sort((a, b) => diff(a) - diff(b));
  const core = Object.keys(Object.assign({}, ...matches.map((m) => m.deck))).filter(
    (k) => k !== id && !obj[k] && matches.filter((m) => m.deck[k]).length >= 0.6 * matches.length,
  );
  $("#compare").innerHTML = matches.length
    ? `<section class="panel"><h3>${tr("Comparar con GumGum")}</h3><p>${matches.length} ${tr("listas del mismo líder en la muestra.")} ${
        !diff(matches[0])
          ? tr("Hay una lista idéntica.")
          : tr("La más parecida comparte ") +
            Object.keys(obj)
              .filter((k) => k !== id && matches[0].deck[k])
              .reduce((n, k) => n + Math.min(obj[k], matches[0].deck[k]), 0) +
            tr(" cartas.")
      }</p>
 <a class="more" target="_blank" rel="noopener" href="${esc(matches[0].url)}">${tr("Consultar lista")} ${icon("external")}</a>
 ${
   matches.length >= 2 && core.length
     ? `<p>${tr("Frecuentes en esas listas y ausentes aquí")}</p>` +
       core
         .slice(0, 6)
         .map((k) => '<button class="smallbtn" data-suggest="' + k + '">' + esc(card(k).name) + " +</button>")
         .join("")
     : ""
 }</section>`
    : "";
  draw();
}
function drawCardCrop(source, quad, target) {
  const xs = quad.map((p) => p[0] * source.width);
  const ys = quad.map((p) => p[1] * source.height);
  const w = Math.max(...xs) - Math.min(...xs);
  const h = Math.max(...ys) - Math.min(...ys);
  if (!(w > 0 && h > 0)) return;
  target
    .getContext("2d")
    .drawImage(source, Math.min(...xs), Math.min(...ys), w, h, 0, 0, target.width, target.height);
}
function previewCard(i, compare = false) {
  const c = deck.items[i],
    info = card(c.id),
    name = info.name + " · " + c.id;
  const source = $("#canvas canvas");
  const canCompare = source && c.quad;
  if (c.unknownCatalog && !Object.hasOwn(cards, c.id) && canCompare) {
    dialog(
      name,
      `<div class="cardViewer"><div class="pair"><canvas width="360" height="504"></canvas></div><p>${tr("Tu imagen")} · ${esc(c.id)}</p><div class="viewerActions"><button id="fixCard">${tr("Corregir carta")}</button><button id="fixQuantity">${tr("Corregir cantidad")}</button></div></div>`,
    );
    drawCardCrop(source, c.quad, $(".cardViewer canvas"));
    $("#fixCard").onclick = () => {
      modal.close();
      edit(i);
    };
    $("#fixQuantity").onclick = () => {
      modal.close();
      editQuantity(i);
    };
    return;
  }
  dialog(
    name,
    `<div class="cardViewer">
    <div class="pair">
      ${canCompare ? `<figure hidden><figcaption>${tr("Tu imagen")}</figcaption><canvas></canvas></figure>` : ""}
      <figure><figcaption hidden>${tr("Carta identificada")}</figcaption><button class="bigCard" aria-label="${tr("Ampliar")}" aria-pressed="false"><img src="${art(c.id)}" alt="${esc(name)}"></button></figure>
    </div>
    <div class="small" role="status">${tr("Cargando carta…")}</div>
    <div class="viewerActions">${canCompare ? `<button id="compareCard"></button>` : ""}<button id="fixCard">${tr("Corregir carta")}</button>${!c.excluded && !leader(c.id) ? `<button id="fixQuantity">${tr("Corregir cantidad")}</button>` : ""}</div></div>`,
  );
  const viewer = $(".cardViewer"),
    pair = viewer.querySelector(".pair"),
    big = viewer.querySelector(".bigCard"),
    img = big.querySelector("img"),
    status = viewer.querySelector("[role=status]");
  const hd = new Image();
  hd.referrerPolicy = "no-referrer";
  hd.onload = () => {
    img.referrerPolicy = "no-referrer";
    img.src = hd.src;
    if (big.classList.contains("magnified")) img.onload = () => zoom(true);
    status.textContent = tr("Pulsa la carta para ampliar.");
  };
  hd.onerror = () => {
    status.textContent = tr("Solo está disponible la miniatura local.");
  };
  hd.src = "/art/" + encodeURIComponent(c.id);
  function zoom(active) {
    big.classList.toggle("magnified", active);
    big.setAttribute("aria-pressed", String(active));
    big.scrollLeft = (big.scrollWidth - big.clientWidth) / 2;
    big.scrollTop = active ? big.scrollHeight - big.clientHeight : 0;
  }
  big.onclick = () => zoom(!big.classList.contains("magnified"));
  if (canCompare) {
    const crop = pair.querySelector("canvas");
    const xs = c.quad.map((p) => p[0] * source.width),
      ys = c.quad.map((p) => p[1] * source.height);
    const x = Math.min(...xs),
      y = Math.min(...ys);
    crop.width = Math.max(...xs) - x;
    crop.height = Math.max(...ys) - y;
    crop.getContext("2d").drawImage(source, -x, -y);
    const toggle = $("#compareCard");
    function showPair() {
      zoom(false);
      pair.classList.toggle("comparing", compare);
      pair.querySelector("figure").hidden = !compare;
      big.previousElementSibling.hidden = !compare;
      toggle.textContent = tr(compare ? "Solo carta" : "Comparar con foto");
    }
    toggle.onclick = () => {
      compare = !compare;
      showPair();
    };
    showPair();
  }
  if ($("#fixQuantity"))
    $("#fixQuantity").onclick = () => {
      modal.close();
      editQuantity(i);
    };
  $("#fixCard").onclick = () => {
    modal.close();
    edit(i);
  };
}
// Include the exposed edges next to the front, even after a manual rotation.
// Draw from the existing canvas only. No crop is encoded or transmitted.
function quantityContext(c) {
  const source = $("#canvas canvas");
  if (!source || !c.quad?.length) return;
  const xs = c.quad.map(([x]) => x * source.width);
  const ys = c.quad.map(([, y]) => y * source.height);
  const w = Math.max(...xs) - Math.min(...xs),
    h = Math.max(...ys) - Math.min(...ys);
  if (!(w > 0 && h > 0)) return;
  const margin = deck.scan?.mode === "photo" ? 0.62 : 0.06;
  const dx = w * (w < h ? margin : 0.06),
    dy = h * (h < w ? margin : 0.06);
  const left = Math.max(0, Math.min(...xs) - dx),
    top = Math.max(0, Math.min(...ys) - dy);
  const width = Math.min(source.width, Math.max(...xs) + dx) - left;
  const height = Math.min(source.height, Math.max(...ys) + dy) - top;
  if (!(width > 0 && height > 0)) return;
  const crop = document.createElement("canvas");
  const scale = Math.min(1, 960 / Math.max(width, height));
  crop.width = Math.ceil(width * scale);
  crop.height = Math.ceil(height * scale);
  crop.style.cssText = "display:block;width:100%;height:clamp(115px,23dvh,230px);object-fit:contain";
  crop.setAttribute("aria-label", tr("Tu imagen"));
  crop.getContext("2d").drawImage(source, left, top, width, height, 0, 0, crop.width, crop.height);
  $("#quantityContext").append(crop);
}
function editQuantity(i) {
  const c = deck.items[i];
  if (!c || c.excluded || leader(c.id)) return;
  const totalHere = deck.items
    .filter((other) => other.id === c.id && !other.excluded)
    .reduce((n, other) => n + other.qty, 0);
  const maxHere = remainingCopies(c.id, c);
  dialog(
    tr("Corregir cantidad"),
    `
    <p>${esc(card(c.id).name)} · ${esc(c.id)}</p>
    <div id="quantityContext"></div>
    <p>${tr("Copias de este grupo")}: ${c.qty} · ${tr("Copias en toda la lista")}: <output id="groupTotal">${totalHere}</output></p>
    <p>${tr("Cambia solo el grupo que tocaste. Las otras copias se mantienen.")}</p>
    ${c.suggestion?.qty ? `<button class="ghost" id="useCount">${tr("Usar sugerencia")} · ${c.suggestion.qty}×</button>` : ""}
    ${c.verifyQuantity ? `<label class="separateCopy"><input type="checkbox" id="separateCopy" ${c.separateCopy ? "checked" : ""}> ${tr("Estoy sumando una copia separada que no se detectó.")}</label>` : ""}
    <div class="between quantity-actions"><div class="quantity-stepper">
      <button type="button" id="qtyDown" aria-label="${tr("Restar")}">↓</button>
      <input type="number" aria-label="${tr("Copias de este grupo")}" min="1" max="${maxHere}" inputmode="numeric" value="${c.qty}" id="groupQty">
      <button type="button" id="qtyUp" aria-label="${tr("Sumar")}">↑</button>
    </div><button class="primary" id="confirmQty">${tr("Confirmar")}</button></div>`,
  );
  quantityContext(c);
  const input = $("#groupQty");
  input.oninput = () => {
    $("#groupTotal").value =
      input.checkValidity() && input.value ? totalHere - c.qty + Number(input.value) : "—";
    $("#confirmQty").disabled = !input.checkValidity() || !input.value;
    $("#qtyDown").disabled = input.value !== "" && Number(input.value) <= 1;
    $("#qtyUp").disabled = input.value !== "" && Number(input.value) >= maxHere;
  };
  function step(delta) {
    const current = Number(input.value);
    const base = input.value && Number.isInteger(current) ? current : c.qty;
    input.value = Math.max(1, Math.min(maxHere, base + delta));
    input.oninput();
  }
  $("#qtyDown").onclick = () => step(-1);
  $("#qtyUp").onclick = () => step(1);
  input.oninput();
  if ($("#useCount"))
    $("#useCount").onclick = () => {
      input.value = c.suggestion.qty;
      input.oninput();
    };
  $("#confirmQty").onclick = () => {
    if (!input.checkValidity() || !input.value) return;
    const qty = Number(input.value);
    if (!Number.isInteger(qty) || qty < 1 || qty > remainingCopies(c.id, c)) return;
    c.qty = qty;
    if (c.quad) markedCard = c;
    c.separateCopy = Boolean($("#separateCopy")?.checked);
    c.quantityVerified = Boolean(c.verifyQuantity && qty <= 4 && !$("#separateCopy")?.checked);
    delete c.suggestion;
    c.review = false;
    modal.close();
    queuePublicReview();
    update();
  };
}
function pickFront() {
  const source = $("#canvas canvas"),
    owner = deck;
  if (!source) return;
  dialog(
    tr("Buscar en la foto"),
    `
    <p id="pickStep" role="status">${tr("Arrastra las cuatro esquinas. El punto naranja marca la superior izquierda. Mueve el centro para desplazar el marco.")}</p>
    <canvas id="pickFront"></canvas>
    <div class="between pickButtons"><button class="ghost" id="pickReset">${tr("Reiniciar")}</button>
    <button class="smallbtn" id="pickRotate" aria-label="${tr("Girar imagen")}">${icon("rotate")} 90°</button>
    <button class="primary" id="pickGo">${tr("Buscar carta")}</button></div>`,
  );
  const view = $("#pickFront"),
    step = $("#pickStep"),
    go = $("#pickGo");
  const picker = selection(view, source);
  $("#pickReset").onclick = picker.reset;
  $("#pickRotate").onclick = picker.rotate;
  go.onclick = async () => {
    if (go.disabled) return;
    view.inert = go.disabled = $("#pickReset").disabled = $("#pickRotate").disabled = true;
    step.textContent = tr("Buscando coincidencias…");
    const points = picker.points();
    const quad = points.map(([x, y]) => [x / source.width, y / source.height]);
    const crop = rectify(source, points);
    const active = () => modal.open && deck === owner && view.isConnected;
    try {
      const file = await new Promise((resolve) => crop.toBlob(resolve, "image/jpeg", 0.95));
      if (!active()) return;
      const body = new FormData();
      body.append("file", file, "front.jpg");
      const result = await api("card-crop", body);
      if (!active()) return;
      modal.close();
      edit(
        -1,
        undefined,
        result.choices.filter((id) => Object.hasOwn(cards, id)),
        { quad, manual: true },
      );
      crop.className = "selectedFace";
      $("#find").before(crop);
    } catch {
      if (!active()) return;
      view.inert = go.disabled = $("#pickReset").disabled = $("#pickRotate").disabled = false;
      step.textContent = tr("No se pudo buscar. Vuelve a intentarlo.");
    }
  };
}

function edit(i, initial, ranked = [], proposal, leaderOnly = false) {
  const c = deck.items[i];
  let selected = initial || c?.id;
  dialog(
    c ? tr("Corregir carta") : tr(leaderOnly ? "Añadir líder" : "Añadir carta"),
    `${hint(c) ? `<button class="ghost" id="applyHint">${tr("Usar sugerencia")} · ${hint(c)}</button>` : ""}<input type="search" placeholder="${tr("Nombre o código, p. ej. OP09-042")}" aria-label="${tr("Buscar carta")}" id="find"><div id="results"></div><div class="between"><input type="number" aria-label="${tr("Copias")}" style="width:80px" min="1" max="50" value="${c?.qty || 1}" id="qty"><button class="primary" id="confirm">${tr("Confirmar")}</button></div>`,
  );
  if (proposal && !proposal.manual) {
    $("#qty").value = "";
    $("#qty").placeholder = tr("Copias");
  }
  function search() {
    const q = $("#find").value.toLowerCase().trim();
    const ids = q
      ? Object.keys(cards)
          .filter((k) => (!leaderOnly || leader(k)) && (k + " " + card(k).name).toLowerCase().includes(q))
          .slice(0, 60)
      : [
          ...new Set(
            [
              selected,
              ...ranked,
              ...(c?.choices || []),
              ...(ranked.length ? [] : Object.keys(cards).slice(0, 8)),
            ].filter(Boolean),
          ),
        ];
    $("#results").innerHTML =
      ids
        .map(
          (k) =>
            '<button data-id="' +
            k +
            '" class="' +
            (k === selected ? "chosen" : "") +
            '"><img alt="" loading="lazy" src="' +
            art(k) +
            '"><span>' +
            esc(card(k).name) +
            "<small>" +
            k +
            "</small></span></button>",
        )
        .join("") || `<p>${tr("Sin resultados en el catálogo.")}</p>`;
    const input = $("#qty");
    input.max = selected ? remainingCopies(selected, c) : 0;
    $("#confirm").disabled = !selected || !ids.includes(selected) || !input.value || !input.checkValidity();
  }
  $("#results").onclick = (e) => {
    const el = e.target.closest("[data-id]");
    if (el) {
      selected = el.dataset.id;
      search();
    }
  };
  if ($("#applyHint"))
    $("#applyHint").onclick = () => {
      selected = c.suggestion.code || c.id;
      $("#qty").value = c.suggestion.qty || c.qty;
      $("#find").value = "";
      search();
    };
  $("#find").oninput = search;
  $("#qty").oninput = search;
  search();
  $("#confirm").onclick = () => {
    const qty = Number($("#qty").value);
    if (!selected || !Number.isInteger(qty) || qty < 1 || qty > remainingCopies(selected, c))
      return copyLimitNotice();
    const item = {
      ...c,
      ...(proposal ? { quad: proposal.quad } : {}),
      id: selected,
      qty,
      key: card(selected).key,
      review: false,
      reason: "",
      excluded: false,
    };
    delete item.suggestion;
    delete item.quantityVerified;
    delete item.separateCopy;
    if (c) deck.items[i] = item;
    else deck.items.push(item);
    if (item.quad) markedCard = item;
    modal.close();
    queuePublicReview();
    update();
  };
}
// A burst of manual edits is one observation. Never send scan tickets or card IDs.
const pendingEdits = new Map();
function scheduleEdits(source) {
  if (!source?.raw || !source.scan?.items || source.editsCounted) return;
  clearTimeout(pendingEdits.get(source));
  const send = () => {
    pendingEdits.delete(source);
    countEdits(source, counts(source.items));
  };
  pendingEdits.set(source, setTimeout(send, complete(counts(source.items)) ? 1000 : 5000));
}
function flushEdits() {
  for (const [source, timer] of pendingEdits) {
    clearTimeout(timer);
    countEdits(source, counts(source.items));
  }
  pendingEdits.clear();
}
window.addEventListener("pagehide", flushEdits);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) flushEdits();
});

function countEdits(source, finalCounts) {
  if (
    !source?.raw ||
    source.editsCounted ||
    !source.scan?.items ||
    !["photo", "digital"].includes(source.scan.mode)
  )
    return;
  const before = counts(
    source.cornerUndone ? source.scan.cornerOriginal : source.cornerApplied || source.scan.items,
  );
  const changes = { added: 0, removed: 0, raised: 0, lowered: 0 };
  const transitions = {};
  let separate = 0;
  for (const id of new Set([...Object.keys(before), ...Object.keys(finalCounts)])) {
    const a = before[id] || 0,
      b = finalCounts[id] || 0;
    if (a !== b && a >= 1 && a <= 4 && b >= 1 && b <= 4) {
      const key = a + "_" + b;
      transitions[key] = (transitions[key] || 0) + 1;
    }
    if (a && b > a && source.items.some((c) => c.id === id && !c.excluded && c.separateCopy)) separate++;
    if (a !== b) changes[!a ? "added" : !b ? "removed" : b > a ? "raised" : "lowered"]++;
  }
  if (!Object.values(changes).some(Boolean)) return;
  source.editsCounted = true;
  fetch("/api/activity/edits", {
    method: "POST",
    keepalive: true,
    credentials: "omit",
    referrerPolicy: "no-referrer",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode: source.scan.mode, ...changes, transitions, separate }),
  }).catch(() => {});
}

async function clip(obj, source) {
  if (!validLimits(obj)) return copyLimitNotice();
  try {
    await navigator.clipboard.writeText(txt(obj));
    countEdits(source, obj);
    if (visitEvents.has("results")) visitStage("exports");
    toast(
      tr("Lista copiada · ") +
        total(obj) +
        tr(" cartas + ") +
        Object.keys(obj).filter(leader).length +
        tr(" líder"),
    );
  } catch {
    dialog(
      tr("Copiar lista"),
      `<textarea readonly style="width:100%;height:330px">${esc(txt(obj))}</textarea>`,
    );
    modal.querySelector("textarea").select();
  }
}
function save() {
  const obj = counts(deck.items),
    id = Object.keys(obj).find(leader),
    savedId = deck.savedId || Date.now();
  deck.savedId = savedId;
  const data = {
    deck: obj,
    leader: id,
    author: "Guardado",
    event: deck.event,
    place: "Mi mazo",
    savedId,
    date: new Date().toISOString(),
  };
  saved = [data, ...saved.filter((d) => d.savedId !== savedId)];
  put("saved", saved);
  countEdits(deck, obj);
  toast(tr("Guardado en este navegador"));
}
function profiles() {
  const handles = [...new Set([...feed.posts.map((d) => d.author), ...get("profiles")])];
  dialog(
    tr("Perfiles de X"),
    `<p>${tr("Consulta las publicaciones de un perfil público. X puede limitar el acceso al historial. Los enlaces individuales funcionan por separado.")}</p><form><label for="handle">${tr("Usuario de X")}</label><input id="handle" placeholder="${tr("@usuario")}" required><button class="primary">${tr("Consultar perfil")}</button></form><div class="row" style="flex-wrap:wrap">${handles.map((h) => '<button class="smallbtn" data-h="' + esc(h) + '">@' + esc(h) + "</button>").join("")}</div><div id="links"></div>`,
  );
  modal.querySelectorAll("[data-h]").forEach(
    (b) =>
      (b.onclick = () => {
        $("#handle").value = b.dataset.h;
        modal.querySelector("form").requestSubmit();
      }),
  );
  modal.querySelector("form").onsubmit = async (e) => {
    e.preventDefault();
    const h = $("#handle").value.trim().replace(/^@/, "");
    if (!/^\w{1,15}$/.test(h)) return;
    put("profiles", [...new Set([...get("profiles"), h])]);
    const box = $("#links");
    box.textContent = tr("Consultando…");
    let links = [
      ...new Set(feed.posts.filter((d) => d.author.toLowerCase() === h.toLowerCase()).map((d) => d.url)),
    ];
    try {
      links = [...new Set([...(await api("profile/" + h)), ...links])];
      box.textContent = links.length ? tr("Publicaciones disponibles") : tr("No hay resultados públicos.");
    } catch (e) {
      box.textContent = e.message + (links.length ? tr(" En caché…") : "");
    }
    for (const url of links) {
      const b = document.createElement("button");
      b.textContent = tr("Analizar ") + url.split("/").pop();
      b.onclick = () => {
        modal.close();
        analyze(null, url);
      };
      box.append(b);
    }
  };
}
root.onclick = async (e) => {
  const b = e.target.closest("button"),
    a = b?.dataset.a,
    el = e.target.closest("[data-i]"),
    ds = b?.dataset || {};
  if (el) {
    const d = records[el.dataset.i];
    if (a === "quick") return clip(d.manual?.deck || d.deck);
    return openDeck(d);
  }
  if (!b) return;
  if (ds.tab) {
    tab = ds.tab;
    tournaments();
    return;
  }
  if (a === "new-scan" || a === "new-scan-options") {
    dialog(
      tr("Nuevo escaneo"),
      `<div class="scan-options">
      <button class="primary" id="newImage">${icon("upload")}${tr("Subir imagen")}</button>
      <button id="newLink">${icon("x")}${tr("Pegar enlace de X")}</button></div>`,
    );
    $("#newImage").onclick = () => {
      modal.close();
      $("#image").click();
    };
    $("#newLink").onclick = () => linkDialog();
    return;
  }
  if (a === "link") return linkDialog();
  if (a === "upload") return $("#image").click();
  if (a === "cancel") return route();
  if (a === "profiles") return profiles();
  if (a === "refresh") {
    b.disabled = true;
    try {
      feed.meta = await api("refresh", {});
      tournaments();
      toast(tr("Meta actualizado"));
    } catch (e) {
      toast(e.message);
    }
    b.disabled = false;
    return;
  }
  if (a === "demo") {
    const d = demo();
    return openDeck({ ...d, raw: true, items: structuredClone(d.scan.items) });
  }
  if (!deck) return;
  if (ds.preview !== undefined) return previewCard(Number(ds.preview));
  const i = Number(ds.index),
    c = deck.items[i],
    obj = counts(deck.items);
  if (a === "back") {
    history.back();
    return;
  }
  if (ds.edit !== undefined) return edit(Number(ds.edit));
  if (ds.quantity !== undefined) return editQuantity(Number(ds.quantity));
  if (ds.suggest) return edit(-1, ds.suggest);
  if (a === "pick-front") return pickFront();
  if (a === "add") return edit(-1);
  if (ds.delta || ds.setTotal) {
    const delta = ds.setTotal ? Number(ds.setTotal) - obj[c.id] : Number(ds.delta);
    if (
      ds.setTotal &&
      (c.excluded || leader(c.id) || !Number.isInteger(delta) || delta < 1 || total(obj) + delta > 50)
    )
      return;
    const next = Math.max(1, c.qty + delta);
    if (next > remainingCopies(c.id, c)) return copyLimitNotice();
    delete c.suggestion;
    delete c.quantityVerified;
    delete c.separateCopy;
    c.qty = next;
    if (c.quad) markedCard = c;
    c.review = false;
  }
  if (a === "exclude") {
    if (c.excluded) deck.items.splice(i, 1);
    else c.excluded = true;
  }
  if (ds.restore !== undefined) {
    const item = deck.items[ds.restore];
    if (item.qty > remainingCopies(item.id, item)) return copyLimitNotice();
    item.excluded = false;
  }
  if (ds.delta || ds.setTotal || a === "exclude" || ds.restore !== undefined) queuePublicReview();
  if (a === "raw" || a === "transcribed") {
    deck.raw = a === "raw";
    delete deck.cornerUndone;
    deck.items = deck.raw
      ? structuredClone(deck.scan.items)
      : deck.reviewedItems
        ? structuredClone(deck.reviewedItems)
        : fromList(deck.reference || deck.deck);
    limitLoadedItems(deck.items);
    deck.rotation = deck.scan.rotation;
    editor();
    return;
  }
  if (a === "rescan") return analyze(deck.upload, null, $("#mode").value);
  if (ds.build !== undefined || ds.photo !== undefined) {
    const target =
      ds.build !== undefined
        ? builds[Number(ds.build)]
        : builds.find((b) => b.file === deck.post.photos[ds.photo].file);
    if (target) {
      if (target.file === deck.file) return;
      const { image: _image, ...current } = deck;
      builds = builds.map((b) => (b.file === current.file ? structuredClone(current) : b));
      if (current.raw && !target.items && target.scan) {
        return openDeck({ ...target, items: structuredClone(target.scan.items), raw: true }, builds);
      }
      return openDeck(target, builds);
    }
  }
  if (ds.photo !== undefined) {
    const f = deck.post.photos[ds.photo];
    const blob = await (await fetch("/photo/" + f.file)).blob();
    return analyze(new File([blob], f.file, { type: "image/jpeg" }));
  }
  if (a === "rotate") {
    deck.rotation = (deck.rotation + 1) % 4;
    for (const c of deck.items) if (c.quad) c.quad = c.quad.map(([x, y]) => [1 - y, x]);
  }
  if (a === "zoom" && $("#canvas canvas")) {
    dialog(
      tr("Imagen del mazo"),
      `<div class="zoom"><img alt="${tr("Ampliación")}" src="` +
        $("#canvas canvas").toDataURL("image/jpeg", 0.95) +
        '"></div>',
    );
    $(".zoom img").onclick = (e) => e.target.classList.toggle("big");
    return;
  }
  if (a === "save") return save();
  if (a === "delete" && confirm(tr("¿Eliminar esta lista guardada?"))) {
    saved = saved.filter((d) => d.savedId !== deck.savedId);
    put("saved", saved);
    location.hash = "guardados";
    return;
  }
  if (a === "share") return shareDeck(deck);
  if (a === "copy") return clip(obj, deck);
  if (a === "download") {
    if (!validLimits(obj)) return copyLimitNotice();
    if (!complete(obj)) toast(tr("TXT parcial. Comprueba que haya un líder y 50 cartas."));
    const link = document.createElement("a");
    link.download =
      "DeckLens-" +
      (Object.keys(obj).find(leader) || "mazo") +
      (deck.variant ? "-" + deck.variant : "") +
      (complete(obj) ? "" : "-parcial") +
      ".txt";
    link.href = URL.createObjectURL(new Blob([txt(obj) + "\n"], { type: "text/plain" }));
    link.click();
    countEdits(deck, obj);
    if (visitEvents.has("results")) visitStage("exports");
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    return;
  }
  update();
};
root.onkeydown = (e) => {
  if (e.key === "Enter" && e.target.matches(".tile")) e.target.click();
};
$("#image").onchange = (e) => {
  if (e.target.files[0]) analyze(e.target.files[0]);
  e.target.value = "";
};
window.ondragover = (e) => {
  e.preventDefault();
  $(".hero")?.classList.add("over");
};
window.ondragleave = () => $(".hero")?.classList.remove("over");
window.ondrop = (e) => {
  e.preventDefault();
  $(".hero")?.classList.remove("over");
  if (e.dataTransfer.files[0]) analyze(e.dataTransfer.files[0]);
};
window.onpaste = (e) => {
  if (!modal.open && e.clipboardData.files[0]) analyze(e.clipboardData.files[0]);
};
initLanguage(() => {
  if (!feed) return;
  if ($(".scan-progress")) return showProgress(scanProgress);
  if ($("#root .loading")) return;
  const scroll = window.scrollY;
  const mode = $("#mode")?.value;
  const filters = ["query", "rank", "kind"].map(
    (id) => $("#" + id)?.[id === "query" ? "value" : "selectedIndex"],
  );
  route();
  if (mode && $("#mode")) $("#mode").value = mode;
  if ($("#query")) {
    ["query", "rank", "kind"].forEach((id, i) => {
      const el = $("#" + id);
      if (el && filters[i] != null) el[id === "query" ? "value" : "selectedIndex"] = filters[i];
    });
    $("#query").dispatchEvent(new Event("input", { bubbles: true }));
  }
  window.scrollTo(0, scroll);
});
let lastCatalogCheck = 0,
  catalogVersion;
async function syncCatalog() {
  if (!cards || document.hidden || Date.now() - lastCatalogCheck < 300000) return;
  lastCatalogCheck = Date.now();
  try {
    const status = await api("catalog/status");
    if (catalogVersion !== status.revision && (catalogVersion !== undefined || status.revision !== "0")) {
      cards = await api("catalog");
    }
    catalogVersion = status.revision;
  } catch {
    /* The previous catalog remains usable. */
  }
}
setInterval(syncCatalog, 300000);
document.addEventListener("visibilitychange", syncCatalog);
if (location.hash !== "#estadisticas") visitStage("opens");
try {
  // Use the same versioned URL the server preloaded. Later syncs always request fresh data.
  const initialCatalog = "catalog" + new URL($("#catalog-request").href).search;
  const sharedPath = location.pathname.match(/^\/mazo\/(\d{10,22}-[0-3])$/);
  if (sharedPath) {
    // The preview link is independent of the gallery's size or availability.
    // Fetch the published snapshot directly, even if it is outside the feed.
    let entry;
    [cards, entry] = await Promise.all([api(initialCatalog), api("shared/" + sharedPath[1])]);
    feed = { posts: [entry], meta: [], prints: 0 };
    window.onhashchange = route;
    history.replaceState(null, "", "/#torneos");
    openDeck(entry);
    api("feed")
      .then((data) => {
        if (!data.posts.some((p) => p.file === entry.file)) data.posts.push(entry);
        feed = data;
        if (location.hash === "#torneos" || location.hash === "#inicio") route();
      })
      .catch(() => {});
  } else {
    [cards, feed] = await Promise.all([api(initialCatalog), api("feed")]);
    window.onhashchange = route;
    route();
  }
} catch (e) {
  if (visitEvents.has("opens")) visitStage("error_other");
  if (location.hash === "#estadisticas") activityView();
  else root.textContent = e.message;
}
