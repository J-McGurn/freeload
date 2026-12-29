// Light or dark: the visitor's saved choice, otherwise their device's setting.
// Loaded in <head>, so the page never flashes the wrong one.
(() => {
  const root = document.documentElement;
  const device = matchMedia("(prefers-color-scheme: light)");
  // Storage can be switched off, in which case the choice lasts for this page only.
  const saved = () => {
    try {
      return localStorage.getItem("theme");
    } catch {
      return null;
    }
  };
  let choice = saved();

  const apply = () => {
    const theme = choice === "light" || choice === "dark" ? choice : device.matches ? "light" : "dark";
    root.dataset.theme = theme;
    const other = theme === "light" ? "dark" : "light";
    const button = document.querySelector(".theme");
    button?.setAttribute("aria-label", `Switch to ${other} mode`);
    button?.setAttribute("title", `Switch to ${other} mode`);
    document.querySelector(".cf-turnstile")?.setAttribute("data-theme", theme);
  };

  apply();
  device.addEventListener("change", apply);
  // Coming back with the Back button can show a page from before the last switch.
  addEventListener("pageshow", () => {
    choice = saved() ?? choice;
    apply();
  });
  document.addEventListener("DOMContentLoaded", () => {
    apply();
    document.querySelector(".theme")?.addEventListener("click", () => {
      choice = root.dataset.theme === "light" ? "dark" : "light";
      try {
        localStorage.setItem("theme", choice);
      } catch {
        // Not saved; the page still switches.
      }
      apply();
    });
  });
})();
