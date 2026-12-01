// Hull mellom døgnhvileplasser – nettkart i EUREF89 UTM 33 (EPSG:25833) med OpenLayers, proj4 og flatgeobuf
// fra vendor/ (ingen CDN). Kartet leser bare statiske filer i data/. Vegnett og hull er FlatGeobuf med romlig
// indeks: flatgeobuf.deserialize(url, bbox) henter bare objektene i utsnittet med HTTP range requests.
// All tekst fra datafilene escapes med esc() før den settes inn i HTML.

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const tall = (x, d = 0) => Number(x).toLocaleString("nb-NO", { maximumFractionDigits: d, minimumFractionDigits: d });
const timer = (t) => {
  if (t === null || t === undefined || !Number.isFinite(Number(t))) return "ingen plass nåbar";
  const m = Math.round(Number(t) * 60);
  return `${Math.floor(m / 60)} t ${m % 60} min`;
};

const FARGE = { mellom: "#f47230", blind: "#8a3ffc", grense: "#f2a600", veg: "#34495e", plass: "#257de0",
  hovednett: "rgba(25, 135, 84, 0.45)", samlet: "rgba(25, 135, 84, 0.2)", raste: "#6f6f6f" };

// ---------- projeksjon og bakgrunn ----------
const EPSG = "EPSG:25833";
proj4.defs(EPSG, "+proj=utm +zone=33 +ellps=GRS80 +towgs84=0,0,0,0,0,0,0 +units=m +no_defs");
ol.proj.proj4.register(proj4);
const UTSTREKNING = [-2500000, 3500000, 3045984, 9045984];
ol.proj.get(EPSG).setExtent(UTSTREKNING);
const NORGE = [-90000, 6430000, 1130000, 7970000];
const KV_RUTENETT = new ol.tilegrid.TileGrid({
  extent: UTSTREKNING, origin: [-2500000, 9045984], tileSize: 256,
  resolutions: Array.from({ length: 18 }, (_, z) => 21664 / 2 ** z),
});
const bakgrunn = new ol.layer.Tile({
  opacity: 0.85,
  source: new ol.source.XYZ({
    url: "https://cache.kartverket.no/v1/wmts/1.0.0/topograatone/default/utm33n/{z}/{y}/{x}.png",
    projection: EPSG, crossOrigin: "anonymous", tileGrid: KV_RUTENETT,
    attributions: '© <a href="https://www.kartverket.no/" target="_blank" rel="noopener">Kartverket</a> · NVDB © Statens vegvesen (NLOD)',
  }),
});

// ---------- lag ----------
const geojson = new ol.format.GeoJSON({ dataProjection: EPSG, featureProjection: EPSG });
const vegKilde = new ol.source.Vector();
const hullKilde = new ol.source.Vector();
const plassKilde = new ol.source.Vector({ url: "data/plasser.geojson", format: geojson });
const forslagKilde = new ol.source.Vector({ url: "data/forslag.geojson", format: geojson });
const rasteKilde = new ol.source.Vector({ url: "data/rasteplasser.geojson", format: geojson });
const tentKilde = new ol.source.Vector({ url: "data/ten_t.geojson", format: geojson });

let variant = "hoved";
const iVariant = (f) => (variant === "hoved" ? f.get("i_hoved") : variant === "ug" ? f.get("i_ug") : f.get("i_diff")) === 1;
const klasse = (f) => (variant === "ug" ? f.get("klasse_ug") : f.get("klasse")) || "mellom plasser";

