/* Silivri Arsa Değerleme – CBS karar destek arayüzü (Leaflet, bağımlılıksız; vendor/ içinde yerel) */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (v, d = 0) => v == null || isNaN(v) ? "–" : Number(v).toLocaleString("tr-TR", { maximumFractionDigits: d, minimumFractionDigits: d });
const num = id => { const v = $(id).value; return v === "" ? null : Number(v); };

const API_BASE = "http://127.0.0.1:8000";
const apiUrl = u => (u.startsWith("http") ? u : `${API_BASE}${u}`);

const TXT = {
  tr: { parcel: "Seçili parsel", click_hint: "Haritada bir noktaya tıklayın: konum ve tahmin otomatik gelir.", area: "Alan (m²)", zoning: "İmar", emsal: "Emsal (KAKS)", gabari: "Gabari (kat)", tapu: "Tapu", asking: "İstenen fiyat (TL)",
    predict: "Tahmin et", compare: "Fiyatı karşılaştır", t_map: "Harita & Filtre", t_rec: "Öneriler", t_scn: "Senaryo", t_data: "Veri & Model", layers: "Katmanlar",
    m_none: "Yok", m_value: "Tahmin (TL/m²)", m_heat: "Isı haritası", m_index: "Fiyat endeksi", m_class: "Değer sınıfı", c_listings: "İlan noktaları", c_unrel: "Güvenilmez hücreleri (gri) göster", c_base: "Çevrimiçi altlık harita (isteğe bağlı)",
    filters: "Filtreler", bmin: "Bütçe min (TL)", bmax: "Bütçe maks (TL)", amin: "Alan min (m²)", amax: "Alan maks (m²)", apply: "Uygula", reset: "Sıfırla",
    rec_hint: "Filtrelerinize uyan ilanlar, modelin CV dışı tahminine göre en uygun fiyatlıdan başlayarak sıralanır.", rec_go: "En uygun değerli ilanları göster",
    scn_hint: "Seçili parsel için model tabanlı senaryo. Sonuçlar nedensel etki garantisi vermez.", scn_emsal: "Yeni emsal", add_park: "+ Park (haritada seç)", add_metro: "+ Metro (haritada seç)", run_scn: "Senaryoyu çalıştır", run_area: "Çevredeki ilanlara etkisi",
    model: "Model", figs: "Analiz şekilleri", versions: "Model sürümleri", upload: "Veri yükle (CSV / XLSX / GeoJSON)", templates: "şablonlar", retrain: "Yüklenen veriyle yeniden eğit", downloads: "İndirmeler",
    d_pred: "Tahmin tablosu (CSV)", d_geo: "İlanlar (GeoJSON)", d_ras: "Harita rasterları (ZIP)", d_grid: "Izgara tahminleri (CSV.GZ)", d_rep: "Model raporu (JSON)", d_val: "Değerleme sonucu (CSV)",
    course: "Ders", members: "Grup üyeleri", members_none: "(grup üyeleri henüz eklenmedi)", supervisor: "Danışman", unit: "Birim fiyat", total: "Toplam değer", range: "Tipik hata aralığı", index: "Fiyat endeksi (medyan=100)",
    pred: "Model tahmini", ask: "İstenen", diff: "Fark", unreliable: "GÜVENİLMEZ", loaded: "ilan gösteriliyor", none: "Gösterilecek ilan yok", assume: "Varsayılan (eğitim verisi) kullanılan alanlar", legend: "Gösterge", class_f: "Değer sınıfı",
    median: "Medyan = 100", act: "Etkinleştir", active: "aktif", trained: "Eğitim", n: "Kayıt", best: "En iyi model", select_loc: "Önce haritadan bir konum seçin.", picking: "Haritada konumu seçin…", base: "Taban", scenario: "Senaryo",
    before: "Önce", after: "Sonra", old_on_new: "Eski model – yeni satırlar (gerçek test)", training: "Eğitiliyor…", valid_rows: "geçerli satır", errors: "hata", warnings: "uyarı", row: "Satır", no_listing_layer: "Katman yok" },
  en: { parcel: "Selected parcel", click_hint: "Click a point on the map: location and prediction are filled automatically.", area: "Area (m²)", zoning: "Zoning", emsal: "FAR (KAKS)", gabari: "Height (floors)", tapu: "Title deed", asking: "Asking price (TL)",
    predict: "Predict", compare: "Compare price", t_map: "Map & Filters", t_rec: "Best value", t_scn: "Scenario", t_data: "Data & Model", layers: "Layers",
    m_none: "None", m_value: "Prediction (TL/m²)", m_heat: "Heatmap", m_index: "Price index", m_class: "Value class", c_listings: "Listing points", c_unrel: "Show unreliable cells (grey)", c_base: "Online basemap (optional)",
    filters: "Filters", bmin: "Budget min (TL)", bmax: "Budget max (TL)", amin: "Area min (m²)", amax: "Area max (m²)", apply: "Apply", reset: "Reset",
    rec_hint: "Listings matching your filters are ranked by the model's out-of-fold prediction, best value first.", rec_go: "Show best-value listings",
    scn_hint: "Model-based scenario for the selected parcel. Results are not guaranteed causal effects.", scn_emsal: "New FAR", add_park: "+ Park (pick on map)", add_metro: "+ Metro (pick on map)", run_scn: "Run scenario", run_area: "Effect on nearby listings",
    model: "Model", figs: "Analysis figures", versions: "Model versions", upload: "Upload data (CSV / XLSX / GeoJSON)", templates: "templates", retrain: "Retrain with uploaded data", downloads: "Downloads",
    d_pred: "Prediction table (CSV)", d_geo: "Listings (GeoJSON)", d_ras: "Map rasters (ZIP)", d_grid: "Grid predictions (CSV.GZ)", d_rep: "Model report (JSON)", d_val: "Valuation result (CSV)",
    course: "Course", members: "Group members", members_none: "(group members not added yet)", supervisor: "Supervisor", unit: "Unit price", total: "Total value", range: "Typical error range", index: "Price index (median=100)",
    pred: "Model prediction", ask: "Asking", diff: "Difference", unreliable: "UNRELIABLE", loaded: "listings shown", none: "No listings to show", assume: "Defaults (training data) used for", legend: "Legend", class_f: "Value class",
    median: "Median = 100", act: "Activate", active: "active", trained: "Trained", n: "Records", best: "Best model", select_loc: "Select a location on the map first.", picking: "Pick the location on the map…", base: "Base", scenario: "Scenario",
    before: "Before", after: "After", old_on_new: "Old model on new rows (true holdout)", training: "Training…", valid_rows: "valid rows", errors: "errors", warnings: "warnings", row: "Row", no_listing_layer: "No layer" }
};
let LANG = localStorage.getItem("lang") || "tr", META = null, map, L_ = {}, LEG = null;
let cur = null, clickMode = "parcel", newPark = [], newMetro = [], uploadToken = null, lastResult = null, selClasses = new Set([1, 2, 3, 4, 5]);
const t = k => (TXT[LANG][k] ?? k);
const pick = o => o && typeof o === "object" ? (o[LANG] ?? o.tr) : o;
const api = async (url, opt) => {
  const r = await fetch(apiUrl(url), opt); let body = null;
  try { body = await r.json(); } catch { }
  if (!r.ok) { const d = body && body.detail; throw new Error(d ? (typeof d === "string" ? d : pick(d)) : r.statusText); }
  return body;
};
const LABEL_COLOR = { UCUZ: "#2a9d4a", MAKUL: "#e0a100", PAHALI: "#d7191c" };

