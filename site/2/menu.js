/* The menu: the layered drawer from the menu-navigations set. The engine is copied as it is; the drawer itself is at the bottom.
   Set up in index.html (look for `layered(`), styled in menu.css. */
/* Shared engine. No dependencies.
   Motion is CSS transitions (menu.css) switched by one class, so a menu can be
   closed half-way through opening and turns round smoothly from where it is. */
export const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/* h("div.mn-x", {attrs}, ...children). Falsy children are skipped. */
export function h(sel, props = {}, ...kids) {
  const [tag, ...cls] = sel.split(".");
  const el = document.createElement(tag || "div");
  if (cls.length) el.className = cls.join(" ");
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === "style") for (const [p, x] of Object.entries(v)) x != null && el.style.setProperty(p, x);
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat(9).filter((k) => k != null && k !== false && k !== ""));
  return el;
}
const SVG = {
  bars: '<path d="M2 5.5h12M2 10.5h12"/>', x: '<path d="M3.5 3.5l9 9M12.5 3.5l-9 9"/>',
  dots: '<path d="M5 5h.01M11 5h.01M5 11h.01M11 11h.01" stroke-width="2.6" stroke-linecap="round"/>',
  arrow: '<path d="M3 8h10M9 4l4 4-4 4"/>', back: '<path d="M13 8H3M7 4L3 8l4 4"/>', out: '<path d="M5 11l6-6M6 5h5v5"/>',
};
export const icon = (name) => {
  const s = h("span.mn-i", { "aria-hidden": "true" });
  s.innerHTML = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5">${SVG[name]}</svg>`;
  return s;
};
export const img = (src, cls = "img") => h(cls, { src, alt: "", draggable: "false", decoding: "async" });
/* i = place in the stagger. Every arriving thing gets one. */
export const anchor = (sel, l, i, ...kids) =>
  h(sel, { href: l.href || "#", style: { "--i": i }, target: l.target, rel: l.target ? "noopener" : null, "aria-current": l.current ? "page" : null }, ...(kids.length ? kids : [l.label]));
/* Text that rises out of an invisible edge. */
export const masked = (text) => h("span.mn-mask", {}, h("span.mn-mask-in", {}, text));
export const list = (cls, items) => h("ul." + cls, {}, items.map((x) => h("li", {}, x)));
/* The one button. Both words and both icons are stacked; CSS swaps them. */
export const toggle = (id, { text = true, open = "bars", words = ["Menu", "Close"] } = {}) =>
  h("button.mn-toggle", { type: "button", "aria-expanded": "false", "aria-controls": id, "aria-label": "Open menu" },
    text && h("span.mn-swap", { "aria-hidden": "true" }, h("span", {}, words[0]), h("span", {}, words[1])),
    h("span.mn-swap.mn-icons", { "aria-hidden": "true" }, icon(open), icon("x")));

let count = 0;
export const newId = () => "mn-panel-" + ++count;

/* parts: { bar, panel, scrim, button }. cfg:
   move   the page itself travels ("right" | "diagonal" | "drop" | "push")
   modal  page goes inert and scroll locks (default true)
   grow   () => void, called before opening to measure where a morph starts
   closeOnPanel  true or (event) => boolean: a click on the panel's empty space closes */
