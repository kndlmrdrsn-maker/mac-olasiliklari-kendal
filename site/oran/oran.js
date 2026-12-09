(function () {
  "use strict";
  const C = window.OranCore, $ = id => document.getElementById(id);
  const P = x => x == null ? "—" : (x * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 }) + "%";
  const D = x => x == null ? "—" : (x > 0 ? "+" : "") + (x * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 }) + " puan";
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const VAL = { "geçerli": ["ok", "Geçerli (sonraki dönemde de tuttu)"], "tutmadı": ["bad", "Sonraki dönemde tutmadı"],
    "sapma yok": ["mute", "Piyasadan belirgin sapma yok"], "az": ["mute", "Örnek az"] };
  let rows = [];

  $("file").addEventListener("change", async e => {
    const f = e.target.files[0]; if (!f) return;
    $("status").textContent = "Dosya okunuyor…";
    try {
      const text = await f.text();
      const { rows: r, report } = C.normalizeRows(C.parseCSV(text));
      rows = r;
      if (rows.length < 50) throw new Error(`Kullanılabilir maç sayısı çok az (${rows.length}). En az 50 maç gerekir.`);
      $("status").textContent = "";
      summary(report);
      setupGroups(report);
      renderPatterns();
      renderCal();
      $("sim").hidden = false;
    } catch (err) {
      $("status").textContent = "Dosya işlenemedi: " + err.message;
      for (const id of ["sum", "pat", "cal", "sim"]) $(id).hidden = true;
    }
  });

  function summary(rep) {
    const d = rep.dropped, col = rep.columns;
    const has = (a, b) => a ? "var" : `<b>yok</b> (${b})`;
    $("sum").hidden = false;
    $("sum").innerHTML = `<h2>Dosya özeti</h2>
      <p>${rep.read} satır okundu, <b>${rep.used}</b> maç kullanıldı (${rep.range[0]} → ${rep.range[1]}).
      Dışarıda bırakılan: tarih okunamayan ${d.tarih}, skoru eksik ${d.skor}, geçerli oranı olmayan ${d.oran}.</p>
      <p>Açılış oranı: ${has(rep.hasOpen, "oran hareketi örüntüsü hesaplanamaz")} ·
         Kapanış oranı: ${has(rep.hasClose, "açılış oranı kullanılır")} ·
         2,5 Ü/A oranı: ${has(rep.hasOU, "gol örüntüsü hesaplanamaz")}</p>
      <p class="fine">Tanınan sütunlar: ${Object.entries(col).map(([k, v]) => esc(v)).join(", ")}</p>`;
  }

  function setupGroups(rep) {
    const opts = Object.entries(C.GROUPS).filter(([, g]) => !(g.needs === "move" && !(rep.hasOpen && rep.hasClose)) && !(g.needs === "ou" && !rep.hasOU));
    $("group").innerHTML = opts.map(([k, g]) => `<option value="${k}">${esc(g.name)}</option>`).join("");
    $("group").onchange = renderPatterns; $("only").onchange = renderPatterns;
    $("pat").hidden = false;
  }

  function renderPatterns() {
    const a = C.analyzePatterns(rows, $("group").value);
    $("pat-note").innerHTML = `Örüntüler ilk ${a.split.disc} maçta (keşif) bulunur, ${a.split.from || "—"} sonrası ${a.split.val} maçta (doğrulama) sınanır.
      Yeterli örneği olan ${a.tested} örüntü × sonuç sınandı; <b>${a.valid}</b> tanesi hem keşif hem doğrulama döneminde piyasadan aynı yönde, anlamlı biçimde saptı
      (çoklu karşılaştırma düzeltmesi: Benjamini–Hochberg, q = 0,10). "Piyasa" = oranların ima ettiği marjsız olasılık.`;
    const list = $("only").checked ? a.rows.filter(r => r.validity === "geçerli") : a.rows;
    $("pat-table").innerHTML = `<thead><tr><th>Örüntü</th><th>Sonuç</th><th>Maç</th><th>Gerçekleşme</th><th>%95 aralık</th>
      <th>Piyasa</th><th>Fark</th><th>Getiri / birim*</th><th>Keşif → doğrulama</th><th>Geçerlilik</th></tr></thead><tbody>` +
      (list.length ? list.map(r => `<tr><td>${esc(r.pattern)}</td><td>${esc(r.event)}</td><td>${r.n}</td><td>${P(r.freq)}</td>
        <td>${P(r.ci[0])}–${P(r.ci[1])}</td><td>${P(r.market)}</td><td>${D(r.diff)}</td>
        <td>${r.roi == null ? "—" : r.roi.toLocaleString("tr-TR", { maximumFractionDigits: 3 })}</td>
        <td>${P(r.disc.freq)} (${r.disc.n}) → ${P(r.val.freq)} (${r.val.n})</td>
        <td><span class="b ${VAL[r.validity][0]}">${VAL[r.validity][1]}</span></td></tr>`).join("")
        : `<tr><td colspan="10">Bu türde geçerli örüntü bulunamadı.</td></tr>`) +
      `</tbody><caption>* Getiri: geçmişte bu sonuca her maçta 1 birim yatırılsaydı birim başına net sonuç (varsayımsal, geçmiş veri; öneri değildir).</caption>`;
  }

  function renderCal() {
    const c = C.calibration(rows);
    $("cal").hidden = false;
    $("cal-table").innerHTML = `<thead><tr><th>Piyasa olasılığı</th><th>Sonuç sayısı</th><th>Piyasa ortalaması</th><th>Gerçekleşme</th><th>%95 aralık</th></tr></thead><tbody>` +
      c.bins.map(b => `<tr><td>${b.band}</td><td>${b.n}</td><td>${P(b.market)}</td><td>${P(b.obs)}</td><td>${P(b.ci[0])}–${P(b.ci[1])}</td></tr>`).join("") +
      `</tbody><caption>Ortalama piyasa marjı ${P(c.margin)} · ortalama kalibrasyon hatası (ECE) ${P(c.ece)}</caption>`;
  }

  $("sim-form").addEventListener("submit", e => {
    e.preventDefault();
    const f = new FormData(e.target), n = k => parseFloat(String(f.get(k) || "").replace(",", "."));
    const close = [n("c1"), n("cx"), n("c2")], open = [n("o1"), n("ox"), n("o2")];
    try {
      const s = C.similar(rows, { close, open: open.every(Number.isFinite) ? open : null });
      const lab = ["1 (ev)", "X", "2 (deplasman)"];
      $("sim-out").innerHTML = `<p>En yakın <b>${s.n}</b> geçmiş maç${s.usedMove ? " (oran hareketi de dikkate alındı)" : ""}.</p>
        <div class="scroll"><table><thead><tr><th>Sonuç</th><th>Girilen oranın ima ettiği</th><th>Benzer maçlarda gerçekleşme</th><th>%95 aralık</th></tr></thead><tbody>` +
        s.freq.map((x, i) => `<tr><td>${lab[i]}</td><td>${P(s.query[i])}</td><td>${P(x)}</td><td>${P(s.ci[i][0])}–${P(s.ci[i][1])}</td></tr>`).join("") +
        `</tbody></table></div><p>Benzer maçlarda 2,5 üst ${P(s.over25)} · karşılıklı gol ${P(s.btts)}.</p>
        <p class="fine">Örnek: ${s.sample.map(m => `${esc(m.date)} ${esc(m.home)} ${m.hg}-${m.ag} ${esc(m.away)}`).join(" · ")}</p>`;
    } catch (err) { $("sim-out").textContent = err.message; }
  });
})();
