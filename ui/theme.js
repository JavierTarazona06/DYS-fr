// Before the first paint, so whoever chose a dark theme never sees a white flash: the window opens
// index.html?settings={…} with everything that was saved. app.js reads it from here too.
window.savedSettings = JSON.parse(new URLSearchParams(location.search).get("settings") ?? "{}");
document.documentElement.dataset.theme = window.savedSettings.theme ?? "creme";
document.documentElement.dataset.font = window.savedSettings.font ?? "lexend";