// mørk blågrå veg med hvit kant: synlig både på gråtonekartet og på hvit bakgrunn
const vegStil = [
  new ol.style.Style({ stroke: new ol.style.Stroke({ color: "rgba(255,255,255,0.9)", width: 4 }), zIndex: 0 }),
  new ol.style.Style({ stroke: new ol.style.Stroke({ color: FARGE.veg, width: 2 }), zIndex: 1 }),
];
const hullStiler = {
  "mellom plasser": new ol.style.Style({ stroke: new ol.style.Stroke({ color: FARGE.mellom, width: 4 }) }),
  blindveg: new ol.style.Style({ stroke: new ol.style.Stroke({ color: FARGE.blind, width: 4, lineDash: [8, 5] }) }),
  "ved grensen": new ol.style.Style({ stroke: new ol.style.Stroke({ color: FARGE.grense, width: 4 }) }),
};
const plassStil = (f) => {
  const lading = Number(f.get("lading_store")) > 0 || f.get("lading_ovrig") === "Ja";
  const fill = new ol.style.Fill({ color: FARGE.plass });
  const stroke = new ol.style.Stroke({ color: "#ffffff", width: 1.5 });
  return new ol.style.Style({
    image: lading ? new ol.style.RegularShape({ points: 4, radius: 7.5, angle: Math.PI / 4, fill, stroke })
      : new ol.style.Circle({ radius: 5.5, fill, stroke }),
    zIndex: 5,
  });
};
const forslagStil = (f) => new ol.style.Style({
  image: new ol.style.RegularShape({ points: 4, radius: 8, angle: 0,
    fill: new ol.style.Fill({ color: "#ffffff" }), stroke: new ol.style.Stroke({ color: "#000000", width: 2 }) }),
  text: new ol.style.Text({ text: String(f.get("rang")), offsetX: 13, offsetY: -9, font: "bold 12px system-ui, sans-serif",
    fill: new ol.style.Fill({ color: "#111" }), stroke: new ol.style.Stroke({ color: "#fff", width: 3 }) }),
  zIndex: 6,
});

const tentStiler = {
  hovednett: new ol.style.Style({ stroke: new ol.style.Stroke({ color: FARGE.hovednett, width: 12 }) }),
  "samlet nett": new ol.style.Style({ stroke: new ol.style.Stroke({ color: FARGE.samlet, width: 9 }) }),
};
const rasteStil = (f) => new ol.style.Style({
  image: new ol.style.Circle({ radius: 3.5,
    fill: f.get("kandidat") === 1 ? new ol.style.Fill({ color: FARGE.raste }) : new ol.style.Fill({ color: "#ffffff" }),
    stroke: new ol.style.Stroke({ color: FARGE.raste, width: 1.2 }) }),
  zIndex: 4,
});
const tentLag = new ol.layer.Vector({ source: tentKilde, style: (f) => tentStiler[f.get("nett")], visible: false });
const rasteLag = new ol.layer.Vector({ source: rasteKilde, style: rasteStil, visible: false });
const vegLag = new ol.layer.Vector({ source: vegKilde, style: vegStil });
const hullLag = new ol.layer.Vector({ source: hullKilde, style: (f) => (iVariant(f) ? hullStiler[klasse(f)] : null) });
const plassLag = new ol.layer.Vector({ source: plassKilde, style: plassStil });
const forslagLag = new ol.layer.Vector({ source: forslagKilde, style: forslagStil });

const mobil = () => window.matchMedia("(max-width: 640px)").matches;
const kart = new ol.Map({
  target: "kart",
  layers: [bakgrunn, tentLag, vegLag, hullLag, rasteLag, plassLag, forslagLag],
  view: new ol.View({ projection: EPSG, extent: UTSTREKNING, constrainOnlyCenter: true,
    center: ol.extent.getCenter(NORGE), resolution: 1500, minResolution: 2, maxResolution: 6000, enableRotation: false }),
  controls: ol.control.defaults.defaults({ rotate: false, attributionOptions: { collapsible: true } })
    .extend([new ol.control.ScaleLine({ units: "metric" })]),
});
window.kart = kart;
kart.getView().fit(NORGE, { padding: [20, 20, 20, mobil() ? 20 : 390] });

// ---------- FlatGeobuf: hent bare det som ligger i utsnittet ----------
async function lesFgb(url, kilde, bbox) {
  const rect = { minX: bbox[0], minY: bbox[1], maxX: bbox[2], maxY: bbox[3] };
  const nye = [];
  for await (const f of flatgeobuf.deserialize(url, rect)) nye.push(geojson.readFeature(f));
  return nye;
}
const hentet = { veg: [], hull: [] };   // utsnitt som allerede er hentet
const dekket = (liste, bbox) => liste.some((b) => ol.extent.containsExtent(b, bbox));
async function hentUtsnitt() {
  const bbox = ol.extent.buffer(kart.getView().calculateExtent(kart.getSize()), 20000);
  for (const [navn, url, kilde] of [["veg", "data/vegnett.fgb", vegKilde], ["hull", "data/hull.fgb", hullKilde]]) {
    if (dekket(hentet[navn], bbox)) continue;
    try {
      const nye = await lesFgb(url, kilde, bbox);
      const finnes = new Set(kilde.getFeatures().map((f) => f.get("fgbnokkel")));
      const leggTil = nye.filter((f) => {
        const k = `${f.get("veg")}|${f.get("fylke")}|${f.get("hull_id")}|${f.getGeometry().getFirstCoordinate().join(",")}`;
        f.set("fgbnokkel", k);
        return !finnes.has(k);
      });
      kilde.addFeatures(leggTil);
      hentet[navn].push(bbox);
    } catch (e) {
      console.error("Kunne ikke lese", url, e);
    }
  }
  window.kartKlar = true;
}
kart.on("moveend", hentUtsnitt);

