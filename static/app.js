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
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const get = (k) => JSON.parse(localStorage.getItem("dl." + k) || "[]");
const put = (k, v) => localStorage.setItem("dl." + k, JSON.stringify(v));
let cards,
  feed,
  records = [],
  deck,
  tab = "X",
  saved = get("saved"),
  seq = 0,
  timer;
const card = (id) =>
  cards[id] || { name: id || "Sin líder", color: "", key: id };
const art = (id) => "/card/" + encodeURIComponent(card(id).key);
const leader = (id) => card(id).kind === "Leader";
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
    ? new Date(s).toLocaleDateString("es-ES", {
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
const rows = (obj) =>
  Object.entries(obj).sort(([a], [b]) => Number(leader(b)) - Number(leader(a)));
const txt = (obj) =>
  rows(obj)
    .map(([id, q]) => q + "x" + id)
    .join("\n");
const total = (obj) =>
  rows(obj).reduce((n, [id, q]) => n + (leader(id) ? 0 : q), 0);
const complete = (obj) => {
  const leaders = Object.keys(obj).filter(leader);
  return total(obj) === 50 && leaders.length === 1 && obj[leaders[0]] === 1;
};
const fromList = (obj) => rows(obj).map(([id, qty]) => ({ id, qty }));
const btn = (a, k, t) =>
  '<button class="icon" data-a="' +
  a +
  '" title="' +
  t +
  '" aria-label="' +
  t +
  '">' +
  icon(k) +
  "</button>";
function toast(s) {
  clearTimeout(timer);
  $("#toast").textContent = s;
  $("#toast").style.display = "block";
  timer = setTimeout(() => ($("#toast").style.display = "none"), 4200);
}
async function api(url, body) {
  const res = await fetch(
    "/api/" + url,
    body
      ? {
          method: "POST",
          ...(body instanceof FormData
            ? { body }
            : {
                body: JSON.stringify(body),
                headers: { "Content-Type": "application/json" },
              }),
        }
      : {},
  );
  if (!res.ok) {
    const msg = await res.json().catch(() => ({}));
    throw Error(
      typeof msg.detail === "string"
        ? msg.detail
        : "No se pudo completar la operación.",
    );
  }
  return res.json();
}
function dialog(title, body) {
  modal.innerHTML =
    '<div class="between"><h2>' +
    esc(title) +
    "</h2>" +
    btn("close", "close", "Cerrar") +
    "</div>" +
    body;
  modal.showModal();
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
    "Cómo funciona",
    `<p><b>1. Sube una imagen o pega un enlace de X.</b> El escáner busca las cartas en la foto, incluso con el mazo girado. En capturas digitales intenta leer también los códigos y las cantidades.</p><p><b>2. Revisa las copias.</b> Pulsa una carta para corregirla o quitarla. Las cartas de otro color quedan apartadas si se detecta un líder. Los dados, reflejos, premios y cartas tapadas pueden requerir corrección.</p><p><b>3. Copia o descarga.</b> El TXT combina artes del mismo código y coloca el líder primero. También puedes guardar tu lista en este navegador.</p>`,
  );
$("#about").onclick = () =>
  dialog(
    "Datos y privacidad",
    `<p>El servidor que ejecuta DeckLens procesa tu foto en memoria con OpenCV, MobileNetV2 y FAISS. No la envía a un servicio de IA. Los mazos que guardas permanecen en este navegador.</p><p>Los enlaces públicos se consultan a través de FxTwitter o VxTwitter y las imágenes de X se almacenan en el servidor. El catálogo procede de OPTCG API y Bandai. Listas del metajuego de <a href="https://gumgum.gg" target="_blank" rel="noopener"><b>GumGum.gg ↗</b></a>.</p><p>Proyecto de aficionados sin afiliación oficial. Las ilustraciones y fotografías pertenecen a sus titulares. Las listas de ejemplo tienen una transcripción manual separada del análisis automático.</p>`,
  );
function hero() {
  return `<section class="hero"><div>
<div class="eyebrow">One Piece Card Game</div>
<h1>Tu mazo, en <em>TXT.</em></h1>
<p>Convierte una foto o captura de tu mazo en una lista para importar al simulador.</p>
<div class="actions"><button class="primary" data-a="upload">${icon("upload")}Subir imagen</button><button class="ghost" data-a="link">${icon("x")}Pegar enlace de X</button></div>
<div class="hint">O arrastra aquí una imagen · JPG, PNG o WebP</div></div></section>`;
}
function tile(d, i) {
  const id = d.leader,
    name = card(id).name,
    photo = d.file && d.scan?.mode !== "digital",
    win = d.place === "Ganador";
  const cover = d.file
    ? `<img alt="Mazo de ${esc(d.author)}" class="${d.scan?.rotation === 1 ? "rotated" : "vertical"}" src="/photo/${esc(d.file)}?small=true">`
    : `<div class="fan">${[
        ...Object.keys(d.deck)
          .filter((k) => k !== id)
          .slice(0, 2),
        id,
      ]
        .map((k) => '<img loading="lazy" src="' + art(k) + '" alt="">')
        .join("")}</div>`;
  return `<article class="tile" data-i="${i}" tabindex="0" role="link" aria-label="Abrir ${esc(name)}">
 <div class="cover">${cover}<div class="badges"><span class="badge ${win ? "win" : ""}">${win ? icon("cup") : ""}${esc(d.place)}</span>${d.file ? `<span class="badge type">${icon(photo ? "image" : "grid")}${photo ? "Foto" : "Captura"}</span>` : ""}</div></div>
 <div class="details"><div class="between"><h3 class="row">${esc(name)} ${dots(id)}</h3>${btn("quick", "copy", "Copiar lista TXT")}</div>
 <div class="gray">${esc(d.event)}${total(d.deck) !== 50 ? " · " + total(d.deck) + "/50" : ""}</div>
 <div class="profile">${d.file ? icon("x") + " @" : ""}${esc(d.author || "Anónimo")}<span class="spacer"></span><small>${date(d.post?.date || d.date)}</small>${icon("arrow")}</div></div></article>`;
}
function gallery(list) {
  records = list;
  return list.length
    ? '<div class="grid">' + list.map(tile).join("") + "</div>"
    : '<div class="empty">No hay mazos para esta búsqueda.</div>';
}
function home() {
  root.innerHTML =
    hero() +
    `<div class="between title"><h2 class="row">${icon("cup")}Mazos de torneo</h2><a class="more" href="#torneos">Ver todos ${icon("arrow")}</a></div>` +
    gallery(
      [...feed.posts]
        .sort((a, b) => (b.place === "Ganador") - (a.place === "Ganador"))
        .slice(0, 3),
    );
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
  root.innerHTML = `<div class="between"><h1>Torneos</h1><button class="primary" data-a="link">${icon("x")}Importar de X</button></div>
 <div class="tabs">${["X", "GumGum"].map((t) => '<button data-tab="' + t + '" class="' + (tab === t ? "on" : "") + '">' + (t === "X" ? "Publicaciones de X" : "Meta · GumGum") + "</button>").join("")}</div>
 <div class="between"><span class="gray">${tab === "X" ? "Ejemplos revisados e importaciones de este navegador." : "Listas públicas recientes de GumGum.gg."}</span><button class="smallbtn" data-a="${tab === "X" ? "profiles" : "refresh"}">${icon("rotate")}${tab === "X" ? "Consultar perfiles" : "Actualizar"}</button></div>
 <div class="filters"><input id="query" type="search" placeholder="Buscar líder, jugador o evento…" aria-label="Buscar mazos"><select id="rank" aria-label="Resultado"><option>Todos los resultados</option><option>Ganador</option><option>Top 8</option><option>Top 32</option><option>Top 64</option><option>Construcción</option></select>${tab === "X" ? '<select id="kind" aria-label="Formato"><option>Todos los formatos</option><option>Fotos</option><option>Capturas</option></select>' : ""}</div>
 <div id="gallery"></div>`;
  function filter() {
    let list =
        tab === "X"
          ? [...feed.posts, ...get("imported")]
              .filter(
                (d, i, all) => all.findIndex((r) => r.file === d.file) === i,
              )
              .sort(
                (a, b) => Date.parse(b.post?.date) - Date.parse(a.post?.date),
              )
          : metaDecks(),
      q = $("#query").value.toLowerCase(),
      r = $("#rank").selectedIndex,
      f = $("#kind")?.selectedIndex;
    $("#gallery").innerHTML = gallery(
      list.filter(
        (d) =>
          (!r || d.place === $("#rank").value) &&
          (!f || d.scan?.mode === (f === 1 ? "photo" : "digital")) &&
          [d.author, d.event, d.leader, card(d.leader).name]
            .join(" ")
            .toLowerCase()
            .includes(q),
      ),
    );
  }
  root.querySelector(".filters").oninput = filter;
  filter();
}
function route() {
  seq++;
  window.scrollTo(0, 0);
  const h = location.hash || "#inicio";
  document
    .querySelectorAll("#navlinks a")
    .forEach((a) => a.classList.toggle("active", a.hash === h));
  if (h.startsWith("#mazo/")) {
    const entry = feed.posts.find((x) => x.file === h.slice(6) + ".jpg");
    if (entry) {
      history.replaceState(null, "", "#torneos");
      tournaments();
      return openDeck(entry);
    }
    toast("Este ejemplo no está en la galería local.");
    return tournaments();
  }
  if (h === "#torneos") tournaments();
  else if (h === "#guardados")
    root.innerHTML =
      '<h1>Guardados</h1><p class="gray" style="margin:12px 0 24px">Tus listas se guardan en este navegador.</p>' +
      (saved.length
        ? gallery(saved)
        : '<div class="empty"><h2>Aún no hay mazos guardados</h2><a href="#inicio" class="btn primary">Escanear un mazo</a></div>');
  else if (h === "#lista" && deck) editor();
  else home();
}
let builds = [];
function openDeck(d, group) {
  builds =
    group ||
    (d.post
      ? [...feed.posts, ...get("imported")]
          .filter((x) => x.post?.id === d.post.id)
          .filter(
            (x, i, entries) =>
              entries.findIndex((y) => y.file === x.file) === i,
          )
      : []);
  deck = structuredClone(d);
  deck.items = deck.items || fromList(deck.deck);
  deck.rotation = deck.rotation ?? deck.scan?.rotation ?? 0;
  if (location.hash !== "#lista") location.hash = "lista";
  else route();
}
function linkDialog(value = "") {
  dialog(
    "Importar de X",
    `<p>Usa un post público. Se analizarán todas las imágenes. Si hay varios mazos, podrás elegir cada uno por separado.</p><form><label for="url">Enlace de la publicación</label><input id="url" required type="url" value="${esc(value)}" placeholder="https://x.com/usuario/status/…"><button class="primary">Analizar publicación</button></form><small>La lectura de X depende de servicios públicos. Si falla, sube la captura.</small>`,
  );
  $("#url").focus();
  modal.querySelector("form").onsubmit = (e) => {
    e.preventDefault();
    const url = $("#url").value.trim();
    modal.close();
    analyze(null, url);
  };
}
async function analyze(file, url, mode = "auto") {
  const id = ++seq;
  root.innerHTML =
    '<div class="loading"><span class="spinner"></span><h2>' +
    (url ? "Leyendo las fotos de X" : "Buscando cartas") +
    '</h2><p style="margin:15px">Comparando con ' +
    feed.prints +
    ' imágenes de referencia…</p><button data-a="cancel">Cancelar</button></div>';
  window.scrollTo(0, 0);
  try {
    let data;
    if (file) {
      const form = new FormData();
      form.append("file", file);
      data = await api("scan?mode=" + mode, form);
    } else data = await api("read", { url });
    if (seq !== id) return;
    const { post: p, alternatives = [], ...primary } = data;
    const scans = [primary, ...alternatives].sort((a, b) =>
      (a.file || "").localeCompare(b.file || ""),
    );
    const builds = scans.map((scan, i) =>
      makeBuild(scan, p, file, i, scans.length),
    );
    const imports = builds.filter((x) => x.post && !x.reference);
    if (imports.length) {
      try {
        put(
          "imported",
          [
            ...imports,
            ...get("imported").filter((x) => x.post?.id !== p.id),
          ].slice(0, 35),
        );
      } catch {
        toast(
          "No hay espacio en el navegador para el historial. Puedes descargar el TXT.",
        );
      }
    }
    const selected = url?.match(/\/photo\/([1-4])/);
    openDeck(
      builds.find(
        (x) =>
          selected &&
          x.file === p.id + "-" + (Number(selected[1]) - 1) + ".jpg",
      ) ||
        builds.find((x) => x.file === primary.file) ||
        builds[0],
      builds,
    );
  } catch (e) {
    if (id === seq) {
      route();
      toast(e.message);
    }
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
    place: p?.text.match(
      /\b(?:won|winner|champion|1st|ganador|victoria|win report)\b/i,
    )
      ? "Ganador"
      : p?.text.match(/\btop\s*(\d{1,3})\b/i)?.[1]
        ? "Top " + p.text.match(/\btop\s*(\d{1,3})\b/i)[1]
        : "Importado",
    event: p?.text.split("\n")[0].slice(0, 70) || "Mi escaneo",
    author: p?.author,
    url: p ? "https://x.com/" + p.author + "/status/" + p.id : null,
  };
  if (p) {
    const ref = feed.posts.find(
      (x) => x.post?.id === p.id && x.file === data.file,
    );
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
function editor() {
  const d = deck,
    src = d.file
      ? "/photo/" + d.file
      : d.upload
        ? URL.createObjectURL(d.upload)
        : "";
  const ref = d.reference || (!d.upload && d.scan && d.id ? d.deck : null);
  root.innerHTML = `<div class="between"><button class="subtle" data-a="back">${icon("back")}Volver</button><button class="smallbtn" data-a="upload">${icon("plus")}Nuevo escaneo</button></div>
 <div class="title editTitle"><h1 id="name"></h1><p class="gray">${esc(d.event)} ${d.url ? `· <a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">${d.post ? "@" + esc(d.author) : "GumGum"} ${icon("external")}</a>` : ""}</p></div>
 ${builds.length > 1 ? `<div class="tabs variants" aria-label="Mazos de la publicación">${builds.map((b, i) => `<button data-build="${i}" class="${d.file === b.file ? "on" : ""}">Mazo ${esc(b.variant || i + 1)} · ${esc(card(b.leader).name)}</button>`).join("")}</div>` : ""}
 <div class="workspace"><section>
 ${
   src
     ? `<div class="panel visual"><div class="between"><b>${d.scan?.mode === "digital" ? "Captura digital" : "Foto del mazo"}</b><div class="row">${btn("rotate", "rotate", "Girar imagen")}<button class="smallbtn" data-a="zoom">${icon("eye")}Ampliar</button></div></div><div id="canvas"></div><div id="resolution"></div>
 ${d.post ? `<div class="thumbs">${d.post.photos.map((p, i) => '<button data-photo="' + i + '" title="Analizar imagen ' + (i + 1) + '"><img alt="" src="/photo/' + p.file + '?small=true"></button>').join("")}</div><p class="small">Pulsa otra foto para analizarla por separado.</p>` : ""}
 ${d.upload ? '<div class="row"><select id="mode" aria-label="Tipo de imagen"><option value="auto">Automático</option><option value="photo">Foto de mesa</option><option value="digital">Captura digital</option></select><button data-a="rescan">Reanalizar</button></div>' : ""}</div>`
     : '<div class="panel fanview" id="fanview"></div>'
 }
 ${d.post ? `<details class="panel"><summary>Publicación de @${esc(d.author)}</summary><p style="white-space:pre-line">${esc(d.post.text)}</p></details>` : ""}
 <div id="compare"></div></section>
 <section class="panel deck">
 ${ref ? `<div class="tabs"><button class="${!d.raw ? "on" : ""}" data-a="transcribed">Revisión manual</button><button class="${d.raw ? "on" : ""}" data-a="raw">Lectura automática</button></div>` : ""}
 <div class="between"><h2>Lista del mazo</h2><button class="smallbtn" data-a="add">${icon("plus")}Añadir</button></div>
 <div id="status"></div><div class="tools"><button class="primary" data-a="copy">${icon("copy")}Copiar</button><button data-a="download">${icon("download")}TXT</button><button data-a="save">${icon("bookmark")}Guardar</button>${d.savedId ? btn("delete", "trash", "Eliminar lista") : ""}</div>
 <div id="list"></div></section></div>`;
  if (src) {
    const image = new Image();
    image.onload = () => {
      if (d !== deck || !$("#canvas")) return;
      d.image = image;
      const small = Math.max(image.naturalWidth, image.naturalHeight) < 1200;
      const res = $("#resolution");
      res.innerHTML = `<small>${image.naturalWidth} × ${image.naturalHeight} px</small>`;
      if (small && d.raw) {
        res.classList.add("low");
        res.insertAdjacentHTML(
          "beforeend",
          `<p>Con esta resolución pueden perderse cartas o copias. ${d.upload ? "Prueba el enlace de X para buscar la imagen original." : "Si tienes una foto de mayor resolución, súbela para comparar."}</p>
        <button class="smallbtn" data-a="${d.upload ? "link" : "upload"}">${d.upload ? icon("x") + "Pegar enlace de X" : icon("upload") + "Subir otra imagen"}</button>`,
        );
      }
      draw();
      if (d.upload && !d.file) URL.revokeObjectURL(src);
    };
    image.src = src;
  }
  update();
}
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
  ctx.drawImage(
    im,
    (-im.width * s) / 2,
    (-im.height * s) / 2,
    im.width * s,
    im.height * s,
  );
  $("#canvas").replaceChildren(canvas);
  items.forEach((c, i) => {
    if (!c.quad) return;
    const [x, y] = c.quad[0];
    const pin = document.createElement("button");
    pin.className = "pin" + (c.excluded ? " off" : "");
    pin.style.left = Math.min(94, Math.max(0, x * 100)) + "%";
    pin.style.top = Math.min(94, Math.max(0, y * 100)) + "%";
    pin.textContent = c.excluded ? "×" : c.qty;
    pin.title = card(c.id).name;
    pin.onclick = () => edit(i);
    $("#canvas").append(pin);
  });
}
function update() {
  const { items } = deck,
    obj = counts(items),
    main = total(obj),
    leads = Object.keys(obj).filter(leader),
    id = leads[0],
    review = items.filter((c) => c.review && !c.excluded).length;
  $("#name").textContent = card(id).name || "Revisar mazo";
  const over = Object.keys(obj).filter(
    (k) => !leader(k) && obj[k] > 4 && k !== "OP18-093",
  );
  $("#status").innerHTML =
    `<div class="row"><span class="tag ${main === 50 ? "ok" : "warn"}">${main}/50 cartas</span><span class="tag ${leads.length === 1 && obj[id] === 1 ? "ok" : "warn"}">${leads.reduce((n, k) => n + obj[k], 0)} líder</span>${review ? '<span class="tag warn">' + review + " por revisar</span>" : ""}</div>
 ${over.length ? "<p>Revisa las copias de " + over.join(", ") + "</p>" : ""}
 ${deck.raw ? "<p>Comprueba las cantidades, los premios y las cartas tapadas. Pulsa una carta para corregirla.</p>" : main !== 50 ? "<p>Lista parcial. Confirma las cantidades antes de importarla.</p>" : ""}`;
  const line = (
    { id, qty, excluded, review, key, reason, die },
    i,
  ) => `<div class="line ${excluded ? "excluded" : ""}"><button data-edit="${i}"><img alt="" src="/card/${esc(key || card(id).key)}"><span>${esc(card(id).name)}<small>${dots(id)} ${esc(id)} ${leader(id) ? "· Líder" : ""} ${review ? "· Revisar" : ""} ${die ? "· Dado" : ""} ${esc(reason || "")}</small></span></button>
 ${excluded ? '<button data-restore="' + i + '" class="smallbtn">Incluir</button>' : `<div class="step"><button aria-label="Restar" data-delta="-1" data-index="${i}">−</button><b>${qty}</b><button aria-label="Sumar" data-delta="1" data-index="${i}">+</button></div>`}${btn("exclude", "close", "Quitar").replace("data-a", 'data-index="' + i + '" data-a')}</div>`;
  const indexed = items.map((c, i) => [c, i]);
  $("#list").innerHTML =
    (items.length
      ? indexed
          .filter(([c]) => !c.excluded)
          .sort(([a], [b]) => Number(leader(b.id)) - Number(leader(a.id)))
          .map((pair) => line(...pair))
          .join("")
      : "<p>No se han localizado cartas. Prueba otro encuadre o añade cartas del catálogo.</p>") +
    (items.some((c) => c.excluded)
      ? "<h3>Apartadas</h3>" +
        indexed
          .filter(([c]) => c.excluded)
          .map((pair) => line(...pair))
          .join("")
      : "");
  if ($("#fanview"))
    $("#fanview").innerHTML = items
      .map(
        (c, i) =>
          '<button data-edit="' +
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
    Object.keys({ ...obj, ...m.deck }).reduce(
      (n, k) => n + Math.abs((obj[k] || 0) - (m.deck[k] || 0)),
      0,
    );
  matches.sort((a, b) => diff(a) - diff(b));
  const core = Object.keys(
    Object.assign({}, ...matches.map((m) => m.deck)),
  ).filter(
    (k) =>
      k !== id &&
      !obj[k] &&
      matches.filter((m) => m.deck[k]).length >= 0.6 * matches.length,
  );
  $("#compare").innerHTML = matches.length
    ? `<section class="panel"><h3>Comparar con GumGum</h3><p>${matches.length} listas del mismo líder en la muestra. ${
        !diff(matches[0])
          ? "Hay una lista idéntica."
          : "La más parecida comparte " +
            Object.keys(obj)
              .filter((k) => k !== id && matches[0].deck[k])
              .reduce((n, k) => n + Math.min(obj[k], matches[0].deck[k]), 0) +
            " cartas."
      }</p>
 <a class="more" target="_blank" rel="noopener" href="${esc(matches[0].url)}">Consultar lista ${icon("external")}</a>
 ${
   matches.length >= 2 && core.length
     ? "<p>Frecuentes en esas listas y ausentes aquí</p>" +
       core
         .slice(0, 6)
         .map(
           (k) =>
             '<button class="smallbtn" data-suggest="' +
             k +
             '">' +
             esc(card(k).name) +
             " +</button>",
         )
         .join("")
     : ""
 }</section>`
    : "";
  draw();
}
function edit(i, initial) {
  const c = deck.items[i];
  let selected = initial || c?.id;
  dialog(
    c ? "Corregir carta" : "Añadir carta",
    `<input type="search" placeholder="Nombre o código, p. ej. OP09-042" aria-label="Buscar carta" id="find"><div id="results"></div><div class="between"><input type="number" aria-label="Copias" style="width:80px" min="1" max="50" value="${c?.qty || 1}" id="qty"><button class="primary" id="confirm">Confirmar</button></div>`,
  );
  function search() {
    const q = $("#find").value.toLowerCase().trim();
    const ids = q
      ? Object.keys(cards)
          .filter((k) => (k + " " + card(k).name).toLowerCase().includes(q))
          .slice(0, 60)
      : [
          ...new Set(
            [
              selected,
              ...(c?.choices || []),
              ...Object.keys(cards).slice(0, 8),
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
        .join("") || "<p>Sin resultados en el catálogo.</p>";
    $("#confirm").disabled = !selected || !ids.includes(selected);
  }
  $("#results").onclick = (e) => {
    const el = e.target.closest("[data-id]");
    if (el) {
      selected = el.dataset.id;
      search();
    }
  };
  $("#find").oninput = search;
  search();
  $("#confirm").onclick = () => {
    const qty = Number($("#qty").value);
    if (!selected || !Number.isInteger(qty) || qty < 1 || qty > 50) return;
    const item = {
      ...c,
      id: selected,
      qty,
      key: card(selected).key,
      review: false,
      reason: "",
      excluded: false,
    };
    if (c) deck.items[i] = item;
    else deck.items.push(item);
    modal.close();
    update();
  };
}
async function clip(obj) {
  try {
    await navigator.clipboard.writeText(txt(obj));
    toast(
      "Lista copiada · " +
        total(obj) +
        " cartas + " +
        Object.keys(obj).filter(leader).length +
        " líder",
    );
  } catch {
    dialog(
      "Copiar lista",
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
  toast("Guardado en este navegador");
}
function profiles() {
  const handles = [
    ...new Set([...feed.posts.map((d) => d.author), ...get("profiles")]),
  ];
  dialog(
    "Perfiles de X",
    `<p>Consulta las publicaciones de un perfil público. X puede limitar el acceso al historial. Los enlaces individuales funcionan por separado.</p><form><label for="handle">Usuario de X</label><input id="handle" placeholder="@usuario" required><button class="primary">Consultar perfil</button></form><div class="row" style="flex-wrap:wrap">${handles.map((h) => '<button class="smallbtn" data-h="' + esc(h) + '">@' + esc(h) + "</button>").join("")}</div><div id="links"></div>`,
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
    box.textContent = "Consultando…";
    let links = [
      ...new Set(
        feed.posts
          .filter((d) => d.author.toLowerCase() === h.toLowerCase())
          .map((d) => d.url),
      ),
    ];
    try {
      links = [...new Set([...(await api("profile/" + h)), ...links])];
      box.textContent = links.length
        ? "Publicaciones disponibles"
        : "No hay resultados públicos.";
    } catch (e) {
      box.textContent = e.message + (links.length ? " En caché…" : "");
    }
    for (const url of links) {
      const b = document.createElement("button");
      b.textContent = "Analizar " + url.split("/").pop();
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
    if (a === "quick") return clip(d.deck);
    return openDeck(d);
  }
  if (!b) return;
  if (ds.tab) {
    tab = ds.tab;
    tournaments();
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
      toast("Meta actualizado");
    } catch (e) {
      toast(e.message);
    }
    b.disabled = false;
    return;
  }
  if (!deck) return;
  const i = Number(ds.index),
    c = deck.items[i],
    obj = counts(deck.items);
  if (a === "back") {
    history.back();
    return;
  }
  if (ds.edit !== undefined) return edit(Number(ds.edit));
  if (ds.suggest) return edit(-1, ds.suggest);
  if (a === "add") return edit(-1);
  if (ds.delta) {
    c.qty = Math.min(50, Math.max(1, c.qty + Number(ds.delta)));
    c.review = false;
  }
  if (a === "exclude") {
    if (c.excluded) deck.items.splice(i, 1);
    else c.excluded = true;
  }
  if (ds.restore !== undefined) deck.items[ds.restore].excluded = false;
  if (a === "raw" || a === "transcribed") {
    deck.raw = a === "raw";
    deck.items = deck.raw
      ? structuredClone(deck.scan.items)
      : fromList(deck.reference || deck.deck);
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
      const { image, ...current } = deck;
      builds = builds.map((b) =>
        b.file === current.file ? structuredClone(current) : b,
      );
      if (current.raw && !target.items && target.scan) {
        return openDeck(
          { ...target, items: structuredClone(target.scan.items), raw: true },
          builds,
        );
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
    for (const c of deck.items)
      if (c.quad) c.quad = c.quad.map(([x, y]) => [1 - y, x]);
  }
  if (a === "zoom" && $("#canvas canvas")) {
    dialog(
      "Imagen del mazo",
      '<div class="zoom"><img alt="Ampliación" src="' +
        $("#canvas canvas").toDataURL("image/jpeg", 0.95) +
        '"></div>',
    );
    $(".zoom img").onclick = (e) => e.target.classList.toggle("big");
    return;
  }
  if (a === "save") return save();
  if (a === "delete" && confirm("¿Eliminar esta lista guardada?")) {
    saved = saved.filter((d) => d.savedId !== deck.savedId);
    put("saved", saved);
    location.hash = "guardados";
    return;
  }
  if (a === "copy") return clip(obj);
  if (a === "download") {
    if (!complete(obj))
      toast("TXT parcial. Comprueba que haya un líder y 50 cartas.");
    const link = document.createElement("a");
    link.download =
      "DeckLens-" +
      (Object.keys(obj).find(leader) || "mazo") +
      (deck.variant ? "-" + deck.variant : "") +
      (complete(obj) ? "" : "-parcial") +
      ".txt";
    link.href = URL.createObjectURL(
      new Blob([txt(obj) + "\n"], { type: "text/plain" }),
    );
    link.click();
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
  if (!modal.open && e.clipboardData.files[0])
    analyze(e.clipboardData.files[0]);
};
try {
  [cards, feed] = await Promise.all([api("catalog"), api("feed")]);
  window.onhashchange = route;
  route();
} catch (e) {
  root.textContent = e.message;
}
