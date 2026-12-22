/* Boot */
(function boot() {
  const saved = localStorage.getItem("aigov:theme");
  document.documentElement.dataset.theme = saved || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  $("#search").onclick = openPalette;
  window.addEventListener("hashchange", render);
  render();
})();