function applyLang() {
  document.documentElement.lang = LANG; $("#lang").textContent = LANG === "tr" ? "EN" : "TR";
  $$("[data-i]").forEach(e => e.textContent = t(e.dataset.i));
  if (META) renderHeader();
}
function renderHeader() {
  const p = META.project;
  const mem = p.members && p.members.length ? p.members.map(m => `${esc(m.name)}${m.student_no ? " (" + esc(m.student_no) + ")" : ""}`).join(", ") : t("members_none");
  $("#h-title").textContent = p.title;
  $("#h-course").textContent = `${t("course")}: ${p.course_code} ${p.course_name} · ${p.university} · ${p.department} · ${p.study_area}`;
  $("#h-people").innerHTML = `${t("members")}: ${mem} · ${t("supervisor")}: ${esc(p.supervisor)}`;
  $("#f-title").textContent = p.title;
  $("#f-people").innerHTML = `${t("members")}: ${mem} · ${t("supervisor")}: ${esc(p.supervisor)}`;
  $("#f-disc").textContent = pick(META.disclaimer);
  const pr = META.status.problems;
  $("#banner").hidden = pr.length === 0; $("#banner").innerHTML = pr.map(x => "⚠ " + esc(pick(x))).join("<br>");
}
function fillSelects() {
  const opt = (v, l) => `<option value="${esc(v)}">${esc(l)}</option>`;
  $("#p-imar").innerHTML = opt("", "—") + Object.entries(META.imar_labels).map(([k, v]) => opt(k, v)).join("");
  $("#p-tapu").innerHTML = opt("", "—") + Object.entries(META.tapu_labels).map(([k, v]) => opt(k, v)).join("");
  $("#f-imar").innerHTML = Object.entries(META.imar_labels).map(([k, v]) => `<label><input type="checkbox" value="${k}"> ${esc(v)}</label>`).join("");
}
function initMap() {
  map = L.map("map", { zoomControl: true }).setView([41.07, 28.25], 11);
  L_.base = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap contributors" }).addTo(map);
  L_.listings = L.layerGroup().addTo(map); L_.marker = L.layerGroup().addTo(map); L_.fac = L.layerGroup().addTo(map);
  map.on("click", onMapClick);
  LEG = L.control({ position: "bottomright" }); LEG.onAdd = () => { const d = L.DomUtil.create("div", "legend"); d.id = "legend"; return d; }; LEG.addTo(map);
}
async function loadBoundary() {
  try { const g = await api("/api/boundary"); if (g.features.length) { L_.boundary = L.geoJSON(g, { style: { color: "#14284b", weight: 2, fill: false } }).addTo(map); map.fitBounds(L_.boundary.getBounds()); } } catch { }
}
function filters() {
  const q = new URLSearchParams(); const set = (k, v) => { if (v !== null && v !== "" && !isNaN(v)) q.set(k, v); };
  set("budget_min", num("#f-bmin")); set("budget_max", num("#f-bmax")); set("area_min", num("#f-amin")); set("area_max", num("#f-amax"));
  const im = $$("#f-imar input:checked").map(e => e.value); if (im.length) q.set("imar", im.join(","));
  if (selClasses.size && selClasses.size < 5) q.set("classes", [...selClasses].join(","));
  return q;
}
async function loadListings() {
  L_.listings.clearLayers();
  let g; try { g = await api("/api/listings?" + filters()); } catch (e) { $("#f-count").textContent = e.message; return; }
  g.features.forEach(f => {
    const p = f.properties, [lon, lat] = f.geometry.coordinates;
    const m = L.circleMarker([lat, lon], { radius: 6, color: "#222", weight: 1, fillColor: LABEL_COLOR[p.label] || "#3b6fb6", fillOpacity: .9 });
    m.bindPopup(() => listingPopup(p, lat, lon)); m.addTo(L_.listings);
  });
  $("#f-count").textContent = g.features.length ? `${g.features.length} ${t("loaded")}` : t("none");
}
function listingPopup(p, lat, lon) {
  const d = document.createElement("div"); d.style.minWidth = "210px";
  d.innerHTML = `<b>${esc(p.imar_label || p.imar)}</b> · ${esc(p.mahalle || "")}<br>${t("area")}: ${fmt(p.area_m2)}<br>${t("asking")}: ${fmt(p.price_tl)} TL<br>${t("unit")}: ${fmt(p.unit_tl_m2)} TL/m²<br>` +
    (p.pred_unit != null ? `${t("pred")}: ${fmt(p.pred_unit)} TL/m² ${p.label ? `<span class="tag ${p.label}">${p.label}</span>` : ""}<br>` : "") +
    `${t("emsal")}: ${p.emsal ?? "–"} · ${t("gabari")}: ${p.gabari ?? "–"} · ${esc(p.tapu_label || "–")}<br>${esc(p.ilan_tarihi || "")}<br><button class="btn small" style="margin-top:4px">${t("compare")}</button>`;
  $("button", d).onclick = () => { setParcel(lat, lon, { area: p.area_m2, imar: p.imar, emsal: p.emsal, gabari: p.gabari, tapu: p.tapu, ask: p.price_tl }); map.closePopup(); runCompare(); };
  return d;
}
function setParcel(lat, lon, o = {}) {
  cur = { lat, lon }; $("#p-lat").value = lat.toFixed(6); $("#p-lon").value = lon.toFixed(6);
  const set = (id, v) => { if (v !== undefined) $(id).value = v ?? ""; };
  set("#p-area", o.area); set("#p-imar", o.imar); set("#p-emsal", o.emsal); set("#p-gabari", o.gabari); set("#p-tapu", o.tapu); set("#p-ask", o.ask);
  L_.marker.clearLayers(); L.marker([lat, lon]).addTo(L_.marker);
}
function parcelBody() {
  const lat = num("#p-lat"), lon = num("#p-lon");
  if (lat == null || lon == null) throw new Error(t("select_loc"));
  return { latitude: lat, longitude: lon, area_m2: num("#p-area"), imar: $("#p-imar").value || null, emsal: num("#p-emsal"), gabari: num("#p-gabari"), tapu: $("#p-tapu").value || null };
}
function onMapClick(e) {
  const { lat, lng } = e.latlng;
  if (clickMode === "park" || clickMode === "metro") {
    (clickMode === "park" ? newPark : newMetro).push({ latitude: lat, longitude: lng }); clickMode = "parcel"; drawFacilities(); return;
  }
  setParcel(lat, lng); runPredict();
}
function drawFacilities() {
  L_.fac.clearLayers();
  newPark.forEach(p => L.circleMarker([p.latitude, p.longitude], { radius: 9, color: "#1b7a1b", fillColor: "#5cd65c", fillOpacity: .8 }).bindTooltip("Park").addTo(L_.fac));
  newMetro.forEach(p => L.circleMarker([p.latitude, p.longitude], { radius: 9, color: "#7a1b1b", fillColor: "#ff6b6b", fillOpacity: .8 }).bindTooltip("Metro").addTo(L_.fac));
  $("#s-list").textContent = `Park: ${newPark.length} · Metro: ${newMetro.length}`;
}
const cov = r => r.warning_tr ? `<div class="warn">⚠ ${esc(r.warning_tr)} (${t("unreliable")})</div>` : "";
function renderPred(r) {
  let h = `<div class="big">${fmt(r.unit_tl_m2)} TL/m²</div><div>${t("total")}: <b>${fmt(r.total_tl)} TL</b> (${fmt(r.area_m2)} m²)</div>` +
    `<div class="small">${t("range")}: ${fmt(r.range_unit_tl_m2[0])} – ${fmt(r.range_unit_tl_m2[1])} TL/m²</div>` +
    (r.price_index != null ? `<div class="small">${t("index")}: <b>${fmt(r.price_index, 0)}</b></div>` : "") + cov(r);
  if (r.assumptions && r.assumptions.length) h += `<div class="small hint">${t("assume")}: ${r.assumptions.map(a => esc(a.field) + "=" + esc(typeof a.value === "number" ? fmt(a.value, 2) : a.value)).join(", ")}</div>`;
  return h;
}
async function runPredict() {
  try { const r = await api("/api/predict", jpost(parcelBody())); lastResult = { ...parcelBody(), ...flat(r) }; $("#result").innerHTML = renderPred(r); } catch (e) { $("#result").innerHTML = `<div class="warn">${esc(e.message)}</div>`; }
}
async function runCompare() {
  try {
    const ask = num("#p-ask"); if (ask == null) throw new Error(t("asking") + "?");
    const r = await api("/api/compare", jpost({ ...parcelBody(), asking_price_tl: ask }));
    lastResult = { ...parcelBody(), ...flat(r) };
    $("#result").innerHTML = `<div><span class="tag ${r.label}">${r.label}</span> <span class="small">${esc(r.label_tr)}</span></div>` +
      `<div class="small">${t("ask")}: ${fmt(r.asking_price_tl)} TL (${fmt(r.asking_unit_tl_m2)} TL/m²) · ${t("pred")}: ${fmt(r.total_tl)} TL · ${t("diff")}: <b>${fmt(r.diff_pct, 1)}%</b></div>` + renderPred(r);
  } catch (e) { $("#result").innerHTML = `<div class="warn">${esc(e.message)}</div>`; }
}
const flat = r => ({ unit_tl_m2: r.unit_tl_m2, total_tl: r.total_tl, price_index: r.price_index, reliable: r.coverage?.reliable, label: r.label, asking_price_tl: r.asking_price_tl, diff_pct: r.diff_pct, model_version: r.model_version });
const jpost = b => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });

