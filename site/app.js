"use strict";

const $ = id => document.getElementById(id);
const make = (tag, props = {}, ...children) => {
  const { data, ...rest } = props;
  const node = Object.assign(document.createElement(tag), rest);
  Object.assign(node.dataset, data);
  node.append(...children);
  return node;
};
const plainText = text => text.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const words = text => plainText(text).replace(/['’.]/g, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim();
const inOrder = new Intl.Collator("en", { numeric: true }).compare;
const REGIONS = { U: "USA", E: "Europe", J: "Japan" };
const KINDS = { independent: "independent", unreleased: "unreleased", software: "browser or tool" };

let form, repo, games;
const byId = new Map();
const label = (list, id) => form[list].find(option => option.id === id)?.label ?? id;
const wanted = { result: "", cpu: "", ram: "", kind: "", order: "latest", text: "" };

/* What most of the five newest reports say; between equals, the one said last. */
function verdict(reports) {
  const recent = reports.slice(0, 5);
  const votes = {};
  for (const report of recent) votes[report.result] = (votes[report.result] ?? 0) + 1;
  const most = Math.max(...Object.values(votes));
  return recent.find(report => votes[report.result] === most)?.result ?? "";
}

function badge(result, count) {
  const node = make("span", { className: "badge", data: { result } }, label("results", result));
  if (count > 1) node.append(" ", make("small", {}, `${count} reports`));
  return node;
}

/* The time of a report, or only its day: a day alone counts as older than any time on that day. */
const when = report => report.time ?? report.date;
const newestFirst = (a, b) => a < b ? 1 : a > b ? -1 : 0;

function byTitle(a, b) {
  for (let i = 0; i < Math.min(a.sort.length, b.sort.length); i++) {
    const order = inOrder(a.sort[i], b.sort[i]);
    if (order) return order;
  }
  return a.sort.length - b.sort.length;
}

function prepare(list, reports) {
  games = list;
  for (const game of games) {
    byId.set(game.id, game);
    game.reports = [];
    // searched by the start of each word, or of a whole title without its spaces
    const names = [game.title, ...(game.also ?? [])].map(words);
    game.find = " " + [...names, ...names.map(name => name.replaceAll(" ", ""))].join(" ");
    // name and subtitle apart, so that "Evolution: ..." comes before "Evolution 2: ..."
    game.sort = game.title.replace(/^The /, "").replace(/ 'n /g, "n ").split(":").map(words);
  }
  games.sort(byTitle);
  for (const report of reports) byId.get(report.game)?.reports.push(report);
  for (const game of games) {
    game.reports.sort((a, b) => newestFirst(when(a), when(b)) || (b.issue ?? 0) - (a.issue ?? 0));
    game.on = [];
    for (const cpu of form.cpus) for (const memory of form.memory) {
      const some = game.reports.filter(report => report.cpu === cpu.id && report.memory === memory.id);
      if (some.length) game.on.push({ cpu: cpu.id, memory: memory.id, result: verdict(some), count: some.length, latest: when(some[0]) });
    }
    game.row = row(game);
  }
}

function row(game) {
  const facts = [[...(game.regions ?? "")].map(r => REGIONS[r]).join(", "), game.year, KINDS[game.kind]].filter(Boolean).join(" · ");
  const also = game.also ? "Also " + game.also.join(", ") : "";
  const button = make("button", { type: "button", className: "open" }, make("b", {}, game.title));
  for (const line of [also, facts]) if (line) button.append(make("small", {}, line));
  button.setAttribute("aria-expanded", "false");
  button.addEventListener("click", () => toggle(game));
  const tr = make("tr", { className: game.reports.length ? "" : "bare" }, make("th", { scope: "row" }, button));
  game.cells = form.cpus.map(cpu => make("td", { className: "cell", data: { cpu: cpu.short } }));
  fill(game);
  tr.append(...game.cells);
  return tr;
}

/* Under each CPU, a line for every amount of memory that was tested and is asked for. */
function fill(game) {
  form.cpus.forEach((cpu, i) => {
    const lines = game.on.filter(on => on.cpu === cpu.id && (!wanted.ram || on.memory === wanted.ram)).map(on =>
      make("div", { className: "on" }, make("small", {}, label("memory", on.memory)), badge(on.result, on.count)));
    game.cells[i].replaceChildren(...lines.length ? lines : [make("span", { className: "blank", ariaLabel: "Not tested", role: "img" }, "–")]);
  });
}

function details(game) {
  const cell = make("td", { colSpan: form.cpus.length + 1 });
  if (game.reports.length) {
    const list = make("ul", { className: "reports" });
    for (const report of game.reports) {
      const on = `${label("cpus", report.cpu)}${report.mhz ? ` at ${report.mhz} MHz` : ""}, ${label("memory", report.memory)}`;
      const more = [
        report.build && `build ${report.build}`,
        report.region && `${label("region", report.region)} version`,
        report.image && label("image", report.image),
        report.played && label("played", report.played).toLowerCase(),
        report.problems && "problems: " + report.problems.map(id => label("problems", id).toLowerCase()).join(", "),
      ].filter(Boolean).join(" · ");
      const who = make("span", {}, " · ", report.by ?? "project developer", " · ");
      if (report.issue) who.append(make("a", { href: `https://github.com/${repo}/issues/${report.issue}` }, report.date));
      else who.append(report.date);
      const text = make("div", {}, make("p", { className: "facts" }, on, who), make("p", { className: "facts" }, make("span", {}, more)));
      if (report.notes) text.append(make("p", { className: "notes" }, report.notes));
      list.append(make("li", {}, badge(report.result), text));
    }
    cell.append(list);
  } else cell.append(make("p", { className: "quiet" }, "Nobody has tested this one yet."));
  const button = make("button", { type: "button", className: "second" }, "Report this game");
  button.addEventListener("click", () => openForm(game));
  cell.append(button);
  return make("tr", { className: "details" }, cell);
}

function toggle(game, open = !game.details) {
  if (open === Boolean(game.details)) return;
  game.row.querySelector(".open").setAttribute("aria-expanded", open);
  if (open) game.row.after(game.details = details(game));
  else { game.details.remove(); game.details = null; }
  history.replaceState(null, "", open ? "#" + game.id : location.pathname + location.search);
}

/* The results that count for the chosen CPU and memory. */
const counted = game => game.on.filter(on => (!wanted.cpu || on.cpu === wanted.cpu) && (!wanted.ram || on.memory === wanted.ram));
const results = game => counted(game).map(on => on.result);
const latest = game => counted(game).map(on => on.latest).sort(newestFirst)[0] ?? "";

function matches(game, text) {
  return text.split(" ").every(word => game.find.includes(" " + word)) || game.find.includes(" " + text.replaceAll(" ", ""));
}

function show() {
  if (wanted.ram !== show.ram) {
    show.ram = wanted.ram;
    for (const game of games) if (game.on.length) fill(game);
  }
  const text = words(wanted.text);
  const near = games.filter(game => (!wanted.kind || game.kind === wanted.kind)
    && (!text || matches(game, text)));
  const counts = { "": near.length, none: 0 };
  for (const game of near) {
    const has = new Set(results(game));
    for (const result of has) counts[result] = (counts[result] ?? 0) + 1;
    if (!has.size) counts.none++;
  }
  for (const button of $("totals").children) {
    button.querySelector("b").textContent = counts[button.dataset.result] ?? 0;
    button.setAttribute("aria-pressed", button.dataset.result === wanted.result);
  }
  const shown = near.filter(game => !wanted.result || (wanted.result === "none" ? !results(game).length : results(game).includes(wanted.result)));
  shown.sort({
    title: byTitle,
    latest: (a, b) => newestFirst(latest(a), latest(b)) || byTitle(a, b),
  }[wanted.order]);
  $("rows").replaceChildren(...shown.flatMap(game => game.details ? [game.row, game.details] : [game.row]));
  $("games").hidden = !shown.length;
  $("none").hidden = Boolean(shown.length);
  const tested = shown.filter(game => results(game).length).length;
  $("count").textContent = shown.length ? `${shown.length} ${shown.length === 1 ? "title" : "titles"}, ${tested} tested` : "";
}

/* The list of games in the report form: opens on a click or on typing. */
let picks = [], picked = -1;

function pickList(open) {
  const text = words($("game").value);
  picks = open ? games.filter(game => !text || matches(game, text)) : [];
  if (text) {
    const starts = game => words(game.title).startsWith(text);
    picks.sort((a, b) => starts(b) - starts(a));
  }
  $("picks").replaceChildren(...picks.map((game, i) => {
    const more = [...(game.also ?? []), game.year].filter(Boolean).join(" · ");
    const item = make("li", { id: "pick-" + i, role: "option" }, game.title);
    if (more) item.append(make("small", {}, more));
    item.addEventListener("click", () => pick(game));
    return item;
  }));
  if (open && !picks.length) $("picks").append(make("li", { className: "nothing" }, "No game on the list has that title"));
  $("picks").hidden = !open;
  $("picks").scrollTop = 0;
  $("game").setAttribute("aria-expanded", open);
  mark(text && picks.length ? 0 : -1);
}

function mark(index) {
  picked = index;
  [...$("picks").children].forEach((item, i) => item.setAttribute("aria-selected", i === index));
  if (index < 0) $("game").removeAttribute("aria-activedescendant");
  else {
    $("game").setAttribute("aria-activedescendant", "pick-" + index);
    $("picks").children[index].scrollIntoView({ block: "nearest" });
  }
}

function pick(game) {
  $("game").value = game.title;
  $("game-error").textContent = "";
  pickList(false);
}

function pickKey(event) {
  const open = !$("picks").hidden;
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    if (!open) pickList(true);
    else if (picks.length) mark((picked + (event.key === "ArrowDown" ? 1 : picked < 0 ? 0 : -1) + picks.length) % picks.length);
  } else if (event.key === "Enter" && open) { if (picked >= 0) pick(picks[picked]); }
  else if (event.key === "Escape" && open) pickList(false);
  else return;
  event.preventDefault();
}

/* The report form */
const checked = name => $("form").querySelector(`input[name="${name}"]:checked`)?.value;

function buildForm() {
  const choices = (box, name, options, coloured) => $(box).querySelector(".choices").append(...options.map(option =>
    make("label", { data: coloured ? { result: option.id } : {} }, make("input", { type: "radio", name, value: option.id }),
      make("span", {}, make("b", {}, option.label), make("small", {}, option.about)))));
  choices("result", "result", form.results, true);
  choices("cpus", "cpu", form.cpus);
  choices("memories", "memory", form.memory);
  const blank = () => make("option", { value: "" }, "Not sure");
  for (const id of ["region", "image", "played"]) $(id).append(blank(), ...form[id].map(o => make("option", { value: o.id }, o.label)));
  $("problems").querySelector(".ticks").append(...form.problems.map(o =>
    make("label", {}, make("input", { type: "checkbox", name: "problems", value: o.id }), o.label)));
}

const remember = (key, value) => { try { return value === undefined ? localStorage.getItem(key) : localStorage.setItem(key, value); } catch { return null; } };

function openForm(game) {
  $("form").reset();
  for (const node of $("form").querySelectorAll(".error")) node.textContent = "";
  // the CPU, memory and build are mostly the same from one report to the next
  const last = JSON.parse(remember("flycast-x-report") ?? "{}");
  for (const name of ["cpu", "memory"]) {
    const radio = [...$("form").querySelectorAll(`input[name=${name}]`)].find(node => node.value === last[name]);
    if (radio) radio.checked = true;
  }
  for (const id of ["build", "mhz"]) if (last[id]) $(id).value = last[id];
  askSpeed();
  $("game").value = game?.title ?? "";
  pickList(false);
  sentView(false);
  $("dialog").showModal();
  $("fields").scrollTop = 0;
  (game ? $("form").querySelector("input[name=result]") : $("game")).focus();
}

function askSpeed() {
  const cpu = checked("cpu");
  $("speed").hidden = !cpu || cpu === "stock";
  $("mhz").placeholder = cpu === "upgraded" ? "For example 1400" : "For example 800";
}

function sentView(sent) {
  $("sent").hidden = !sent;
  $("fields").hidden = sent;
  $("form").querySelector(".dialog-foot").hidden = sent;
}

function send(event) {
  event.preventDefault();
  const title = words($("game").value);
  const game = title && (games.find(g => words(g.title) === title) ?? games.find(g => g.also?.some(name => words(name) === title)));
  const cpu = checked("cpu"), faster = cpu && cpu !== "stock";
  const mhz = Number($("mhz").value.replace(/\s*mhz$/i, ""));
  const errors = [
    [$("game-error"), !game && "Choose a game from the list", $("game")],
    [$("result").querySelector(".error"), !checked("result") && "Choose how it runs", $("result").querySelector("input")],
    [$("cpus").querySelector(".error"), !cpu && "Choose a CPU", $("cpus").querySelector("input")],
    [$("mhz-error"), faster && !(Number.isInteger(mhz) && mhz >= 734 && mhz <= 2000) && "Enter a number between 734 and 2000", $("mhz")],
    [$("memories").querySelector(".error"), !checked("memory") && "Choose how much memory", $("memories").querySelector("input")],
    [$("build-error"), !$("build").value.trim() && "Enter the build you tested", $("build")],
  ];
  for (const [node, text] of errors) node.textContent = text || "";
  const first = errors.find(([, text]) => text);
  if (first) return first[2].focus();

  remember("flycast-x-report", JSON.stringify({ cpu, memory: checked("memory"), mhz: faster ? $("mhz").value : "", build: $("build").value.trim() }));
  const problems = [...$("form").querySelectorAll("input[name=problems]:checked")].map(node => label("problems", node.value));
  // build.py reads these headings; the notes must stay last
  const parts = [
    ["Game", game.title], ["Game ID", game.id], ["Result", label("results", checked("result"))], ["CPU", label("cpus", cpu)],
    ...(faster ? [["CPU speed", `${mhz} MHz`]] : []),
    ["Memory", label("memory", checked("memory"))],
    ["Flycast-X build", $("build").value.trim()],
    ...[["Game version", "region"], ["Disc image", "image"], ["Played", "played"]].filter(([, id]) => $(id).value).map(([heading, id]) => [heading, label(id, $(id).value)]),
    ...(problems.length ? [["Problems", problems.join(", ")]] : []),
    ["Notes", $("notes").value.trim()],
  ];
  const url = newIssue(`[Compat] ${game.title}: ${label("results", checked("result"))}`, parts.map(([heading, text]) => `### ${heading}\n${text}\n`).join("\n"));
  $("again").href = url;
  window.open(url, "_blank", "noopener");
  sentView(true);
  $("done").focus();
}

const newIssue = (title, body) => `https://github.com/${repo}/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`;

async function start() {
  const load = async name => {
    const answer = await fetch(name, { cache: "no-cache" });
    if (!answer.ok) throw new Error(`${name}: ${answer.status}`);
    return answer.json();
  };
  let list, sent;
  [list, form, sent] = await Promise.all(["games.json", "form.json", "reports.json"].map(load));
  repo = sent.repo;
  prepare(list, sent.reports);
  buildForm();

  $("repo").href = `https://github.com/${repo}/issues?q=is%3Aissue`;
  $("missing").href = newIssue("Missing game: ", "Title, region and year:\n");
  for (const cpu of form.cpus) {
    $("heads").append(make("th", { scope: "col" }, cpu.short, make("small", {}, cpu.detail)));
    $("cpu").append(make("option", { value: cpu.id }, cpu.label));
  }
  $("ram").append(...form.memory.map(memory => make("option", { value: memory.id }, memory.label)));
  for (const [id, text] of [["", "All titles"], ...form.results.map(r => [r.id, r.label]), ["none", "Not tested"]]) {
    const button = make("button", { type: "button", data: { result: id } }, make("b", {}, "0"), make("span", {}, text));
    button.addEventListener("click", () => { wanted.result = wanted.result === id ? "" : id; show(); });
    $("totals").append(button);
  }
  for (const id of ["cpu", "ram", "kind", "order"]) $(id).addEventListener("change", () => { wanted[id] = $(id).value; show(); });
  $("search").addEventListener("input", () => { wanted.text = $("search").value; show(); });
  $("clear").addEventListener("click", () => {
    Object.assign(wanted, { result: "", cpu: "", ram: "", kind: "", text: "" });
    for (const id of ["cpu", "ram", "kind", "search"]) $(id).value = "";
    show();
    $("search").focus();
  });
  $("report-any").addEventListener("click", () => openForm());
  $("form").addEventListener("submit", send);
  $("form").addEventListener("change", event => {
    if (event.target.name === "cpu") { $("mhz").value = ""; $("mhz-error").textContent = ""; askSpeed(); }
    const error = event.target.closest(".field, fieldset")?.querySelector(".error");
    if (error) error.textContent = "";
  });
  $("game").addEventListener("click", () => { if ($("picks").hidden) pickList(true); });
  $("game").addEventListener("input", () => pickList(true));
  $("game").addEventListener("keydown", pickKey);
  $("game").addEventListener("blur", () => pickList(false));
  $("picks").addEventListener("mousedown", event => event.preventDefault());   // or the field loses focus and the list closes
  for (const id of ["close", "done"]) $(id).addEventListener("click", () => $("dialog").close());

  for (const id of ["cpu", "ram", "kind", "order"]) wanted[id] = $(id).value;   // a reload may keep the old choices
  wanted.text = $("search").value;
  show();
  const linked = byId.get(decodeURIComponent(location.hash.slice(1)));
  if (linked) { toggle(linked, true); linked.row.scrollIntoView({ block: "center" }); }
}

start().catch(error => {
  console.error(error);
  $("count").textContent = "The list couldn't be loaded. Reload the page to try again.";
});
