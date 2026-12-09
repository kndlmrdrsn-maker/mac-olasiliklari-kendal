(function () {
  "use strict";

  const app = document.querySelector("#kupon");
  const $ = id => app.querySelector("#" + id);
  const core = window.KuponCore;
  const dateFormat = new Intl.DateTimeFormat("tr-TR", {
    dateStyle: "full", timeZone: "UTC",
  });
  const timeFormat = new Intl.DateTimeFormat("tr-TR", {
    dateStyle: "short", timeStyle: "short", timeZone: "Europe/Istanbul",
  });
  const percentage = new Intl.NumberFormat("tr-TR", { style: "percent", maximumFractionDigits: 1 });
  const oddsFormat = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const dateText = day => dateFormat.format(new Date(day + "T12:00:00Z"));
  const sortText = (a, b) => a.localeCompare(b, "tr");
  const selected = new Map();
  const entered = new Map(); // kullanıcının girdiği gerçek oranlar (yalnızca tarayıcıda)
  let mode = "manual";
  let fixtures = [];

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function option(value, label) {
    const node = element("option", "", label);
    node.value = value;
    return node;
  }

  function updateOptions(select, all, options) {
    const before = select.value;
    select.replaceChildren(option("", all), ...options.map(([value, label]) => option(value, label)));
    if (options.some(([value]) => value === before)) select.value = before;
  }

  function updateLeagues() {
    const country = $("country").value;
    const leagues = new Map(fixtures.filter(match => !country || match.country === country)
      .map(match => [match.leagueId, match.league]));
    updateOptions($("league"), "Tüm ligler", [...leagues].sort((a, b) => sortText(a[1], b[1])));
  }

  function visibleFixtures() {
    return core.filterFixtures(fixtures, {
      date: $("date").value,
      country: $("country").value,
      league: $("league").value,
      query: $("query").value,
    });
  }

  function matchTitle(match) {
    return match.home + " – " + match.away;
  }

  function renderMatch(match) {
    const title = matchTitle(match);
    const row = element("article", "match");
    const heading = element("div", "match-heading");
    heading.append(element("h3", "", title),
      element("p", "fine", [match.country, match.league, match.time].filter(Boolean).join(" · ")));

    const controls = element("div", "match-controls");
    const field = element("label", "event-field");
    field.append(element("span", "sr-only", title + " için olay"));
    const select = element("select");
    const placeholder = option("", "Olay seçin");
    placeholder.disabled = true;
    select.append(placeholder);
    const groups = new Map();
    for (const event of match.events) {
      if (!groups.has(event.category)) {
        const group = element("optgroup");
        group.label = event.category;
        groups.set(event.category, group);
        select.append(group);
      }
      groups.get(event.category).append(option(event.id, event.label + " · " + percentage.format(event.probability)));
    }
    select.value = selected.get(match.id)?.event.id ?? "";
    field.append(select);

    const button = element("button", "secondary");
    button.type = "button";
    function updateButton() {
      const existing = selected.get(match.id);
      button.textContent = !existing ? "Ekle" : existing.event.id === select.value ? "Eklendi" : "Değiştir";
      button.disabled = !select.value || existing?.event.id === select.value;
      button.setAttribute("aria-label", title + " · " + button.textContent);
    }
    select.addEventListener("change", updateButton);
    button.addEventListener("click", () => {
      const event = match.events.find(event => event.id === select.value);
      if (!event) return;
      const replacement = selected.has(match.id);
      selected.set(match.id, { match, event });
      $("message").textContent = replacement ? "Seçim değiştirildi." : "Seçim kupona eklendi.";
      updateButton();
      renderSlip();
    });
    updateButton();
    controls.append(field, button);
    row.append(heading, controls);
    return row;
  }

  function renderFixtures(focusMatchId) {
    const list = $("fixtures");
    const visible = visibleFixtures();
    if (!visible.length) {
      list.replaceChildren(element("p", "no-results", fixtures.length
        ? "Bu filtrelere uygun maç bulunamadı." : "Seçilebilir maç bulunamadı."));
      return;
    }
    const fragment = document.createDocumentFragment();
    let group, date, target;
    for (const match of visible) {
      if (match.date !== date) {
        date = match.date;
        group = element("section", "day");
        group.append(element("h2", "", dateText(date)));
        fragment.append(group);
      }
      const row = renderMatch(match);
      if (match.id === focusMatchId) target = row.querySelector("select");
      group.append(row);
    }
    list.replaceChildren(fragment);
    if (target) target.focus();
  }

  function renderSlip() {
    const selections = [...selected.values()];
    $("selection-count").textContent = selections.length ? selections.length + " seçim" : "";
    $("empty-slip").hidden = selections.length > 0;
    $("mobile-slip").hidden = !selections.length;
    $("mobile-slip").textContent = "Kuponu gör (" + selections.length + ")";
    $("generate").textContent = selections.length ? "Yeni kupon oluştur" : "Kupon oluştur";
    $("selections").replaceChildren(...selections.map(({ match, event }) => {
      const li = element("li", "slip-item");
      const header = element("div", "item-head");
      const remove = element("button", "remove", "Kaldır");
      remove.type = "button";
      remove.setAttribute("aria-label", matchTitle(match) + " seçimini kaldır");
      remove.addEventListener("click", () => {
        selected.delete(match.id);
        $("message").textContent = "Seçim kupondan kaldırıldı.";
        renderSlip();
        renderFixtures(match.id);
        if (document.activeElement === document.body) {
          const next = $("selections").querySelector("button") || $("query");
          next.focus();
        }
      });
      const edit = element("button", "edit", "Değiştir");
      edit.type = "button";
      edit.setAttribute("aria-label", matchTitle(match) + " seçimini değiştir");
      edit.addEventListener("click", () => {
        if (!visibleFixtures().some(item => item.id === match.id)) {
          for (const id of ["date", "country", "league", "query"]) $(id).value = "";
          updateLeagues();
        }
        renderFixtures(match.id);
      });
      const actions = element("div", "item-actions");
      actions.append(edit, remove);
      header.append(element("h3", "", matchTitle(match)), actions);

      const numbers = element("dl");
      const probability = element("div");
      probability.append(element("dt", "", "Model olasılığı"),
        element("dd", "", percentage.format(event.probability)));
      const odds = element("div");
      const fair = core.fairOdds(event.probability);
      odds.append(element("dt", "", "Model adil oranı"), element("dd", "", fair === null ? "—" : oddsFormat.format(fair)));
      numbers.append(probability, odds);
      const book = element("label", "book");
      book.append(element("span", "", "Sitedeki gerçek oran (kendiniz girin)"));
      const input = element("input");
      input.type = "text";
      input.inputMode = "decimal";
      input.placeholder = "örn. 1,85";
      input.value = entered.get(match.id) ?? "";
      input.setAttribute("aria-label", matchTitle(match) + " için gerçek oran");
      input.addEventListener("input", () => { entered.set(match.id, input.value); renderTotals(); });
      book.append(input);
      li.append(header, element("p", "event-label", event.category + " · " + event.label), numbers, book);
      return li;
    }));
    renderTotals();
  }

  function renderTotals() {
    const selections = [...selected.values()];
    const total = core.couponProbability(selections);
    $("total-prob").textContent = total === null ? "—" : percentage.format(total);
    const fair = core.fairOdds(total);
    $("total-odds").textContent = fair === null ? "—" : oddsFormat.format(fair);
    const book = core.bookOdds(selections.map(({ match }) => core.parseOdds(entered.get(match.id) ?? "")));
    $("book-row").hidden = book === null;
    $("ev-row").hidden = book === null || total === null;
    if (book !== null) {
      $("book-odds").textContent = oddsFormat.format(book);
      const ev = core.expectedValue(total, book);
      $("ev").textContent = ev === null ? "—" : (ev >= 0 ? "+" : "") + percentage.format(ev);
    }
  }

  function attachHandlers() {
    for (const id of ["date", "country", "league", "query"]) {
      $(id).addEventListener(id === "query" ? "input" : "change", () => {
        if (id === "country") updateLeagues();
        $("message").textContent = "";
        renderFixtures();
      });
    }
    for (const input of app.querySelectorAll(".mode input")) {
      input.addEventListener("change", () => {
        mode = input.value;
        $("auto-panel").hidden = mode === "manual";
        $("auto-hint").textContent = (mode === "high" ? "%60–90" : "%20–40") + " olasılıklı olaylar. Filtrelenen maçlardan en fazla 3 seçim.";
        $("message").textContent = "";
      });
    }
    $("generate").addEventListener("click", () => {
      const picks = core.autoPick(visibleFixtures(), mode);
      if (!picks.length) {
        $("message").textContent = "Filtrelenen maçlarda bu olasılık aralığına uygun olay yok.";
        return;
      }
      selected.clear();
      for (const pick of picks) selected.set(pick.match.id, pick);
      renderFixtures();
      renderSlip();
      $("message").textContent = picks.length + " seçimle yeni kupon oluşturuldu.";
    });
  }

  async function readJSON(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  }

  async function load() {
    const root = new URL((app.dataset.dataRoot || "../data/").replace(/\/?$/, "/"), document.baseURI);
    const [index, list] = await Promise.all([readJSON(new URL("index.json", root)), readJSON(new URL("fixtures.json", root))]);
    if (!Array.isArray(index.competitions) || !Array.isArray(list.fixtures)) throw new Error("Veri dizini geçersiz");
    const ok = new Set(index.competitions.filter(c => c?.status === "ok").map(c => c.id));
    const lights = list.fixtures.filter(l => ok.has(l.comp));
    const fileOf = l => l.kind === "league" ? "league_" + l.comp : (l.kind === "cup" ? "cups" : l.comp);
    const names = [...new Set(lights.map(fileOf))].filter(n => /^[a-z0-9_-]+$/i.test(n));
    const loaded = await Promise.allSettled(names.map(async n => [n, await readJSON(new URL(n + ".json", root))]));
    const byFile = new Map(loaded.filter(r => r.status === "fulfilled").map(r => r.value));
    const files = {};
    for (const l of lights) {
      const data = byFile.get(fileOf(l));
      if (!data || !Array.isArray(data.fixtures)) continue;
      files[l.comp] ??= new Map(data.fixtures.map(f => [f.id, f]));
    }
    fixtures = core.normalizeFixtures(core.groupsFromSite(lights, files));
    const failed = loaded.filter(r => r.status === "rejected").length;
    const when = index.generated_at ? timeFormat.format(new Date(index.generated_at)) : "";
    $("data-status").textContent = (failed ? "Bazı yarışmaların verileri yüklenemedi. " : "")
      + (when ? "Veri güncelleme: " + when + " (TSİ)." : "");
  }

  async function init() {
    $("generate").disabled = true;
    attachHandlers();
    try {
      await load();
    } catch {
      $("data-status").textContent = "Maç verileri yüklenemedi. Daha sonra tekrar deneyin.";
    }
    updateOptions($("date"), "Tüm tarihler", [...new Set(fixtures.map(match => match.date))].map(day => [day, dateText(day)]));
    updateOptions($("country"), "Tüm ülkeler", [...new Set(fixtures.map(match => match.country))].sort(sortText)
      .map(country => [country, country]));
    updateLeagues();
    renderFixtures();
    renderSlip();
    $("generate").disabled = !fixtures.length;
  }

  init();
})();