// ---- raster katmanları + gösterge ----
async function setMode(mode) {
  ["overlay", "heat"].forEach(k => { if (L_[k]) { map.removeLayer(L_[k]); L_[k] = null; } });
  if (mode === "none") return renderLegend(mode);
  try {
    if (mode === "heat") {
      const h = await api("/api/grid/heat");
      L_.heat = L.heatLayer(h.points, { radius: 14, blur: 18, maxZoom: 14, gradient: { .2: "#2c7bb6", .4: "#abd9e9", .6: "#ffffbf", .8: "#fdae61", 1: "#d7191c" } }).addTo(map);
    } else {
      const q = new URLSearchParams({ mode, show_unreliable: $("#c-unrel").checked });
      if (selClasses.size < 5) q.set("classes", [...selClasses].join(","));
      const r = await fetch(apiUrl("/api/grid/overlay?" + q)); if (!r.ok) throw new Error((await r.json()).detail?.[LANG] || r.statusText);
      const b = JSON.parse(r.headers.get("X-Bounds")); const url = URL.createObjectURL(await r.blob());
      L_.overlay = L.imageOverlay(url, b, { opacity: .8, interactive: false }).addTo(map);
    }
  } catch (e) { $("#banner").hidden = false; $("#banner").textContent = "⚠ " + e.message; }
  renderLegend(mode);
}
async function renderLegend(mode) {
  if (!LEG_DATA) try { LEG_DATA = await api("/api/grid/legend"); } catch { LEG_DATA = null; }
  const el = $("#legend"); if (!el) return;
  let h = `<b>${t("legend")}</b><br>`;
  if (LEG_DATA) {
    if (mode === "index") h += `<div class="bar" style="background:linear-gradient(90deg,#4575b4,#ffffbf,#d73027)"></div><div style="display:flex;justify-content:space-between"><span>&lt;60</span><span>100</span><span>&gt;170</span></div><div>${t("median")} (${fmt(LEG_DATA.median_tl_m2)} TL/m²)</div>`;
    else if (mode === "heat") h += `<div class="bar" style="background:linear-gradient(90deg,#2c7bb6,#abd9e9,#ffffbf,#fdae61,#d7191c)"></div><div style="display:flex;justify-content:space-between"><span>↓</span><span>TL/m²</span><span>↑</span></div>`;
    else if (mode === "value") h += `<div class="bar" style="background:linear-gradient(90deg,#440154,#21918c,#fde725)"></div><div style="display:flex;justify-content:space-between"><span>↓</span><span>TL/m²</span><span>↑</span></div>`;
    h += `<div style="margin-top:4px"><b>${t("class_f")}</b></div>` + LEG_DATA.classes.map(c => `<label style="flex-direction:row;gap:4px;color:#222"><input type="checkbox" data-c="${c.id}" ${selClasses.has(c.id) ? "checked" : ""}><i style="background:${c.color}"></i>${esc(LANG === "tr" ? c.name_tr : c.name_en)} (${fmt(c.from)}–${fmt(c.to)})</label>`).join("");
  }
  h += `<div style="margin-top:4px">` + ["UCUZ", "MAKUL", "PAHALI"].map(k => `<span><i style="background:${LABEL_COLOR[k]};border-radius:6px"></i>${k}</span>`).join(" ") + `</div>`;
  el.innerHTML = h; L.DomEvent.disableClickPropagation(el);
  $$("input[data-c]", el).forEach(i => i.onchange = () => { i.checked ? selClasses.add(+i.dataset.c) : selClasses.delete(+i.dataset.c); const m = $("input[name=mode]:checked").value; if (m !== "none") setMode(m); loadListings(); });
}
let LEG_DATA = null;

