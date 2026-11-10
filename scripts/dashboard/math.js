/* Math rendering with the bundled KaTeX (offline). Static pages: \( … \) inline and
   \[ … \] display, inside .md and .guide. Scripts: window.tex(el, latex, display). */
(function () {
  window.tex = function (el, latex, display) {
    if (window.katex) {
      window.katex.render(latex, el, { displayMode: !!display, throwOnError: false, strict: false });
    } else {
      el.textContent = latex;
    }
    return el;
  };
  function run() {
    if (!window.renderMathInElement) return;
    document.querySelectorAll(".md, .guide").forEach((el) =>
      window.renderMathInElement(el, {
        delimiters: [
          { left: "\\[", right: "\\]", display: true },
          { left: "\\(", right: "\\)", display: false },
        ],
        throwOnError: false,
        strict: false,
      }));
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run);
  else run();
})();