// ---------- tall og kontroller ----------
let meta = null;
const NOKKEL = { hoved: "fast_2.5_grense", ug: "fast_2.5_uten_grense", diff: "diff_grense" };
function visTall() {
  if (!meta) return;
  const v = meta.varianter[NOKKEL[variant]];
  document.getElementById("tall").innerHTML = `
    <div><b>${tall(v.andel_hull * 100, 1)} %</b><span>av ${tall(v.km_er)} km E/R i hull (${tall(v.km_hull)} km)</span></div>
    <div><b>${tall(v.antall_hull_10km)}</b><span>hull på minst 10 km</span></div>
    <div><b>${tall(v.vtkm_andel_hull * 100, 1)} %</b><span>av kjøringen med lange kjøretøy går i hull</span></div>
    <div><b>${tall(meta.med_lading)} av ${tall(meta.dognhvileplasser)}</b><span>plasser har tungbillading</span></div>`;
}
fetch("data/meta.json").then((r) => r.json()).then((m) => { meta = m; visTall(); });

document.querySelectorAll('input[name="variant"]').forEach((r) => r.addEventListener("change", () => {
  variant = r.value;
  hullLag.changed();
  forslagLag.setVisible(document.getElementById("vis-forslag").checked && variant === "hoved");
  visTall();
}));
document.getElementById("vis-plasser").addEventListener("change", (e) => plassLag.setVisible(e.target.checked));
document.getElementById("vis-forslag").addEventListener("change", (e) => forslagLag.setVisible(e.target.checked && variant === "hoved"));
document.getElementById("vis-raste").addEventListener("change", (e) => rasteLag.setVisible(e.target.checked));
document.getElementById("vis-tent").addEventListener("change", (e) => tentLag.setVisible(e.target.checked));
document.getElementById("vis-bakgrunn").addEventListener("change", (e) => bakgrunn.setVisible(e.target.checked));