// ---- öneri / senaryo ----
async function runRec() {
  const q = filters(); q.set("n", 10);
  try {
    const r = await api("/api/recommendations?" + q);
    $("#rec-list").innerHTML = r.items.length ? r.items.map((i, k) => `<div class="item" data-k="${k}"><b>${k + 1}. ${esc(i.mahalle || "")}</b> <span class="tag ${i.label}">${i.label}</span><br><span class="small">${fmt(i.area_m2)} m² · ${fmt(i.price_tl)} TL · ${fmt(i.unit_tl_m2)} → ${t("pred")}: ${fmt(i.pred_unit_tl_m2)} TL/m² (${fmt(i.diff_pct, 1)}%)</span></div>`).join("") : `<div class="hint">${t("none")}</div>`;
    $$("#rec-list .item").forEach(e => e.onclick = () => { const i = r.items[+e.dataset.k]; map.setView([i.latitude, i.longitude], 15); L.popup().setLatLng([i.latitude, i.longitude]).setContent(`${esc(i.mahalle || "")}: ${fmt(i.price_tl)} TL`).openOn(map); });
  } catch (e) { $("#rec-list").innerHTML = `<div class="warn">${esc(e.message)}</div>`; }
}
async function runScenario() {
  try {
    const b = { ...parcelBody(), scenario_emsal: num("#s-emsal"), new_park: newPark, new_metro: newMetro };
    const r = await api("/api/scenario", jpost(b));
    const rows = Object.entries(r.changed_inputs).map(([k, [a, c]]) => `<tr><td>${esc(k)}</td><td>${fmt(a, 2)}</td><td>${fmt(c, 2)}</td></tr>`).join("");
    $("#s-result").innerHTML = `<table><tr><th></th><th>${t("base")}</th><th>${t("scenario")}</th></tr><tr><td>TL/m²</td><td>${fmt(r.base_unit_tl_m2)}</td><td><b>${fmt(r.scenario_unit_tl_m2)}</b></td></tr><tr><td>${t("total")}</td><td>${fmt(r.base_total_tl)}</td><td>${fmt(r.scenario_total_tl)}</td></tr></table>` +
      `<div class="big">${r.delta_pct >= 0 ? "+" : ""}${fmt(r.delta_pct, 2)}%</div><table>${rows}</table>` + r.notes.map(n => `<div class="warn">${esc(pick(n))}</div>`).join("") + `<div class="hint">${esc(r.disclaimer_tr)}</div>`;
    lastResult = { ...parcelBody(), ...r, changed_inputs: undefined };
  } catch (e) { $("#s-result").innerHTML = `<div class="warn">${esc(e.message)}</div>`; }
}
async function runArea() {
  const f = newMetro.length ? ["metro", newMetro[newMetro.length - 1]] : newPark.length ? ["park", newPark[newPark.length - 1]] : null;
  if (!f) { $("#s-result").innerHTML = `<div class="warn">${t("add_park")} / ${t("add_metro")}</div>`; return; }
  try {
    const r = await api("/api/scenario/area", jpost({ kind: f[0], latitude: f[1].latitude, longitude: f[1].longitude, radius_m: 3000 }));
    if (r.note) { $("#s-result").innerHTML = `<div class="warn">${esc(pick(r.note))}</div>`; return; }
    const top = [...r.affected].sort((a, b) => Math.abs(b.delta_pct) - Math.abs(a.delta_pct)).slice(0, 8);
    $("#s-result").innerHTML = `<div>n=${r.n ?? 0} · ${LANG === "tr" ? "ortalama değişim" : "mean change"}: <b>${fmt(r.mean_delta_pct ?? 0, 2)}%</b></div><table>${top.map(a => `<tr><td>${esc(a.record_id)}</td><td>${fmt(a.base)}</td><td>${fmt(a.scenario)}</td><td>${fmt(a.delta_pct, 2)}%</td></tr>`).join("")}</table><div class="hint">Model-based estimate, not a guaranteed causal effect.</div>`;
  } catch (e) { $("#s-result").innerHTML = `<div class="warn">${esc(e.message)}</div>`; }
}

