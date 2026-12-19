// Everything drawn with code: the shapes, the icons and the little planets of the themes. No image files.
export function svg(view, body, cls = "", aspect = "xMidYMid meet") {
  return `<svg class="${cls}" aria-hidden="true" focusable="false" viewBox="${view}" preserveAspectRatio="${aspect}" fill="none" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
}
export function path(fill, d) { return `<path fill="${fill}" d="${d}"/>`; }
export function line(color, width, d) { return `<path stroke="${color}" stroke-width="${width}" d="${d}"/>`; }
export function oval(x, y, rx, ry, fill) { return `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${fill}"/>`; }
export function disc(x, y, r, fill) { return oval(x, y, r, r, fill); }
export function at(x, y, scale, body, angle = 0) {
  return `<g transform="translate(${x} ${y}) rotate(${angle}) scale(${scale})">${body}</g>`;
}
export function spark(x, y, size, color = "#fff7b2") {
  return at(x, y, size / 10, path(color, "M0-12Q2-2 11 0Q2 2 0 12Q-2 2-11 0Q-2-2 0-12"));
}

function pen() {
  return svg("0 0 56 56",disc(28,28,27,"#ffd54c") + disc(27,26,25,"#ffee78") +
    at(25,31,1, path("#390979","M-18 0L-7-6H14V6H-7Z") +
      path("#ff7ad9","M13-6H18Q23-6 23 0Q23 6 18 6H13Z") + path("#4f62fc","M-7-6H13V0H-7Z") +
      path("#ffbf81","M-13-3L-7-6V6L-13 3Z") + path("#aef5ff","M10-6H14V6H10Z"),-43) +
    spark(15,17,6,"#5813a9") + spark(40,38,5,"#5813a9"),"logo");
}
export function icon(name) {
  const paths = {
    review:"M3 4H12M3 9H9M3 14h6M3 19h8M17 3Q17 10 11 11Q17 12 17 20Q17 12 23 11Q17 10 17 3Z",
    download:"M4 16v4h16v-4M12 3v12M7 10l5 5 5-5",
    cat:"M3 11V4Q3 2 5 4L9 7Q12 6 15 7L19 4Q21 2 21 4V11C25 24-1 24 3 11ZM8 12v1M16 12v1M11 15l1 1 1-1",
    next:"M4 13A8 8 0 0 1 18 7L21 10M21 5v5h-5M20 13A8 8 0 0 1 6 18L3 15M3 20v-5h5",
    settings:"M3 6h7m5 0h6M3 18h3m5 0h10M3 12h11m5 0h2M10 4v4h5V4zM14 10v4h5v-4zM6 16v4h5v-4z",
    lock:"M7 10V7a5 5 0 0 1 10 0v3M5 10h14q1 0 1 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 1-2M12 14v3",
    leaf:"M4 17C-1 6 13 7 20 3Q23 22 7 20M3 22l12-11",
    write:"M4 15L16 3Q17 2 19 4L21 6Q22 7 20 9L9 20L3 21ZM13 6l5 5M4 15l5 5",
    check:"M4 12l5 5L20 6",
    copy:"M10 9h9q2 0 2 2v9q0 1-2 1h-9q-2 0-2-2v-8q0-2 2-2M4 15Q3 15 3 13V5q0-2 2-2h8q2 0 2 2",
    listen:"M3 16v-4a9 9 0 0 1 18 0v4M3 15q0-2 2-2h2v8H5q-2 0-2-2ZM21 15q0-2-2-2h-2v8h2q2 0 2-2Z",
    stop:"M5 5H19V19H5Z M9 9H15V15H9Z",
    close:"M5 5l14 14M19 5L5 19",
    page:"M4 5q0-2 2-2h8l6 6v10q0 2-2 2H6q-2 0-2-2ZM14 3v6h6M8 15h8M12 11v8",
    book:"M2 5q5-2 10 1q5-3 10-1v14q-5-2-10 1q-5-3-10-1ZM12 6v14",
    undo:"M3 4v6h6M4 9a9 9 0 1 1 0 7",
    magic:"M3 18L14 7l3 3L6 21zM12 10l3 3M5 3v5M2.5 5.5h5M19 15v5M16.5 17.5h5M19 2v4M17 4h4",
  };
  return svg("0 0 24 24", line("currentColor", 2, paths[name]),"icon");
}
export function planet(key) {
  const worlds = {
    creme: disc(22,22,18,"#ff9903") + disc(19,19,15,"#ffd54c") + disc(15,14,7,"#fff98c") +
      line("#fff7e8",4,"M7 23h18M14 19h6"),
    clair: disc(22,22,18,"#105ea8") + disc(20,19,16,"#00ccff") +
      line("#aef5ff",5,"M8 19h14M21 27h11") + line("#e6faff",3,"M4 33L40 11"),
    sombre: disc(22,22,18,"#a452f4") + disc(22,23,16,"#40008a") +
      path("#fff98c","M21 11A11 11 0 1 0 31 29Q15 30 21 11") + spark(29,15,4),
    contraste: disc(22,22,19,"#fff") + disc(22,22,17,"#16062f") + path("#ffee40","M22 5A17 17 0 0 1 22 39Z")
  };
  return svg("0 0 44 44", worlds[key], "planet");
}

/** Puts the drawings where index.html says: `<i data-icon="lock"></i>`, `<i data-pen></i>`. */
export function decorate(root) {
  for (const node of root.querySelectorAll("[data-pen]")) node.outerHTML = pen();
  for (const node of root.querySelectorAll("[data-icon]")) node.outerHTML = icon(node.dataset.icon);
}
