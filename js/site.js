// Progressive enhancements only: the page is complete without this file.
(() => {
  "use strict";
  const root = document.documentElement;
  const $$ = (selector, scope = document) => [...scope.querySelectorAll(selector)];

  // ---- Theme toggle (initial theme is set inline in <head> to avoid a flash) ----
  const toggle = document.querySelector(".theme-toggle");
  const syncToggle = () => toggle?.setAttribute("aria-pressed", String(root.dataset.theme === "dark"));
  toggle?.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    localStorage.setItem("theme", root.dataset.theme);
    syncToggle();
  });
  syncToggle();

  // ---- Toast feedback for clipboard actions ----
  const toast = Object.assign(document.createElement("div"), { className: "toast", role: "status" });
  document.body.append(toast);
  const say = (message) => {
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(say.timer);
    say.timer = setTimeout(() => toast.classList.remove("show"), 1800);
  };

  // ---- Publication filters ----
  const chips = $$(".chip[data-filter]");
  chips.forEach((chip) => chip.addEventListener("click", () => {
    const filter = chip.dataset.filter;
    chips.forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
    $$(".pub").forEach((pub) => { pub.hidden = filter !== "all" && pub.dataset.type !== filter; });
  }));

  // ---- Copy BibTeX: citations.bib is the single source of truth ----
  const BIB_URL = "citations.bib";
  let bibCache;
  const loadBib = async () => (bibCache ??= fetch(BIB_URL).then((r) => {
    if (!r.ok) throw new Error(r.statusText);
    return r.text();
  }));
  const extractEntry = (bib, key) => {
    const start = bib.search(new RegExp(`@\\w+\\{${key},`));
    if (start < 0) return null;
    const next = bib.indexOf("\n@", start + 1);
    return bib.slice(start, next < 0 ? undefined : next).trim();
  };
  $$(".cite").forEach((button) => button.addEventListener("click", async () => {
    try {
      const entry = extractEntry(await loadBib(), button.dataset.key);
      if (!entry) throw new Error("entry not found");
      await navigator.clipboard.writeText(entry);
      say("BibTeX copied");
    } catch {
      window.location.href = BIB_URL; // file:// or clipboard blocked: show the file instead
    }
  }));

  // ---- Scroll spy for the nav ----
  const navLinks = new Map($$(".nav-links a[href^='#']").map((a) => [a.getAttribute("href").slice(1), a]));
  const spy = new IntersectionObserver((entries) => entries.forEach((entry) => {
    const link = navLinks.get(entry.target.id);
    if (link && entry.isIntersecting) {
      navLinks.forEach((a) => a.removeAttribute("aria-current"));
      link.setAttribute("aria-current", "true");
    }
  }), { rootMargin: "-45% 0px -50% 0px" });
  navLinks.forEach((_, id) => { const el = document.getElementById(id); if (el) spy.observe(el); });

  // ---- Gentle reveal on scroll (skipped when the user prefers reduced motion) ----
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const reveal = new IntersectionObserver((entries) => entries.forEach((entry) => {
      if (entry.isIntersecting) { entry.target.classList.add("in"); reveal.unobserve(entry.target); }
    }), { rootMargin: "0px 0px -8% 0px" });
    $$(".card, .pub, .timeline li, .career li, .flagship, .writing-list li").forEach((el) => {
      el.classList.add("reveal");
      reveal.observe(el);
    });
  }
})();