// ---- veri & model ----
async function renderModel() {
  META = await api("/api/meta"); renderHeader();
  const m = META.model, g = META.grid;
  if (!m) { $("#m-info").innerHTML = `<div class="warn">${esc(pick(META.status.problems[META.status.problems.length - 1] || {tr: "Model yok", en: "No model"}))}</div>`; $("#versions").textContent = "–"; return; }
  $("#m-info").innerHTML = `<div>${t("best")}: <b>${esc(m.best_model)}</b> · ${m.version} · ${t("trained")}: ${esc(m.trained_at.replace("T", " ").slice(0, 16))} UTC · ${t("n")}: ${m.n_train}</div><div class="small hint">${esc(m.cv.scheme)}</div>` +
    `<table><tr><th>Model</th><th>R²</th><th>RMSE TL/m²</th></tr>${m.metrics_all.map(r => `<tr><td>${esc(r.model)}</td><td>${fmt(r.r2, 3)}</td><td>${fmt(r.rmse_tl_m2)}</td></tr>`).join("")}</table>` +
    (META.status.dataset_complete ? "" : `<div class="warn">${META.status.n_listings} / ${META.status.target_listings} ${LANG === "tr" ? "ilan: veri seti hedef sayıya ulaşmadı" : "listings: dataset below target"}</div>`);
  $("#versions").innerHTML = META.versions.map(v => `<div>${v.version} · ${esc(v.best_model)} · R²=${fmt(v.r2, 3)} · RMSE=${fmt(v.rmse_tl_m2)} · n=${v.n_train} ${v.version === META.current_version ? `<b>(${t("active")})</b>` : `<button class="btn small" data-act="${v.version}">${t("act")}</button>`}</div>`).join("");
  $$("[data-act]").forEach(b => b.onclick = async () => { await api("/api/model/activate/" + b.dataset.act, { method: "POST" }); location.reload(); });
  const figs = ["actual_vs_predicted", "residuals", "feature_importance", "shap_summary", "shap_bar", "hyperparameter_comparison", "moran_scatter", "lisa_map"];
  $("#fig-sel").innerHTML = figs.map(f => `<option>${f}</option>`).join(""); setFig();
  try { const mr = await api("/api/spatial"); const v = mr.variables.log_unit_tl_m2; $("#moran").innerHTML = `Global Moran's I (ln TL/m²) = <b>${fmt(v.I, 3)}</b>, p(sim) = ${fmt(v.p_sim, 4)}, z = ${fmt(v.z_sim, 2)} · ${esc(v.yorum_tr)}`; } catch { }
}
const setFig = () => { const n = $("#fig-sel").value; $("#fig-img").src = apiUrl(`/api/model/figure/${n}?v=${META.current_version}`); };
function renderReport(r) {
  let h = `<div class="${r.n_errors ? "warn" : "ok"}">${esc(LANG === "tr" ? r.message_tr : r.message_en)} (${r.n_valid}/${r.n_rows} ${t("valid_rows")}, ${r.n_errors} ${t("errors")}, ${r.n_warnings} ${t("warnings")})</div>`;
  const li = a => a.slice(0, 60).map(e => `<li>${e.row ? t("row") + " " + e.row + (e.column ? " [" + esc(e.column) + "]" : "") + ": " : ""}${esc(LANG === "tr" ? e.tr : e.en)}</li>`).join("");
  if (r.errors.length) h += `<ul class="errlist">${li(r.errors)}</ul>`; if (r.warnings.length) h += `<ul class="errlist">${li(r.warnings)}</ul>`;
  return h;
}
async function doUpload(file) {
  const fd = new FormData(); fd.append("file", file); $("#u-report").textContent = "…"; $("#u-retrain").hidden = true;
  try { const r = await api("/api/upload", { method: "POST", body: fd }); uploadToken = r.token; $("#u-report").innerHTML = renderReport(r); $("#u-retrain").hidden = !r.can_retrain; }
  catch (e) { $("#u-report").innerHTML = `<div class="warn">${esc(e.message)}</div>`; }
}
async function doRetrain() {
  const pg = $("#u-progress"); pg.hidden = false; $("#u-retrain").disabled = true; $("#u-result").textContent = "";
  try {
    const j = await api("/api/retrain", jpost({ token: uploadToken }));
    for (;;) {
      await new Promise(r => setTimeout(r, 1500)); const s = await api("/api/retrain/" + j.id);
      $("div", pg).style.width = (s.progress * 100) + "%"; $("span", pg).textContent = `${s.message} (${Math.round(s.progress * 100)}%)`;
      if (s.state === "error") throw new Error(s.error);
      if (s.state === "done") { showBeforeAfter(s.result); break; }
    }
    LEG_DATA = null; await renderModel(); await loadListings(); const m = $("input[name=mode]:checked").value; if (m !== "none") setMode(m);
  } catch (e) { $("#u-result").innerHTML = `<div class="warn">${esc(e.message)}</div>`; }
  $("#u-retrain").disabled = false;
}
function showBeforeAfter(r) {
  const b = r.before, a = r.after, row = (l, x) => x ? `<tr><td>${l}</td><td>${esc(x.version)} (${esc(x.model)})</td><td>${fmt(x.cv.r2, 3)}</td><td>${fmt(x.cv.rmse_tl_m2)}</td><td>${x.n_train}</td></tr>` : "";
  $("#u-result").innerHTML = `<div class="ok">+${r.added} · ${LANG === "tr" ? "atlanan mükerrer" : "duplicates skipped"}: ${r.skipped_duplicates} · ${LANG === "tr" ? "harita yenilendi" : "maps regenerated"}: ${r.grid_regenerated ? "✔" : "✘"}</div>` +
    `<table><tr><th></th><th>${LANG === "tr" ? "Sürüm" : "Version"}</th><th>R² (CV)</th><th>RMSE (CV)</th><th>n</th></tr>${row(t("before"), b)}${row(t("after"), a)}</table>` +
    (b && b.old_model_on_new_rows && b.old_model_on_new_rows.r2 != null ? `<div class="small">${t("old_on_new")}: R²=${fmt(b.old_model_on_new_rows.r2, 3)}, RMSE=${fmt(b.old_model_on_new_rows.rmse_tl_m2)} (n=${b.old_model_on_new_rows.n})</div>` : "");
}
async function downloadValuation() {
  if (!lastResult) { alert(t("select_loc")); return; }
  const r = await fetch(apiUrl("/api/download/valuation.csv"), jpost({ rows: [lastResult] })); const a = document.createElement("a");
  a.href = URL.createObjectURL(await r.blob()); a.download = "degerleme_sonucu.csv"; a.click();
}

