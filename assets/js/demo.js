// Demo web de Impulso Pyme. Datos: assets/js/data.js (exportar_web.py). Simulador: assets/js/sim.js.
(function () {
  "use strict";
  var ALL = window.IMPULSO_DATASETS || (window.IMPULSO_DATA ? { panaderia: window.IMPULSO_DATA } : null);
  var S = window.ImpulsoSim;
  if (!ALL || !S) {
    document.querySelector(".demo-head").insertAdjacentHTML("beforeend",
      '<div class="callout bad">No se pudieron cargar los datos de la demo (assets/js/data.js).</div>');
    return;
  }
  var currentKey = "panaderia";
  var D = ALL[currentKey] || ALL[Object.keys(ALL)[0]];
  var clp = S.clp, fmt = S.fmt;
  var $ = function (id) { return document.getElementById(id); };
  var MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  var C = { blue: "#032a5f", amber: "#00a9f4", slate: "#b9c2cf", ink: "#032a5f", red: "#c0392b", green: "#0b7a4b", sky: "#032a5f", redSoft: "#9aa5b4", greenSoft: "#2251ff", proj: "#2251ff", base: "#9aa5b4" };

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function mesLabel(p) { return MESES[+p.slice(5, 7) - 1] + " " + p.slice(2, 4); }
  function compact(v) {
    var a = Math.abs(v);
    if (a >= 1e6) return "$" + (v / 1e6).toFixed(a >= 1e7 ? 0 : 1).replace(".", ",") + "M";
    if (a >= 1e3) return "$" + Math.round(v / 1e3) + "k";
    return "$" + Math.round(v);
  }
  function niceMax(v) {
    if (v <= 0) return 1;
    var p = Math.pow(10, Math.floor(Math.log10(v))), n = v / p;
    return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : n <= 6 ? 6 : n <= 8 ? 8 : 10) * p;
  }

  /* ---------- Gráfico SVG genérico: barras (agrupadas) + líneas, eje Y izq. y opcional der. ---------- */
  function chart(el, o) {
    // Ancho del viewBox ≈ ancho real del contenedor, para que el texto no se achique en móvil
    var W = Math.max(340, Math.min(o.width || 640, el.clientWidth || o.width || 640)), H = o.height || 280, m = { t: 12, r: o.y2 ? 46 : 12, b: 34, l: 52 };
    var iw = W - m.l - m.r, ih = H - m.t - m.b, n = o.labels.length;
    var left = [], right = [];
    (o.bars || []).forEach(function (s) { left = left.concat(s.values); });
    (o.lines || []).forEach(function (s) { (s.axis === "right" ? right : left).push.apply(s.axis === "right" ? right : left, s.values.filter(function (v) { return v != null; })); });
    var yMax = niceMax(Math.max.apply(null, left)), y2Max = o.y2 ? niceMax(Math.max.apply(null, right.concat([1]))) : 1;
    var band = iw / n, y = function (v) { return m.t + ih - v / yMax * ih; }, y2 = function (v) { return m.t + ih - v / y2Max * ih; };
    var cx = function (i) { return m.l + band * i + band / 2; };
    var g = [], lead = yMax / Math.pow(10, Math.floor(Math.log10(yMax)));
    var nt = (lead === 5 || lead === 2.5) ? 5 : lead === 6 ? 3 : 4; // marcas en valores redondos
    for (var t = 0; t <= nt; t++) {
      var vv = yMax * t / nt, yy = y(vv);
      g.push('<line class="axis" x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + yy + '" y2="' + yy + '"/>');
      g.push('<text x="' + (m.l - 6) + '" y="' + (yy + 4) + '" text-anchor="end">' + o.yFmt(vv) + "</text>");
      if (o.y2) g.push('<text x="' + (W - m.r + 6) + '" y="' + (yy + 4) + '">' + o.y2Fmt(y2Max * t / nt) + "</text>");
    }
    var every = Math.ceil(n / Math.min(o.maxLabels || 12, Math.floor(iw / 50)));
    o.labels.forEach(function (l, i) {
      if (i % every === 0) g.push('<text x="' + cx(i) + '" y="' + (H - m.b + 16) + '" text-anchor="middle">' + esc(l) + "</text>");
    });
    var nb = (o.bars || []).length, bw = band * 0.72 / Math.max(nb, 1);
    (o.bars || []).forEach(function (s, k) {
      s.values.forEach(function (v, i) {
        var x = cx(i) - band * 0.36 + bw * k, col = typeof s.color === "function" ? s.color(i) : s.color;
        g.push('<rect x="' + x.toFixed(1) + '" y="' + y(v).toFixed(1) + '" width="' + (bw - 1.5).toFixed(1) + '" height="' + (m.t + ih - y(v)).toFixed(1) +
          '" rx="2" fill="' + col + '"><title>' + esc(o.labels[i] + " · " + s.name + ": " + (s.fmt || o.yFmt)(v)) + "</title></rect>");
      });
    });
    (o.lines || []).forEach(function (s) {
      var Y = s.axis === "right" ? y2 : y, pts = [];
      s.values.forEach(function (v, i) { if (v != null) pts.push([cx(i), Y(v), v, i]); });
      g.push('<polyline fill="none" stroke="' + s.color + '" stroke-width="' + (s.width || 2.5) + '"' + (s.dash ? ' stroke-dasharray="6 4"' : "") +
        ' points="' + pts.map(function (p) { return p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" ") + '"/>');
      pts.forEach(function (p) {
        g.push('<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="3.5" fill="' + s.color + '"><title>' +
          esc(o.labels[p[3]] + " · " + s.name + ": " + (s.fmt || o.yFmt)(p[2])) + "</title></circle>");
      });
    });
    el.innerHTML = '<svg class="chart" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(o.aria) + '">' + g.join("") + "</svg>";
  }

  /* ---------- Barras horizontales en HTML ---------- */
  function hbars(el, rows) {
    var max = Math.max.apply(null, rows.map(function (r) { return r.value; }));
    el.innerHTML = rows.map(function (r) {
      return '<div style="display:grid;grid-template-columns:minmax(90px,30%) 1fr 4rem;text-align:left;gap:.6rem;align-items:center;margin:.35rem 0;font-size:.9rem">' +
        "<span>" + esc(r.label) + "</span>" +
        '<span style="background:#e8ebf0;height:10px"><span style="display:block;height:100%;width:' + (r.value / max * 100).toFixed(1) + "%;background:" + r.color + '"></span></span>' +
        '<strong style="font-variant-numeric:tabular-nums;text-align:right">' + esc(r.text) + "</strong></div>";
    }).join("");
  }

  function kpi(label, value, delta, cls) {
    return '<div class="kpi"><div class="label">' + label + '</div><div class="value ' + (cls || "") + '">' + value + '</div><div class="delta">' + delta + "</div></div>";
  }
  var SYN = '<span class="tag tag-synth">Sintético</span>';

  /* ========== 0. Selector de Datasets ========== */
  var dsBtns = Array.prototype.slice.call(document.querySelectorAll("[data-dataset]"));
  function renderHeader() {
    var meta = D.meta || { nombre: "Panadería y Pastelería del Litoral Central", rango_texto: "jun 2025 – 13 dic 2026", ventas_csv: "ventas.csv" };
    if ($("demo-title")) $("demo-title").textContent = meta.nombre;
    if ($("demo-meta")) {
      $("demo-meta").innerHTML =
        '<span class="tag tag-real">Ventas reales</span> ' + fmt(D.kpis.boletas_totales, "int") +
        ' boletas (' + esc(meta.rango_texto) + '), dataset adaptado a Chile. ' +
        '<span class="tag tag-synth">Sintético</span> consultas, pedidos y clientes. ' +
        'Los costos y márgenes son supuestos que puedes ajustar en el paso 3.';
    }
    if ($("tag-ventas-csv")) $("tag-ventas-csv").textContent = meta.ventas_csv || "ventas.csv";
  }

  function selectDataset(key, resetMargin) {
    if (!ALL[key]) return;
    currentKey = key;
    D = ALL[key];
    dsBtns.forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-dataset") === key ? "true" : "false");
    });
    if (resetMargin && D.meta && D.meta.margen_default) {
      params.margen = D.meta.margen_default;
      writeControls();
    }
    renderHeader();
    renderCharts();
    // Los enlaces a talento compartido llevan el negocio elegido
    document.querySelectorAll("[data-talento-link]").forEach(function (a) { a.href = "talento.html?empresa=" + encodeURIComponent(key); });
  }

  dsBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      selectDataset(btn.getAttribute("data-dataset"), true);
    });
  });

  /* ========== 1. Diagnóstico ========== */
  function renderDiag() {
    var k = D.kpis;
    $("kpis").innerHTML =
      kpi("Ventas mensuales prom.", clp(k.ventas_mensuales_prom), fmt(k.boletas_totales, "int") + " boletas") +
      kpi("Ticket encargo digital", clp(k.ticket_digital_clp), "vs " + clp(k.ticket_meson_clp) + " en mesón " + SYN) +
      kpi("Consultas sin responder", fmt(k.tasa_sin_respuesta_pct, "pct"), "Mediana de respuesta: " + k.mediana_respuesta_min + " min " + SYN, "bad") +
      kpi("Conversión ≤ 15 min", fmt(k.conversion_rapida_pct, "pct"), "cae a " + fmt(k.conversion_lenta_pct, "pct") + " si tarda más de 4 h " + SYN, "ok");

    var vm = D.ventas_mensuales;
    chart($("ch-mensual"), {
      aria: "Ventas mensuales en pesos; enero y febrero duplican el resto",
      labels: vm.map(function (r) { return mesLabel(r.periodo); }), maxLabels: 10, yFmt: compact,
      bars: [{ name: "Ventas", values: vm.map(function (r) { return r.ventas_clp; }), fmt: clp,
        color: function (i) { var mm = vm[i].periodo.slice(5); return mm === "01" || mm === "02" ? C.amber : C.blue; } }]
    });

    var sh = D.saturacion_horaria.filter(function (r) { return r.boletas_meson_dia > 0 || r.pct_sin_respuesta > 0; });
    chart($("ch-hora"), {
      aria: "Boletas por hora en el mesón y porcentaje de consultas sin respuesta; ambos peaks entre 10 y 13 horas",
      labels: sh.map(function (r) { return r.hora_num + "h"; }), yFmt: function (v) { return Math.round(v); },
      y2: true, y2Fmt: function (v) { return Math.round(v) + "%"; },
      bars: [{ name: "Boletas/día", values: sh.map(function (r) { return r.boletas_meson_dia; }), color: C.slate, fmt: function (v) { return v.toFixed(1); } }],
      lines: [{ name: "% sin respuesta", axis: "right", color: C.red, values: sh.map(function (r) { return r.pct_sin_respuesta; }), fmt: function (v) { return fmt(v, "pct"); } }]
    });

    $("resumen").textContent = D.resumen_estado;
    $("alertas").innerHTML = D.alertas.map(function (a) { return '<div class="callout">' + esc(a) + "</div>"; }).join("");

    hbars($("ch-cat"), D.categorias.map(function (r) { return { label: r.categoria, value: r.participacion_pct, text: fmt(r.participacion_pct, "pct"), color: C.sky }; }));
    hbars($("ch-conv"), D.conversion_por_demora.map(function (r, i, arr) {
      return { label: r.tramo + " (" + fmt(r.consultas, "int") + ")", value: Math.max(r.conversion_pct, 0.5), text: fmt(r.conversion_pct, "pct"), color: i === 0 ? C.green : i === arr.length - 1 ? C.red : C.slate };
    }));
  }

  /* ========== 2. Predicción ========== */
  function renderPred() {
    var P = D.prediccion, hist = D.ventas_mensuales.filter(function (r) { return r.dias_abiertos >= 15; });
    var proj = P.proyeccion, labels = hist.map(function (r) { return r.periodo; });
    proj.forEach(function (r) { if (labels.indexOf(r.periodo) < 0) labels.push(r.periodo); });
    var at = function (rows, key) {
      var mp = {}; rows.forEach(function (r) { mp[r.periodo] = r[key]; });
      return labels.map(function (l) { return l in mp ? mp[l] : null; });
    };
    $("pred-title").textContent = "Pronóstico estacional, próximos " + proj.length + " meses: " + P.tendencia;
    chart($("ch-pred"), {
      aria: "Ventas históricas y pronóstico; con talento joven el pronóstico sube sobre la línea base",
      labels: labels.map(mesLabel), maxLabels: 12, width: 1000, height: 340, yFmt: compact,
      lines: [
        { name: "Histórico", color: C.ink, values: at(hist, "ventas_clp"), fmt: clp },
        { name: "Pronóstico base", color: C.base, dash: true, width: 2, values: at(proj, "ventas_base_clp"), fmt: clp },
        { name: "Con talento joven", color: C.proj, values: at(proj, "ventas_con_mejora_clp"), fmt: clp }
      ]
    });
    $("oportunidades").innerHTML = P.oportunidades.map(function (op) {
      return '<article class="card"><h4>' + esc(op.titulo) + "</h4>" +
        '<p class="small muted">' + esc(op.area) + ' · <span class="tag ' + (op.prioridad === "Alta" ? "tag-high" : "tag-mid") + '">Prioridad ' + esc(op.prioridad) + "</span></p>" +
        '<div class="kpi" style="box-shadow:none;padding:.7rem .9rem;margin-bottom:.8rem"><div class="label">Ventas brutas recuperables / mes</div><div class="value ok">' + clp(op.impacto_mensual_clp) + "</div></div>" +
        '<p class="small">' + esc(op.descripcion) + "</p></article>";
    }).join("");
  }

  /* ========== 3. Simulador ========== */
  var KEY = "impulsoPyme.supuestos.v1";
  function loadParams() {
    try {
      var s = JSON.parse(localStorage.getItem(KEY));
      if (s && typeof s.costo === "number") return Object.assign({}, S.DEFAULTS, s);
    } catch (e) { /* sin localStorage */ }
    return Object.assign({}, S.DEFAULTS);
  }
  var params = loadParams();

  function readControls() {
    params = { temporada: $("in-temporada").value, margen: +$("in-margen").value, costo: +$("in-costo").value, subsidio: $("in-subsidio").checked };
    try { localStorage.setItem(KEY, JSON.stringify(params)); } catch (e) { /* ignorar */ }
  }
  function writeControls() {
    $("in-temporada").value = params.temporada; $("in-margen").value = params.margen;
    $("in-costo").value = params.costo; $("in-subsidio").checked = params.subsidio;
  }

  function renderSim() {
    $("out-margen").textContent = params.margen + "%";
    $("out-costo").textContent = clp(params.costo);
    var r = S.simulate(D.simulador, params), E = r.escenarios;
    $("sim-costos").innerHTML =
      kpi("Costo empresa neto mensual", clp(r.costo_neto_mensual_clp), "costo " + clp(params.costo) + " menos subsidio") +
      kpi("Subsidio Empleo Joven estimado", clp(r.subsidio_estimado_clp), params.subsidio ? "Aplicado (15%, tope $115.000)" : "No aplicado");
    var orden = [["pesimista", "Escenario pesimista"], ["moderado", "Escenario moderado"], ["optimista", "Escenario optimista"]];
    $("escenarios").innerHTML = orden.map(function (o) {
      var e = E[o[0]], pos = e.beneficio_neto_clp > 0;
      return '<article class="card scenario"><h4>' + o[1] + '</h4><div class="kpi" style="box-shadow:none;padding:.7rem .9rem">' +
        '<div class="label">Beneficio neto / mes</div><div class="value ' + (pos ? "ok" : "bad") + '">' + clp(e.beneficio_neto_clp) + "</div>" +
        '<div class="delta">ROI ' + (e.roi_pct > 0 ? "+" : "") + fmt(e.roi_pct, "pct") + "</div></div><ul>" +
        "<li>Margen por nuevas ventas: <strong>" + clp(e.ingreso_adicional_clp) + "</strong></li>" +
        "<li>Recuperación de encargos perdidos: <strong>" + clp(e.ahorro_operativo_clp) + "</strong></li>" +
        "<li>Payback estimado: <strong>" + e.payback_meses.toFixed(1).replace(".", ",") + " meses</strong></li></ul></article>";
    }).join("");
    chart($("ch-sim"), {
      aria: "Costo neto de contratar comparado con el retorno mensual en cada escenario",
      labels: ["Pesimista", "Moderado", "Optimista"], width: 1000, height: 280, yFmt: compact,
      bars: [
        { name: "Costo neto", color: C.redSoft, fmt: clp, values: [0, 0, 0].map(function () { return r.costo_neto_mensual_clp; }) },
        { name: "Retorno", color: C.greenSoft, fmt: clp, values: orden.map(function (o) { return E[o[0]].ingreso_adicional_clp + E[o[0]].ahorro_operativo_clp; }) }
      ]
    });
    var v = $("veredicto");
    v.className = "callout " + (r.viable ? "ok" : "bad");
    v.innerHTML = "<strong>Recomendación financiera:</strong> " + esc(r.recomendacion_financiera);
    lastSim = r;
    renderPerfil();
  }
  var lastSim = null;

  /* ========== 4. Perfil ========== */
  var lastPerfil = null;
  function renderPerfil() {
    var p = S.recommendProfile(D.kpis, params.costo, D.meta);
    lastPerfil = p;
    $("perfil-cargo").textContent = "Perfil recomendado: " + p.cargo;
    $("perfil-just").textContent = p.justificacion_match;
    $("perfil-cond").innerHTML =
      "<li><strong>Modalidad:</strong> " + esc(p.modalidad) + "</li>" +
      "<li><strong>Renta referencial:</strong> " + esc(p.rango_sueldo_clp) + "</li>" +
      "<li><strong>Perfil y zona:</strong> " + esc(p.formacion_sugerida) + "</li>";
    $("perfil-skills").innerHTML = p.habilidades_clave.map(function (s) { return "<li>" + esc(s) + "</li>"; }).join("");
    $("perfil-tareas").innerHTML = p.tareas_impacto_90_dias.map(function (s) { return "<li>" + esc(s) + "</li>"; }).join("");
    $("aviso").textContent = p.aviso_laboral_texto;
  }

  // Mismo formato que _build_export_summary en app.py
  function resumenMd() {
    var k = D.kpis, r = lastSim, m = r.escenarios.moderado, p = lastPerfil;
    return "# RESUMEN EJECUTIVO — IMPULSO PYME\n\n" +
      "> Nota metodológica: Ventas basadas en boletas (`data/ventas.csv`). Métricas de consultas, pedidos, clientes " +
      "y parámetros de margen/sueldo corresponden a datos sintéticos y supuestos configurables de simulación.\n\n" +
      "## 1. Diagnóstico Operativo\n" +
      "- Estado general: " + D.resumen_estado + "\n" +
      "- Ventas mensuales promedio: " + clp(k.ventas_mensuales_prom) + "\n" +
      "- Ticket promedio mesón: " + clp(k.ticket_meson_clp) + " | Ticket encargo digital (Sintético): " + clp(k.ticket_digital_clp) + "\n" +
      "- Consultas digitales sin responder (Sintético): " + k.tasa_sin_respuesta_pct + "%\n" +
      "- Cuello de botella principal: " + D.cuello_botella + "\n\n" +
      "## 2. Evaluación Económica (" + r.modo_temporada + " — Escenario Moderado)\n" +
      "- Supuesto margen bruto aplicado: " + r.margen_supuesto_pct + "%\n" +
      "- Costo mensual neto contratación: " + clp(r.costo_neto_mensual_clp) + "\n" +
      "- Beneficio neto mensual estimado: " + clp(m.beneficio_neto_clp) + "\n" +
      "- ROI estimado: " + m.roi_pct + "% | Payback: " + m.payback_meses + " meses\n" +
      "- Conclusión: " + r.recomendacion_financiera + "\n\n" +
      "## 3. Aviso Laboral Listo para Publicar\n\n" + p.aviso_laboral_texto + "\n";
  }

  /* ========== Pestañas (con teclado) ========== */
  var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
  function select(tab, focus) {
    tabs.forEach(function (t) {
      var on = t === tab;
      t.setAttribute("aria-selected", on); t.tabIndex = on ? 0 : -1;
      $(t.getAttribute("aria-controls")).hidden = !on;
    });
    renderCharts();
    if (focus) tab.focus();
    history.replaceState(null, "", "#" + tab.id.replace("tab-", ""));
  }
  tabs.forEach(function (t, i) {
    t.addEventListener("click", function () { select(t); });
    t.addEventListener("keydown", function (e) {
      var j = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : null;
      if (j === null) return;
      e.preventDefault(); select(tabs[(j + tabs.length) % tabs.length], true);
    });
  });

  /* ========== Eventos ========== */
  ["in-temporada", "in-margen", "in-costo", "in-subsidio"].forEach(function (id) {
    $(id).addEventListener("input", function () { readControls(); renderSim(); });
  });
  $("btn-reset").addEventListener("click", function () { params = Object.assign({}, S.DEFAULTS); writeControls(); readControls(); renderSim(); });
  $("btn-copy").addEventListener("click", function () {
    var txt = $("aviso").textContent, st = $("copy-status");
    (navigator.clipboard ? navigator.clipboard.writeText(txt) : Promise.reject())
      .then(function () { st.textContent = "Aviso copiado al portapapeles."; })
      .catch(function () { st.textContent = "No se pudo copiar. Selecciona el texto y cópialo a mano."; });
  });
  $("btn-md").addEventListener("click", function () {
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([resumenMd()], { type: "text/markdown;charset=utf-8" }));
    a.download = "resumen_y_aviso_impulso_pyme.md";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  });

  function renderCharts() { renderDiag(); renderPred(); renderSim(); }
  var rz;
  window.addEventListener("resize", function () { clearTimeout(rz); rz = setTimeout(renderCharts, 150); });

  /* ========== Inicio ========== */
  writeControls();
  var qDs = new URLSearchParams(location.search).get("dataset");
  selectDataset(qDs && ALL[qDs] ? qDs : currentKey, false);
  var inicial = $("tab-" + location.hash.slice(1));
  if (inicial) select(inicial);
})();
