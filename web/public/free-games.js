// The See all page: search, filter and sort the list that arrives with the page.
(() => {
  const data = document.getElementById("games");
  if (!data) return;

  const BATCH = 48;
  const byName = new Intl.Collator("en", { sensitivity: "base", numeric: true });
  // Sort by the first letter or number, not by a leading quote or bracket.
  const sortKey = (title) => title.replace(/^[^\p{L}\p{N}]+/u, "");
  const games = JSON.parse(data.textContent).sort((a, b) => byName.compare(sortKey(a.title), sortKey(b.title)));

  const grid = document.querySelector(".f2p");
  const more = document.querySelector(".more");
  const search = document.querySelector(".all > .search");
  const sort = document.querySelector(".sort");
  const clear = document.querySelector(".clear");
  const count = document.querySelector(".count");
  const drops = [...document.querySelectorAll(".drop")];
  let shown = BATCH;

  const make = (tag, props) => Object.assign(document.createElement(tag), props);
  const picked = (drop) => [...drop.querySelectorAll("input:checked")].map((box) => box.value);

  // Offer only choices that some game has, each with how many.
  for (const drop of drops) {
    const totals = new Map();
    for (const game of games) {
      for (const value of game[drop.dataset.key]) totals.set(value, (totals.get(value) ?? 0) + 1);
    }
    const options = drop.querySelector(".options");
    for (const value of [...totals.keys()].sort(byName.compare)) {
      const row = make("label", {});
      row.append(
        make("input", { type: "checkbox", value }),
        make("span", { textContent: value }),
        make("small", { textContent: totals.get(value) }),
      );
      options.append(row);
    }
    const find = drop.querySelector(".find");
    if (find) find.hidden = totals.size <= 8;
  }

  // Epic's image server can shrink artwork, which is often huge.
  const thumbnail = (url) =>
    new URL(url).hostname.endsWith(".epicgames.com")
      ? `${url}${url.includes("?") ? "&" : "?"}resize=1&w=480&h=270&quality=medium`
      : url;

  function tile(game) {
    const link = make("a", { href: game.url, target: "_blank", rel: "noopener" });
    const image = make("img", { alt: "", loading: "lazy" });
    if (game.image) image.src = thumbnail(game.image);
    link.append(image, make("span", { textContent: game.title }));
    return link;
  }

  function draw() {
    const words = search.value.trim().toLowerCase();
    const chosen = drops.map((drop) => ({ drop, values: picked(drop) }));
    // Every tick narrows the list: a game has to have all of them.
    const found = games.filter(
      (game) =>
        game.title.toLowerCase().includes(words) &&
        chosen.every(({ drop, values }) => values.every((v) => game[drop.dataset.key].includes(v))),
    );
    if (sort.value === "za") found.reverse();
    grid.replaceChildren(...found.slice(0, shown).map(tile));

    for (const { drop, values } of chosen) {
      drop.querySelector("summary").textContent =
        drop.dataset.label + (values.length ? ` (${values.length})` : "");
      drop.classList.toggle("on", values.length > 0);
    }
    clear.hidden = chosen.every(({ values }) => !values.length);
    count.textContent = found.length
      ? `Showing ${Math.min(shown, found.length)} of ${found.length} games, ${sort.selectedOptions[0].textContent}`
      : "No games match. Try fewer filters.";
    more.hidden = found.length <= shown;
  }

  const restart = () => {
    shown = BATCH;
    draw();
  };

  search.addEventListener("input", restart);
  sort.addEventListener("change", restart);
  more.addEventListener("click", () => {
    shown += BATCH;
    draw();
  });
  clear.addEventListener("click", () => {
    document.querySelectorAll(".options input").forEach((box) => (box.checked = false));
    restart();
  });
  for (const drop of drops) {
    drop.addEventListener("change", (event) => {
      if (event.target.type === "checkbox") restart();
    });
    const find = drop.querySelector(".find");
    find?.addEventListener("input", () => {
      const words = find.value.trim().toLowerCase();
      drop.querySelectorAll(".options label").forEach((row) => {
        row.hidden = !row.querySelector("span").textContent.toLowerCase().includes(words);
      });
    });
  }
  // Only one dropdown is open at a time; a click elsewhere or Escape closes it.
  document.addEventListener("click", (event) => {
    for (const drop of drops) if (!drop.contains(event.target)) drop.open = false;
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") for (const drop of drops) drop.open = false;
  });

  draw();
})();