// ---------- klikk ----------
const vegnr = (v) => String(v ?? "").split(" ")[0].replace(/^EV/, "E").replace(/^RV/, "Rv ");
const rad = (k, v) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`;
// ---------- sted: lenker til Street View, Vegkart og Norgeskart, og punktinfo fra Geonorge ----------
const markorKilde = new ol.source.Vector();
kart.addLayer(new ol.layer.Vector({ source: markorKilde, zIndex: 10, style: new ol.style.Style({
  image: new ol.style.Circle({ radius: 6, fill: new ol.style.Fill({ color: "rgba(0,0,0,0)" }),
    stroke: new ol.style.Stroke({ color: "#111", width: 2.5 }) }) }) }));
const tilLonLat = (xy) => ol.proj.transform(xy, EPSG, "EPSG:4326");
function seStedet(xy) {
  const [x, y] = xy.map(Math.round);
  const [lon, lat] = tilLonLat(xy);
  const lenke = (url, tekst) => `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(tekst)}</a>`;
  return `<p class="lenker">Se stedet: ${
    lenke(`https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${lat.toFixed(6)},${lon.toFixed(6)}`, "Google Street View")}${
    lenke(`https://vegkart.atlas.vegvesen.no/#kartlag:geodata/@${x},${y},15`, "NVDB Vegkart")}${
    lenke(`https://norgeskart.no/#!?project=norgeskart&layers=1002&zoom=14&lat=${y}&lon=${x}&markerLat=${y}&markerLon=${x}`, "Norgeskart")}</p>`;
}
const radK = (k, v, kopier) => `<tr><th>${esc(k)}</th><td>${v}${kopier
  ? ` <button class="kopier" type="button" data-kopier="${esc(kopier)}" title="Kopier">Kopier</button>` : ""}</td></tr>`;
const avstand = (m) => (m < 1000 ? `${tall(m)} m` : `${tall(m / 1000, 1)} km`);
async function geonorge(sti) {
  const r = await fetch(`https://ws.geonorge.no${sti}`);
  if (!r.ok) throw new Error(String(r.status));
  return r.json();
}
let sisteKlikk = 0;
async function punktinfo(xy, info) {
  const nr = ++sisteKlikk;
  const [x, y] = xy.map(Math.round);
  const [lon, lat] = tilLonLat(xy);
  info.innerHTML = `<h2>Punktinfo</h2><table>
    ${radK("UTM 33 (25833)", `Ø ${tall(x)}<br>N ${tall(y)}`, `${x} ${y}`)}
    ${radK("WGS 84 (4326)", `${lat.toFixed(5)}, ${lon.toFixed(5)}`, `${lat.toFixed(6)}, ${lon.toFixed(6)}`)}
    </table><div class="oppslag"><p class="svak">Henter kommune, eiendom og adresse fra Kartverket …</p></div>${seStedet(xy)}`;
  const q = `nord=${y}&ost=${x}&koordsys=25833`;
  const svar = await Promise.allSettled([
    geonorge(`/kommuneinfo/v1/punkt?${q}`),
    geonorge(`/eiendom/v1/punkt?${q}&radius=1&treffPerSide=1`),
    geonorge(`/adresser/v1/punktsok?lat=${lat}&lon=${lon}&radius=2000&treffPerSide=10&utkoordsys=25833`),
  ]);
  const boks = info.querySelector(".oppslag");
  if (nr !== sisteKlikk || !boks) return;   // nytt klikk i mellomtiden
  const [kommune, eiendom, adresse] = svar.map((r) => (r.status === "fulfilled" ? r.value : null));
  const rader = [];
  if (kommune?.kommunenavn) rader.push(radK("Kommune", `${esc(kommune.kommunenavn)} (${esc(kommune.kommunenummer)})`));
  const e = eiendom?.eiendom?.[0];
  if (e) {
    const tekst = e.matrikkelnummertekst || `${e.gardsnummer}/${e.bruksnummer}`;
    rader.push(radK("Eiendom", `${esc(e.kommunenummer)}-${esc(tekst)}<br><span class="svak">gnr ${esc(e.gardsnummer)}, bnr ${
      esc(e.bruksnummer)}${Number(e.festenummer) ? `, fnr ${esc(e.festenummer)}` : ""}</span>`, `${e.kommunenummer}-${tekst}`));
  } else if (eiendom) rader.push(radK("Eiendom", '<span class="svak">ingen teig i punktet</span>'));
  // med utkoordsys=25833 er representasjonspunktet {lon: øst, lat: nord} i meter
  const adr = (adresse?.adresser ?? []).map((a) => ({ ...a, d: Number.isFinite(Number(a.meterDistanseTilPunkt))
    ? Number(a.meterDistanseTilPunkt) : Math.hypot((a.representasjonspunkt?.lon ?? NaN) - x, (a.representasjonspunkt?.lat ?? NaN) - y) }))
    .filter((a) => Number.isFinite(a.d)).sort((p, q2) => p.d - q2.d)[0];
  if (adresse) rader.push(radK("Nærmeste adresse", adr ? `${esc(adr.adressetekst)}<br>${esc(adr.postnummer)} ${esc(adr.poststed)} <span class="svak">(${
    avstand(adr.d)})</span>` : '<span class="svak">ingen innen 2 km</span>'));
  const feil = svar.filter((r) => r.status === "rejected").length;
  boks.innerHTML = `<table>${rader.join("")}</table>${feil ? `<p class="svak">${feil} av 3 oppslag mot Kartverket svarte ikke.</p>` : ""}`;
}
document.getElementById("info").addEventListener("click", (e) => {
  const k = e.target.closest("[data-kopier]");
  if (k) navigator.clipboard?.writeText(k.dataset.kopier).then(() => { k.textContent = "Kopiert"; });
});

