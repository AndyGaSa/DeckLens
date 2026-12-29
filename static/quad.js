// Project the unit square onto the four corners, sampling pixel centres.
export function rectify(source, points) {
  const out = document.createElement("canvas");
  out.width = 210;
  out.height = 294;
  const ctx = out.getContext("2d"),
    image = ctx.createImageData(210, 294);
  const x0 = Math.floor(Math.min(...points.map((p) => p[0]))),
    y0 = Math.floor(Math.min(...points.map((p) => p[1])));
  const w = Math.ceil(Math.max(...points.map((p) => p[0]))) - x0,
    h = Math.ceil(Math.max(...points.map((p) => p[1]))) - y0;
  const pixels = source.getContext("2d").getImageData(x0, y0, w, h).data;
  const [[a, b], [c, d], [e, f], [g, j]] = points.map(([x, y]) => [x - x0, y - y0]);
  const det = (c - e) * (j - f) - (g - e) * (d - f);
  const m = ((a - c + e - g) * (j - f) - (b - d + f - j) * (g - e)) / det;
  const n = ((c - e) * (b - d + f - j) - (d - f) * (a - c + e - g)) / det;
  for (let y = 0; y < 294; y++)
    for (let x = 0; x < 210; x++) {
      const u = (x + 0.5) / 210,
        v = (y + 0.5) / 294,
        t = 1 + m * u + n * v;
      const px = Math.min(
        w - 1,
        Math.max(0, Math.floor((a + (c - a + m * c) * u + (g - a + n * g) * v) / t)),
      );
      const py = Math.min(
        h - 1,
        Math.max(0, Math.floor((b + (d - b + m * d) * u + (j - b + n * j) * v) / t)),
      );
      const i = 4 * (py * w + px),
        k = 4 * (y * 210 + x);
      for (let z = 0; z < 4; z++) image.data[k + z] = pixels[i + z];
    }
  ctx.putImageData(image, 0, 0);
  return out;
}

export function selection(view, source) {
  const W = (view.width = source.width),
    H = (view.height = source.height);
  const ctx = view.getContext("2d");
  let points, drag;
  const clamp = (v, max) => Math.max(0, Math.min(v, max));
  function draw() {
    const unit = W / view.getBoundingClientRect().width;
    ctx.drawImage(source, 0, 0);
    ctx.beginPath();
    ctx.rect(0, 0, W, H);
    points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.closePath();
    ctx.fillStyle = "#06112699";
    ctx.fill("evenodd");
    ctx.beginPath();
    points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.closePath();
    ctx.strokeStyle = "#ffb623";
    ctx.lineWidth = 2 * unit;
    ctx.stroke();
    ctx.fillStyle = "#ffb62318";
    ctx.fill();
    points.forEach(([x, y], i) => {
      ctx.beginPath();
      ctx.arc(x, y, 7 * unit, 0, Math.PI * 2);
      ctx.fillStyle = i ? "#fff" : "#ffb623";
      ctx.fill();
      ctx.strokeStyle = "#16263b";
      ctx.stroke();
    });
  }
  function reset() {
    const single = Math.abs(W / H - 5 / 7) < 0.06;
    const x = single ? W * 0.49 : Math.min(W * 0.18, H * 0.18),
      y = single ? H * 0.49 : x * 1.4;
    points = [
      [-x, -y],
      [x, -y],
      [x, y],
      [-x, y],
    ].map(([u, v]) => [W / 2 + u, H / 2 + v]);
    drag = null;
    draw();
  }
  function pos(ev) {
    const r = view.getBoundingClientRect();
    return [((ev.clientX - r.left) * W) / r.width, ((ev.clientY - r.top) * H) / r.height];
  }
  function move(x, y) {
    const xs = points.map((p) => p[0]),
      ys = points.map((p) => p[1]);
    const dx = Math.max(-Math.min(...xs), Math.min(W - Math.max(...xs), x));
    const dy = Math.max(-Math.min(...ys), Math.min(H - Math.max(...ys), y));
    points = points.map(([u, v]) => [u + dx, v + dy]);
  }
  view.onpointerdown = (ev) => {
    if (drag || ev.button !== 0 || view.inert) return;
    const [x, y] = pos(ev),
      scale = view.getBoundingClientRect().width / W;
    const distances = points.map(([u, v]) => Math.hypot(u - x, v - y) * scale);
    const i = Math.min(...distances) <= 22 ? distances.indexOf(Math.min(...distances)) : -1;
    if (
      i < 0 &&
      !points.every(([a, b], k) => {
        const [c, d] = points[(k + 1) % 4];
        return (c - a) * (y - b) >= (d - b) * (x - a);
      })
    ) {
      move(x - points.reduce((s, p) => s + p[0] / 4, 0), y - points.reduce((s, p) => s + p[1] / 4, 0));
    }
    drag = { id: ev.pointerId, i, x, y };
    view.setPointerCapture(ev.pointerId);
    draw();
  };
  view.onpointermove = (ev) => {
    if (drag?.id !== ev.pointerId) return;
    const [x, y] = pos(ev),
      { i } = drag;
    if (i < 0) move(x - drag.x, y - drag.y);
    else {
      const q = points.slice();
      q[i] = [clamp(x, W), clamp(y, H)];
      if (
        !q.every(([a, b], k) => {
          const [c, d] = q[(k + 1) % 4],
            [e, f] = q[(k + 2) % 4];
          return (c - a) * (f - b) - (d - b) * (e - a) > 80 && Math.hypot(c - a, d - b) > 12;
        })
      )
        return;
      points = q;
    }
    drag.x = x;
    drag.y = y;
    draw();
  };
  view.onlostpointercapture = () => {
    drag = null;
  };
  reset();
  return {
    reset,
    rotate() {
      points.unshift(points.pop());
      draw();
    },
    points: () => points.map((p) => p.slice()),
  };
}