async function init() {
  initMap(); applyLang();
  try { META = await api("/api/meta"); } catch (e) { $("#banner").hidden = false; $("#banner").textContent = "API: " + e.message; return; }
  applyLang(); fillSelects(); renderHeader();
  $$("#tabs button").forEach(b => b.onclick = () => { $$("#tabs button").forEach(x => x.classList.toggle("on", x === b)); $$(".tab").forEach(x => x.classList.toggle("on", x.id === "tab-" + b.dataset.tab)); });
  $("#lang").onclick = () => { LANG = LANG === "tr" ? "en" : "tr"; localStorage.setItem("lang", LANG); applyLang(); renderModel(); renderLegend($("input[name=mode]:checked").value); };
  $("#btn-predict").onclick = runPredict; $("#btn-compare").onclick = runCompare; $("#btn-rec").onclick = runRec;
  $("#f-apply").onclick = () => { loadListings(); const m = $("input[name=mode]:checked").value; if (m !== "none") setMode(m); };
  $("#f-reset").onclick = () => { $$("#tab-map input[type=number]").forEach(i => i.value = ""); $$("#f-imar input").forEach(i => i.checked = false); selClasses = new Set([1, 2, 3, 4, 5]); $("#f-apply").click(); renderLegend($("input[name=mode]:checked").value); };
  $$("input[name=mode]").forEach(r => r.onchange = () => setMode(r.value));
  $("#c-unrel").onchange = () => { const m = $("input[name=mode]:checked").value; if (m !== "none") setMode(m); };
  $("#c-listings").onchange = e => e.target.checked ? map.addLayer(L_.listings) : map.removeLayer(L_.listings);
  $("#c-base").onchange = e => e.target.checked ? map.addLayer(L_.base) : map.removeLayer(L_.base);
  $("#s-park").onclick = () => { clickMode = "park"; $("#s-list").textContent = t("picking"); };
  $("#s-metro").onclick = () => { clickMode = "metro"; $("#s-list").textContent = t("picking"); };
  $("#s-clear").onclick = () => { newPark = []; newMetro = []; clickMode = "parcel"; $("#s-emsal").value = ""; $("#s-result").innerHTML = ""; drawFacilities(); };
  $("#s-run").onclick = runScenario; $("#s-area").onclick = runArea;
  $("#fig-sel").onchange = setFig; $("#u-file").onchange = e => e.target.files[0] && doUpload(e.target.files[0]);
  $("#u-retrain").onclick = doRetrain; $("#d-val").onclick = downloadValuation;
  drawFacilities(); await loadBoundary(); await loadListings(); await renderModel(); renderLegend("none");
}
window.addEventListener("DOMContentLoaded", init);