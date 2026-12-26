// Enhancements only: every form and link on the site works without this file.
(() => {
  const copy = document.querySelector("[data-copy]");
  if (copy && navigator.clipboard) {
    copy.hidden = false;
    copy.addEventListener("click", async () => {
      const label = copy.textContent;
      try {
        await navigator.clipboard.writeText(copy.dataset.copy);
        copy.textContent = "Copied";
      } catch {
        copy.textContent = "Couldn't copy";
      }
      setTimeout(() => (copy.textContent = label), 1800);
    });
  }

  document.querySelector("[data-print]")?.addEventListener("click", () => window.print());

  // Suggest an address from the headline until the person edits it themselves.
  const title = document.querySelector("[data-suggest-slug] #id_title");
  const slug = document.querySelector("[data-suggest-slug] #id_slug");
  if (title && slug && !slug.value) {
    let touched = false;
    slug.addEventListener("input", () => (touched = slug.value !== ""));
    title.addEventListener("input", () => {
      if (touched) return;
      slug.value = title.value
        .normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
        .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40).replace(/-+$/, "");
    });
  }

  // Try colours on the live preview before saving them.
  const themes = document.querySelector(".themes");
  const frame = document.querySelector(".preview iframe");
  if (themes && frame) {
    const luminance = (hex) => {
      const [r, g, b] = [1, 3, 5].map((i) => {
        const v = parseInt(hex.slice(i, i + 2), 16) / 255;
        return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const contrast = (a, b) => {
      const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
      return (hi + 0.05) / (lo + 0.05);
    };
    const best = (bg, options) => options.reduce((a, b) => (contrast(bg, b) > contrast(bg, a) ? b : a));
    const apply = () => {
      const picked = themes.querySelector("[name=theme]:checked");
      const body = frame.contentDocument?.body;
      if (!picked || !body) return;
      const custom = picked.value === "custom";
      const get = (name) => (custom ? themes.querySelector(`[name=${name}_color]`).value : picked.dataset[name]);
      const [paper, ink, accent] = ["paper", "ink", "accent"].map(get);
      let onAccent = best(accent, [ink, paper]);
      if (contrast(accent, onAccent) < 4.5) onAccent = best(accent, ["#1A0F0C", "#FFF9EF"]);
      Object.entries({ "--paper": paper, "--ink": ink, "--accent": accent, "--on-accent": onAccent })
        .forEach(([key, value]) => body.style.setProperty(key, value));
    };
    themes.addEventListener("input", apply);
    frame.addEventListener("load", apply);
  }
})();
