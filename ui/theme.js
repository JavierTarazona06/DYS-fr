// Before the first paint, so whoever chose a dark theme never sees a white flash: the window opens index.html?theme=sombre.
document.documentElement.dataset.theme = new URLSearchParams(location.search).get("theme") || "creme";