kart.on("singleclick", (ev) => {
  const f = kart.forEachFeatureAtPixel(ev.pixel, (x, lag) => (lag === hullLag && !iVariant(x) ? undefined : x),
    { hitTolerance: 6, layerFilter: (l) => l !== vegLag });
  const info = document.getElementById("info");
  const g = f?.getGeometry();
  const xy = g && g.getType() === "Point" ? g.getCoordinates() : ev.coordinate;
  markorKilde.clear();
  markorKilde.addFeature(new ol.Feature(new ol.geom.Point(xy)));
  if (document.body.classList.contains("skjult")) visPanel(true);   // svaret står i panelet
  requestAnimationFrame(() => info.scrollIntoView({ block: "nearest", behavior: "smooth" }));
  if (!f) { punktinfo(xy, info); return; }
  sisteKlikk += 1;
  if (f.get("rang") !== undefined) {
    info.innerHTML = `<h2>Forslag nr. ${esc(f.get("rang"))}</h2><table>${
      rad("Type", f.get("type") === "rasteplass" ? "Eksisterende hovedrasteplass" : "Nytt sted (ingen egnet rasteplass)")
    }${f.get("navn") ? rad("Navn", f.get("navn")) : ""}${rad("Veg", vegnr(f.get("veg")))}${rad("Fjerner", `${tall(f.get("km_fjernet"))} km hull`)}</table>`;
  } else if (f.get("nett") !== undefined) {
    const hoved = f.get("nett") === "hovednett";
    info.innerHTML = `<h2>TEN-T ${esc(f.get("nett"))}: ${esc(f.get("veg"))}</h2><table>${
      rad("AFIR tungbillading", hoved ? "ladepark maks 60 km per retning (100 km ved ÅDT tunge < 800)" : "ladepark maks 100 km per retning")}${
      rad("Frist", "31.12.2030 (bindende, AFIR art. 4)")}</table>
      <p class="hint">Hovednett/samlet nett er avledet fra Prop. 71 LS; NVDB 826 skiller ikke de to.</p>`;
  } else if (f.get("dimensjonerende") !== undefined) {
    info.innerHTML = `<h2>${esc(f.get("navn"))}</h2><table>${rad("Type", "Hovedrasteplass (NVDB 39)")}${rad("Veg", vegnr(f.get("veg")))}${
      rad("Dimensjonerende kjøretøy", f.get("dimensjonerende") ?? "ikke registrert")}${
      rad("Oppstillingsplasser store kjt.", f.get("plasser_store") ?? "ikke registrert")}${
      rad("Lading store kjt.", f.get("lading_store") ?? "ikke registrert")}${rad("Vinterstengning", f.get("vinterstengning") ?? "ikke registrert")}${
      rad("Kandidat for døgnhvile", f.get("kandidat") === 1 ? "ja" : "nei")}${rad("NVDB-id", f.get("nvdb_id"))}</table>`;
  } else if (f.get("plasser_vogntog") !== undefined) {
    const lading = [Number(f.get("lading_store")) > 0 ? `${f.get("lading_store")} ladeplasser` : null,
      f.get("lading_ovrig") === "Ja" ? "annen tungbillading" : null].filter(Boolean).join(", ") || "ikke registrert";
    info.innerHTML = `<h2>${esc(f.get("navn"))}</h2><table>${rad("Veg", f.get("veg"))}${rad("Fylke", f.get("fylke"))}${
      rad("Oppstillingsplasser vogntog", f.get("plasser_vogntog"))}${rad("Lading tunge", lading)}${
      rad("Ligger ved", f.get("lokalisert_ved"))}${rad("Eier", f.get("eier"))}${rad("NVDB-id", f.get("nvdb_id"))}</table>`;
  } else {
    info.innerHTML = `<h2>Hull på ${esc(f.get("veg"))}</h2><table>${rad("Klasse", klasse(f))}${rad("Fylke", f.get("fylke"))}${
      rad("Lengst til nærmeste plass", timer(f.get("t_til_plass")))}${
      rad("ÅDT lange kjøretøy", f.get("adt_lange") === null ? "mangler" : tall(f.get("adt_lange")))}</table>
      <p class="hint">Tiden gjelder hovedvarianten (grenseovergang = plass).</p>`;
  }
  info.insertAdjacentHTML("beforeend", seStedet(xy));
});

// ---------- sidepanelet kan skjules, så kartet og knappene blir fri ----------
function visPanel(vis) {
  document.body.classList.toggle("skjult", !vis);
  document.getElementById("vis").hidden = vis;
  kart.updateSize();
}
document.getElementById("lukk").addEventListener("click", () => visPanel(false));
document.getElementById("vis").addEventListener("click", () => visPanel(true));
kart.on("pointermove", (ev) => {
  const treff = kart.hasFeatureAtPixel(ev.pixel, { hitTolerance: 6, layerFilter: (l) => l !== vegLag && l !== bakgrunn && l !== tentLag });
  kart.getTargetElement().style.cursor = treff ? "pointer" : "";
});