export function engine(name, parts, o, cfg = {}) {
  const { bar, panel, scrim, button } = parts, { move, modal = true, grow } = cfg;
  const els = [panel, scrim, bar].filter(Boolean), page = o.page, root = document.documentElement;
  if (!page) throw new Error(`menu-navigations: "${name}" needs { page }: the element that wraps the whole site`);
  if (els.some((e) => page.contains(e))) throw new Error("menu-navigations: the menu must be outside the page wrapper");
  const undo = [], on = (t, k, f, x) => { t.addEventListener(k, f, x); undo.push(() => t.removeEventListener(k, f, x)); };
  let open = false, run = 0, active = false, saved = null, after = null;

  for (const e of els) {
    e.classList.add("mn", "mn-" + name);
    for (const [k, v] of Object.entries(o.theme || {})) e.style.setProperty("--mn-" + k, v);
    if (o.speed) e.style.setProperty("--mn-t", reducedMotion() ? 0 : 1 / o.speed);
    (o.mount || document.body).append(e);
  }
  panel.inert = true;

  const lock = () => {
    if (saved || !modal) return;
    const gap = innerWidth - root.clientWidth, b = document.body;
    saved = [root.style.overflow, b.style.paddingRight];
    root.style.overflow = "hidden";
    if (gap) { b.style.paddingRight = `calc(${getComputedStyle(b).paddingRight} + ${gap}px)`; els.forEach((e) => e.style.setProperty("--mn-gap", gap + "px")); }
  };
  const unlock = () => { if (!saved) return; [root.style.overflow, document.body.style.paddingRight] = saved; saved = null; els.forEach((e) => e.style.removeProperty("--mn-gap")); };

  /* A page that moves is cut to exactly what was on screen, so the parts above
     and below the fold can't show, and it turns or shrinks around that window. */
  let top = 0;
  const frame = () => {
    const y = scrollY - top, vh = innerHeight;
    page.style.setProperty("--mn-y", y + "px"); page.style.setProperty("--mn-h", vh + "px");
    page.style.setProperty("--mn-cut", page.offsetHeight - y - vh + "px");
  };
  const arm = () => {
    if (!move || active) return;
    active = true; top = page.getBoundingClientRect().top + scrollY;
    if (o.speed) page.style.setProperty("--mn-t", reducedMotion() ? 0 : 1 / o.speed);
    const clear = (e) => /^(transparent|rgba\(0, 0, 0, 0\))$/.test(getComputedStyle(e).backgroundColor);
    let e = page; while (e && clear(e)) e = e.parentElement;
    page.style.setProperty("--mn-page", e ? getComputedStyle(e).backgroundColor : "#fff");
    for (const [k, v] of Object.entries(o.theme || {})) page.style.setProperty("--mn-" + k, v);
    frame(); page.setAttribute("data-mn-page", move);
  };
  const disarm = () => {
    if (!active) return; active = false;
    page.removeAttribute("data-mn-page"); page.classList.remove("mn-open");
    for (const p of [...page.style].filter((p) => p.startsWith("--mn-"))) page.style.removeProperty(p);
  };
  const settled = () => Promise.allSettled([...els.flatMap((e) => e.getAnimations({ subtree: true })), ...page.getAnimations()]
    .filter((a) => a.effect?.getComputedTiming().iterations !== Infinity).map((a) => a.finished));

  const set = async (next, instant) => {
    if (next === open) return;
    open = next; const mine = ++run;
    if (open) { lock(); arm(); grow?.(); }
    panel.getBoundingClientRect(); page.getBoundingClientRect(); // start from the state just set
    const quick = instant ? "none" : "";
    [...els, page].forEach((e) => e.classList.toggle("mn-still", !!quick));
    [...els, ...(move ? [page] : [])].forEach((e) => e.classList.toggle("mn-open", open));
    button.setAttribute("aria-expanded", String(open));
    button.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    panel.inert = !open; if (modal) page.inert = open;
    if (!open && !move) unlock();
    o.onToggle?.(open); cfg.onToggle?.(open);
    if (!instant) await settled();
    if (mine !== run) return; // it was turned round part-way: the newer call finishes the job
    if (!open) { disarm(); unlock(); const f = after; after = null; f?.(); }
    [...els, page].forEach((e) => e.classList.remove("mn-still"));
  };

  on(button, "click", () => set(!open));
  on(document, "keydown", (e) => {
    if (e.key !== "Escape" || !open || e.defaultPrevented) return;
    if (cfg.onEscape?.()) return;
    set(false); button.focus();
  });
  /* Anywhere that is not a link, a button or the panel's own surface closes it.
     The page is inert, so a click on it lands on whatever is behind. */
  on(document, "click", (e) => {
    if (!open || button.contains(e.target)) return;
    const a = e.target.closest?.("a");
    if (a && els.some((x) => x.contains(a))) {
      if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || a.target) return;
      const href = a.getAttribute("href") || "";
      if (o.onNavigate) { o.onNavigate(href, e, a); if (e.defaultPrevented) return void set(false); }
      if (href.startsWith("#")) { // same page: close first, then go there
        e.preventDefault();
        after = () => { const t = href.length > 1 && document.getElementById(decodeURIComponent(href.slice(1))); if (t) { history.pushState(null, "", href); t.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth" }); } };
        set(false);
      }
      return; // a real page link just navigates
    }
    if (e.target.closest?.("button") && els.some((x) => x.contains(e.target))) return;
    const c = cfg.closeOnPanel;
    if (panel.contains(e.target) && !(typeof c === "function" ? c(e) : c)) return;
    set(false);
  });
  if (!modal) on(document, "focusin", (e) => { if (open && !els.some((x) => x.contains(e.target))) set(false); });
  on(window, "resize", () => { if (active) frame(); if (open) grow?.(); });
  on(window, "pagehide", () => set(false, true)); // the Back button must not bring back an open menu

  return {
    el: panel, button, on, undo: (f) => undo.push(f),
    get isOpen() { return open; },
    open: () => set(true), close: () => set(false), toggle: () => set(!open),
    destroy() { run++; open = false; undo.splice(0).reverse().forEach((f) => f()); disarm(); unlock(); page.inert = false; page.classList.remove("mn-still"); els.forEach((e) => e.remove()); },
  };
}

const brandLink = (o) => h("a.mn-brand", { href: o.home || "/", "aria-label": `${o.brand || ""}, back to top`.trim() }, o.mark, o.brand);
const nav = (cls, id, ...kids) => h("nav.mn-panel" + cls, { id, "aria-label": "Main" }, ...kids);

export function layered(o) {
  const id = newId(), button = toggle(id), n = o.links.length, colors = o.layers || ["#ffd0bb", "#f75c03", "#0466e8", "#12348f"];
  const inner = h("div.mn-inner", {}, h("div.mn-side", {}, list("mn-small", (o.small || []).map((l, i) => anchor("a.mn-arrive", l, i))), list("mn-small", (o.legal || []).map((l, i) => anchor("a.mn-arrive", l, i + 3)))),
    list("mn-links", o.links.map((l, i) => anchor("a.mn-link", l, i))));
  const panel = nav("", id, colors.map((c, i) => h("div.mn-layer", { style: { "--k": i, background: c } })), inner);
  panel.style.setProperty("--n", colors.length);
  return engine("layered", { bar: h("div.mn-bar", {}, button, brandLink(o), o.cta && anchor("a.mn-cta", o.cta, 0)), panel, scrim: h("div.mn-scrim"), button }, o);
}
