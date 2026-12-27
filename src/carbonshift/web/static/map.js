// The map: drag to move, scroll or pinch to zoom, click a place to choose it.
// Countries are drawn on a canvas, which stays smooth on a phone. Places are SVG on top.

import { AREAS, HEIGHT, WIDTH, groups, project } from "./geo.js";

const SVG = "http://www.w3.org/2000/svg";
const TOGETHER = 22; // pixels between places that share a dot
const CLICK = 5; // pixels a pointer may move and still be a click
const CLOSEST = 30; // times the whole world
const LEVELS = [0.35, 2]; // pixels per unit where the borders get more detail
const REDRAW = 160; // milliseconds between drawings of the land while the map moves
const MARGIN = 1.4; // the land is drawn larger than the frame, so that there is some to drag in
export const calm = matchMedia("(prefers-reduced-motion: reduce)");

function svg(tag, attributes, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

// countries: from map.json. colourOf(country): a colour, or null when it has no single one.
// describe(country) and choose(place) talk to the rest of the page.
export function createMap(frame, { countries, colourOf, describe, choose }) {
  const [canvas, layer, tip] = ["canvas", "svg", ".tip"].map((s) => frame.querySelector(s));
  const pen = canvas.getContext("2d");
  Object.assign(canvas.style, {
    position: "absolute",
    inset: `${(1 - MARGIN) * 50}%`,
    width: `${MARGIN * 100}%`,
    height: `${MARGIN * 100}%`,
  });
  const land = countries.map((c) => ({ ...c, shapes: c.paths.map((path) => new Path2D(path)) }));

  let size; // unknown until the frame has been measured
  const camera = { x: WIDTH / 2, y: HEIGHT / 2, k: 0.1 }; // the centre, and pixels per unit
  let area = "World";
  let touched = false; // moved by hand, so a new size must not move it back
  let flight = 0;
  let waiting = 0;
  let dots = []; // what is on the screen now: groups of places, with x and y in pixels
  let places = []; // { place, at: [x, y] in units, role, faded, colour, name }

  // ---------- Camera ----------

  const furthest = () => size.w / WIDTH;
  const toScreen = ([x, y]) => [(x - camera.x) * camera.k + size.w / 2, (y - camera.y) * camera.k + size.h / 2];

  function limit(view) {
    const k = Math.min(furthest() * CLOSEST, Math.max(furthest(), view.k));
    const [halfW, halfH] = [size.w / 2 / k, size.h / 2 / k];
    const inside = (value, half, length) => (2 * half >= length ? length / 2 : Math.min(length - half, Math.max(half, value)));
    return { k, x: inside(view.x, halfW, WIDTH), y: inside(view.y, halfH, HEIGHT) };
  }

  function look(view) {
    Object.assign(camera, limit(view));
    waiting ||= requestAnimationFrame(() => {
      waiting = 0;
      moveLand();
      drawPlaces();
    });
  }

  function fly(goal) {
    cancelAnimationFrame(flight);
    goal = limit(goal);
    if (calm.matches) return look(goal);
    const [start, begun] = [{ ...camera }, performance.now()];
    const step = (now) => {
      const t = Math.min(1, Math.max(0, now - begun) / 700);
      const eased = 1 - (1 - t) ** 3;
      const k = start.k * (goal.k / start.k) ** eased;
      // Follow the zoom, so that the goal does not leave the screen on the way
      const share = goal.k === start.k ? eased : (1 / start.k - 1 / k) / (1 / start.k - 1 / goal.k);
      look({ k, x: start.x + (goal.x - start.x) * share, y: start.y + (goal.y - start.y) * share });
      if (t < 1) flight = requestAnimationFrame(step);
    };
    flight = requestAnimationFrame(step);
  }

  function fit(points, margin) {
    const [xs, ys] = [points.map((p) => p[0]), points.map((p) => p[1])];
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const k = Math.min((size.w - 2 * margin) / (x1 - x0 || 1), (size.h - 2 * margin) / (y1 - y0 || 1));
    return { k, x: (x0 + x1) / 2, y: (y0 + y1) / 2 };
  }
  function areaView() {
    const [west, south, east, north] = AREAS[area];
    return fit([project(north, west), project(south, east)], 8);
  }

  // Zoom around a point on the screen, which stays where it is
  function zoomed(factor, [px, py] = [size.w / 2, size.h / 2]) {
    const k = limit({ ...camera, k: camera.k * factor }).k;
    const move = 1 / camera.k - 1 / k;
    return { k, x: camera.x + (px - size.w / 2) * move, y: camera.y + (py - size.h / 2) * move };
  }

  // ---------- Drawing ----------

  let theme;
  function readTheme() {
    const probe = frame.appendChild(document.createElement("i"));
    theme = Object.fromEntries(
      ["sea", "land", "page"].map((name) => {
        probe.style.color = `var(--${name})`;
        return [name, getComputedStyle(probe).color];
      }),
    );
    probe.remove();
  }

  // Drawing all borders takes too long to do for every frame, so the finished picture
  // follows the camera and is drawn again now and then
  let drawn; // the camera of the picture
  let drawnAt = 0;
  let later = 0;
  function moveLand() {
    clearTimeout(later);
    const wait = REDRAW - (performance.now() - drawnAt);
    if (!drawn || wait <= 0) drawLand();
    else later = setTimeout(() => requestAnimationFrame(drawLand), wait);
    const [x, y] = [(drawn.x - camera.x) * camera.k, (drawn.y - camera.y) * camera.k];
    canvas.style.transform = `translate(${x}px, ${y}px) scale(${camera.k / drawn.k})`;
  }

  function drawLand() {
    drawn = { ...camera };
    drawnAt = performance.now();
    canvas.style.transform = "";
    const dense = canvas.width / (size.w * MARGIN);
    const [w, h] = [size.w * MARGIN, size.h * MARGIN];
    pen.setTransform(dense, 0, 0, dense, 0, 0);
    pen.fillStyle = theme.sea;
    pen.fillRect(0, 0, w, h);
    const [left, top] = [w / 2 - camera.x * camera.k, h / 2 - camera.y * camera.k];
    pen.setTransform(dense * camera.k, 0, 0, dense * camera.k, dense * left, dense * top);
    pen.lineWidth = 1 / camera.k;
    pen.strokeStyle = theme.page;
    const [x0, y0] = [-left / camera.k, -top / camera.k];
    const [x1, y1] = [x0 + w / camera.k, y0 + h / camera.k];
    const level = LEVELS.filter((k) => camera.k > k).length;
    for (const { code, shapes, box } of land) {
      if (box[0] > x1 || box[2] < x0 || box[1] > y1 || box[3] < y0) continue;
      const shape = shapes[level];
      const colour = colourOf(code);
      pen.fillStyle = colour ?? theme.land;
      pen.globalAlpha = colour ? 0.62 : 1;
      pen.fill(shape);
      pen.globalAlpha = 1;
      pen.stroke(shape);
    }
  }

  function drawPlaces() {
    const points = places.map((p) => {
      const [x, y] = toScreen(p.at);
      return { ...p, x, y, alone: p.role === "today" };
    });
    dots = groups(points, TOGETHER);
    const visible = dots.filter(([{ x, y }]) => x > -20 && x < size.w + 20 && y > -20 && y < size.h + 20);
    layer.replaceChildren(...route(points), ...[...visible].reverse().map(dot), ...names(visible));
  }

  function route(points) {
    const [from, to] = ["today", "chosen"].map((role) => points.find((p) => p.role === role));
    if (!from || !to) return [];
    const bend = [(from.x + to.x) / 2 + (to.y - from.y) * 0.18, (from.y + to.y) / 2 - (to.x - from.x) * 0.18];
    const d = `M${from.x} ${from.y}Q${bend} ${to.x} ${to.y}`;
    // The line is drawn again for every frame, so the clock decides how far it has moved
    const moving = `animation-delay:-${Math.round(performance.now() % 1000)}ms`;
    return [svg("path", { class: "route-edge", d }), svg("path", { class: "route", d, style: moving })];
  }

  function dot([first, ...others]) {
    const { x, y, role, colour, faded, dark } = first;
    const radius = role ? 13 : others.length ? 12 : 9;
    const node = svg("g", { class: `dot ${role ?? ""}`, opacity: faded && !role ? 0.45 : 1 });
    if (role === "chosen") node.append(svg("circle", { class: "ring", cx: x, cy: y, r: radius + 4 }));
    node.append(svg("circle", { class: "spot", cx: x, cy: y, r: radius, ...(role !== "today" && { fill: colour }) }));
    if (others.length) node.append(svg("text", { x, y: y + 4.5, fill: dark ? "#fff" : "#17201c" }, String(others.length + 1)));
    return node;
  }

  // Names where there is room: today and the chosen place first, then the best ranked
  function names(visible) {
    const hits = (a) => (b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
    const spots = visible.map(([{ x, y }]) => [x - 12, y - 12, x + 12, y + 12]);
    const texts = [];
    const order = [...visible].sort(([a], [b]) => (b.role ? 1 : 0) - (a.role ? 1 : 0));
    return order.flatMap(([p, ...others]) => {
      if (!p.role && (p.faded || camera.k < furthest() * 7)) return [];
      const cities = new Set([p, ...others].map((o) => o.name));
      const text = p.role === "today" ? `${p.name}, today` : cities.size > 1 && !p.role ? `${p.name} +${cities.size - 1}` : p.name;
      const width = text.length * (p.role ? 8 : 7);
      for (const side of [1, -1]) {
        const start = p.x + side * (p.role ? 21 : 16);
        const box = [Math.min(start, start + side * width), p.y - 9, Math.max(start, start + side * width), p.y + 9];
        // The two that matter may cover a dot, but never each other
        const covers = texts.some(hits(box)) || (!p.role && spots.some(hits(box)));
        if (covers || box[0] < 0 || box[2] > size.w) continue;
        texts.push(box);
        const anchor = side === 1 ? "start" : "end";
        return [svg("text", { class: p.role ? "name main" : "name", x: start, y: p.y + 5, "text-anchor": anchor }, text)];
      }
      return [];
    });
  }

  // ---------- Pointer ----------

  const pointers = new Map();
  let pressed; // where the first pointer went down, until it is a drag

  const position = (event) => {
    const { left, top } = frame.getBoundingClientRect();
    return [event.clientX - left, event.clientY - top];
  };
  const spread = () => {
    const [a, b] = [...pointers.values()];
    return { middle: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], width: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1 };
  };
  const nearest = ([x, y], reach) => {
    const near = dots.map((group) => ({ group, away: Math.hypot(group[0].x - x, group[0].y - y) }));
    near.sort((a, b) => a.away - b.away);
    return near[0]?.away < reach ? near[0].group : undefined;
  };

  function byHand() {
    cancelAnimationFrame(flight);
    touched = true;
    frame.classList.add("used");
  }

  layer.addEventListener("pointerdown", (event) => {
    if (event.button) return;
    layer.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, position(event));
    pressed = pointers.size === 1 ? position(event) : undefined;
    tip.hidden = true;
  });

  layer.addEventListener("pointermove", (event) => {
    const now = position(event);
    const before = pointers.get(event.pointerId);
    if (!before) return hover(event, now);
    if (pressed && Math.hypot(now[0] - pressed[0], now[1] - pressed[1]) < CLICK) return;
    pressed = undefined;
    byHand();
    frame.classList.add("dragging");
    const old = pointers.size > 1 ? spread() : { middle: before, width: 1 };
    pointers.set(event.pointerId, now);
    const next = pointers.size > 1 ? spread() : { middle: now, width: 1 };
    const view = zoomed(next.width / old.width, old.middle);
    look({ k: view.k, x: view.x - (next.middle[0] - old.middle[0]) / view.k, y: view.y - (next.middle[1] - old.middle[1]) / view.k });
  });

  const release = (event) => {
    if (!pointers.delete(event.pointerId)) return;
    if (!pointers.size) frame.classList.remove("dragging");
    if (pressed && event.type === "pointerup") click(pressed, event.pointerType === "mouse" ? 18 : 28);
    pressed = undefined;
  };
  layer.addEventListener("pointerup", release);
  layer.addEventListener("pointercancel", release);
  layer.addEventListener("pointerleave", () => (tip.hidden = true));

  function click(point, reach) {
    const group = nearest(point, reach);
    if (!group || group[0].role === "today") return;
    const cities = new Set(group.map((p) => p.name));
    const canSplit = cities.size > 1 && camera.k < furthest() * CLOSEST * 0.9;
    if (canSplit && !group[0].role) {
      byHand();
      const view = fit(group.map((p) => p.at), 90);
      fly({ ...view, k: Math.max(camera.k * 1.6, Math.min(view.k, camera.k * 6)) });
    } else choose(group[0].place);
  }

  layer.addEventListener(
    "wheel",
    (event) => {
      event.preventDefault();
      byHand();
      const lines = event.deltaMode === 1 ? 20 : 1;
      look(zoomed(Math.exp(-Math.max(-120, Math.min(120, event.deltaY * lines)) * 0.004), position(event)));
    },
    { passive: false },
  );

  function hover(event, [x, y]) {
    if (event.pointerType !== "mouse") return;
    const group = nearest([x, y], 16);
    layer.style.cursor = group && group[0].role !== "today" ? "pointer" : "";
    const unit = [camera.x + (x - size.w / 2) / camera.k, camera.y + (y - size.h / 2) / camera.k];
    const country = !group && land.find(({ box, shapes }) => {
      const maybe = unit[0] >= box[0] && unit[0] <= box[2] && unit[1] >= box[1] && unit[1] <= box[3];
      if (maybe) pen.setTransform(1, 0, 0, 1, 0, 0);
      return maybe && pen.isPointInPath(shapes[1], ...unit);
    });
    tip.hidden = !group && !country;
    if (tip.hidden) return;
    tip.replaceChildren(...(group ? group.slice(0, 6).map((p) => p.label) : [describe(country)]).map((text) => {
      const line = document.createElement("div");
      line.textContent = text;
      return line;
    }));
    tip.style.transform = `translate(${Math.min(x + 14, size.w - tip.offsetWidth - 8)}px, ${Math.min(y + 14, size.h - tip.offsetHeight - 8)}px)`;
  }

  // ---------- For the page ----------

  new ResizeObserver(([{ contentRect }]) => {
    size = { w: contentRect.width || 1, h: contentRect.height || 1 };
    const dense = Math.min(2, devicePixelRatio || 1) * MARGIN;
    [canvas.width, canvas.height] = [Math.round(size.w * dense), Math.round(size.h * dense)];
    drawn = undefined; // a new size empties the picture
    cancelAnimationFrame(flight);
    look(touched ? camera : areaView());
  }).observe(frame);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    readTheme();
    drawn = undefined;
    if (size) look(camera);
  });
  readTheme();

  return {
    show(list) {
      places = list.map((p) => ({ ...p, at: project(p.lat, p.lon) }));
      if (size) look(camera);
    },
    goTo(name) {
      area = name;
      touched = false;
      if (size) fly(areaView());
    },
    zoom(factor) {
      byHand();
      fly(zoomed(factor));
    },
  };
}
