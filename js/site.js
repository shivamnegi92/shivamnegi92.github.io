// Progressive enhancement only: the page is complete without this file.
(() => {
  "use strict";

  const toast = Object.assign(document.createElement("div"), { className: "toast", role: "status" });
  document.body.append(toast);
  const say = (message) => {
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(say.timer);
    say.timer = setTimeout(() => toast.classList.remove("show"), 1800);
  };

  // Copy BibTeX: citations.bib is the single source of truth.
  const BIB_URL = "citations.bib";
  let bibCache;
  const loadBib = () => (bibCache ??= fetch(BIB_URL).then((response) => {
    if (!response.ok) throw new Error(response.statusText);
    return response.text();
  }));
  const extractEntry = (bib, key) => {
    const start = bib.search(new RegExp(`@\\w+\\{${key},`));
    if (start < 0) return null;
    const next = bib.indexOf("\n@", start + 1);
    return bib.slice(start, next < 0 ? undefined : next).trim();
  };

  document.querySelectorAll(".cite").forEach((button) => button.addEventListener("click", async () => {
    try {
      const entry = extractEntry(await loadBib(), button.dataset.key);
      if (!entry) throw new Error("entry not found");
      await navigator.clipboard.writeText(entry);
      say("BibTeX copied");
    } catch {
      window.location.href = BIB_URL; // file:// or clipboard blocked: show the file instead
    }
  }));
})();
