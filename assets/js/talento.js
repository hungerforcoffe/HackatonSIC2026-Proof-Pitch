// Prototipo de talento joven compartido entre pymes (solo trabajo remoto).
// Datos de ejemplo: assets/js/talento-data.js. Lo que propone cada empresa se guarda en el navegador (localStorage).
(function () {
  "use strict";
  var T = window.TALENTO, S = window.ImpulsoSim, DS = window.IMPULSO_DATASETS || {};
  var $ = function (id) { return document.getElementById(id); };
  var KEY = "impulsoPyme.talento.v1";
  var MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  var COSTO_COMPLETO = (S && S.DEFAULTS && S.DEFAULTS.costo) || 680000; // costo empresa jornada completa del simulador (supuesto)

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function clp(v) { return S ? S.clp(v) : "$" + Math.round(v); }
  function iniciales(n) { return n.split(" ").map(function (p) { return p[0]; }).join("").slice(0, 2); }
  function mesLabel(ym) { return MESES[+ym.slice(5, 7) - 1] + " " + ym.slice(0, 4); }
  function horas(celdas) { return celdas.length * T.HORAS_BLOQUE; }
  function costoMes(h, perfil) { return Math.round(h * T.SEMANAS_MES * perfil.valorHora); }
  function perfilPorId(id) { return T.PERFILES.filter(function (p) { return p.id === id; })[0]; }

  /* ---------- Estado ---------- */
  var params = new URLSearchParams(location.search);
  var empresa = T.EMPRESAS[params.get("empresa")] && T.EMPRESAS[params.get("empresa")].demo ? params.get("empresa") : "panaderia";
  var mias = cargar();          // reservas hechas desde este navegador (por las 3 empresas demo)
  var abierto = null;           // perfil abierto en el detalle
  var borrador = [];            // celdas marcadas y aún no enviadas
  var hasta = null;

  function cargar() {
    try { var s = JSON.parse(localStorage.getItem(KEY)); if (s && Array.isArray(s.reservas)) return s.reservas; } catch (e) { /* sin localStorage */ }
    return [];
  }
  function guardar() { try { localStorage.setItem(KEY, JSON.stringify({ reservas: mias })); } catch (e) { /* ignorar */ } }
  function reservasDe(perfilId) {
    return T.RESERVAS_EJEMPLO.concat(mias).filter(function (r) { return r.perfil === perfilId; });
  }
  function miReserva(perfilId) {
    return mias.filter(function (r) { return r.perfil === perfilId && r.empresa === empresa; })[0];
  }
  // celda -> reserva de OTRA empresa que la ocupa
  function ocupadas(perfilId) {
    var m = {};
    reservasDe(perfilId).forEach(function (r) { if (r.empresa !== empresa) r.celdas.forEach(function (c) { m[c] = r; }); });
    return m;
  }

  /* ---------- Afinidad con el análisis de la empresa ---------- */
  function afinidad(p) {
    var E = T.EMPRESAS[empresa], occ = ocupadas(p.id);
    var tags = {}; p.skills.forEach(function (s) { if (E.necesita.indexOf(s[1]) >= 0) tags[s[1]] = 1; });
    var skills = Object.keys(tags).length; // necesidades distintas que cubre
    var peakLibres = p.disponible.filter(function (c) { return E.peak.indexOf(+c.split("-")[1]) >= 0 && !occ[c]; }).length;
    return { skills: skills, peakLibres: peakLibres, score: skills * 3 + Math.min(peakLibres, 10) };
  }

  /* ---------- Cabecera: empresa actual ---------- */
  function renderEmpresa() {
    var E = T.EMPRESAS[empresa], meta = DS[empresa] && DS[empresa].meta;
    document.querySelectorAll("[data-empresa]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.empresa === empresa ? "true" : "false"); });
    var franja = meta ? meta.franja_peak : T.EMPRESAS[empresa].peak.map(function (b) { return T.BLOQUES[b]; }).join(" y ");
    var tot = mias.filter(function (r) { return r.empresa === empresa; }), h = 0, costo = 0;
    tot.forEach(function (r) { var p = perfilPorId(r.perfil); h += horas(r.celdas); costo += costoMes(horas(r.celdas), p); });
    $("mi-empresa").innerHTML =
      '<div class="kpi"><div class="label">Tu horario crítico según el análisis</div><div class="value" style="font-size:1.25rem">' + esc(franja) +
      '</div><div class="delta">Los bloques peak se marcan en <strong style="color:#b45309">ámbar</strong> en cada horario.</div></div>' +
      '<div class="kpi"><div class="label">Horas que estás contratando</div><div class="value">' + h + ' h/sem</div><div class="delta">' +
      tot.length + (tot.length === 1 ? " persona joven" : " personas jóvenes") + '</div></div>' +
      '<div class="kpi"><div class="label">Tu costo mensual estimado</div><div class="value ok">' + clp(costo) + '</div><div class="delta">vs ' +
      clp(COSTO_COMPLETO) + ' de una jornada completa (simulador)</div></div>';
    $("link-analisis").href = "demo.html?dataset=" + encodeURIComponent(empresa);
    $("link-analisis").textContent = E.emoji + " Ver análisis";
    $("link-analisis").title = "Ver análisis de " + E.corto;
  }

  /* ---------- Jornadas abiertas de otras empresas ---------- */
  function renderOfertas() {
    var cards = [];
    T.PERFILES.forEach(function (p) {
      var rs = reservasDe(p.id).filter(function (r) { return r.empresa !== empresa; });
      if (!rs.length) return;
      var usadas = reservasDe(p.id).reduce(function (a, r) { return a + horas(r.celdas); }, 0), quedan = Math.max(p.horasMax - usadas, 0);
      rs.forEach(function (r) {
        var E = T.EMPRESAS[r.empresa];
        cards.push('<article class="card offer"><div class="who"><span class="dot" style="background:' + E.color + '"></span>' + esc(E.emoji + " " + E.nombre) + "</div>" +
          '<p class="small" style="margin:0">' + (r.estado === "confirmada" ? "Contrató" : "Propone contratar") + " a <strong>" + esc(p.nombre) + "</strong> " +
          horas(r.celdas) + " h/sem hasta <strong>" + mesLabel(r.hasta) + "</strong>.</p>" +
          '<p class="small muted" style="margin:0">' + (quedan > 0 ? "Quedan <strong>" + quedan + " h/sem</strong> para completar su jornada de " + p.horasMax + " h." : "Su jornada ya está completa.") + "</p>" +
          '<div><button class="btn btn-ghost btn-sm" type="button" data-abrir="' + p.id + '"' + (quedan > 0 || miReserva(p.id) ? "" : " disabled") + ">Sumarme a esta contratación</button></div></article>");
      });
    });
    $("ofertas").innerHTML = cards.join("") || '<p class="muted">Todavía no hay contrataciones abiertas de otras empresas.</p>';
  }

  /* ---------- Perfiles ---------- */
  function barra(p) {
    var rs = reservasDe(p.id), partes = [];
    rs.forEach(function (r) {
      var E = T.EMPRESAS[r.empresa], w = horas(r.celdas) / p.horasMax * 100;
      partes.push('<span style="width:' + w.toFixed(1) + "%;background:" + (r.empresa === empresa ? "var(--c-primary)" : E.color) + (r.estado === "propuesta" ? ";opacity:.55" : "") +
        '" title="' + esc(E.corto + ": " + horas(r.celdas) + " h/sem") + '"></span>');
    });
    var usadas = rs.reduce(function (a, r) { return a + horas(r.celdas); }, 0);
    return '<div class="coverage" role="img" aria-label="' + usadas + " de " + p.horasMax + ' horas semanales comprometidas">' + partes.join("") + "</div>" +
      '<div class="coverage-legend"><span>' + usadas + " / " + p.horasMax + " h/sem comprometidas</span><span>" + rs.length + (rs.length === 1 ? " empresa" : " empresas") + "</span></div>";
  }

  function renderPerfiles() {
    var E = T.EMPRESAS[empresa];
    var orden = T.PERFILES.map(function (p) { return { p: p, a: afinidad(p) }; }).sort(function (x, y) { return y.a.score - x.a.score; });
    $("perfiles").innerHTML = orden.map(function (o, i) {
      var p = o.p, a = o.a;
      var rec = i < 2 && a.skills > 0 ? '<span class="badge-rec">★ Recomendado para tu ' + esc(E.corto.toLowerCase()) + "</span>" : "";
      return '<article class="card profile-card' + (abierto === p.id ? " selected" : "") + '">' + rec +
        '<div class="profile-top"><div class="avatar" aria-hidden="true">' + iniciales(p.nombre) + "</div><div><h3>" + esc(p.nombre) + ", " + p.edad +
        '</h3><div class="small muted">' + esc(p.comuna) + " · 100% remoto</div></div></div>" +
        '<p class="small" style="margin:0">' + esc(p.estudio) + '</p><p class="small muted" style="margin:0">' + esc(p.bio) + "</p>" +
        '<div class="chips">' + p.skills.map(function (s) { return '<span class="chip' + (E.necesita.indexOf(s[1]) >= 0 ? " match" : "") + '">' + esc(s[0]) + "</span>"; }).join("") + "</div>" +
        barra(p) +
        '<div class="small muted">' + a.peakLibres * T.HORAS_BLOQUE + " h libres en tu horario peak · " + clp(p.valorHora) + "/hora</div>" +
        '<button class="btn ' + (miReserva(p.id) ? "btn-primary" : "btn-ghost") + ' btn-sm" type="button" data-abrir="' + p.id + '">' +
        (miReserva(p.id) ? "Ver mi propuesta" : "Ver horario y compartir") + "</button></article>";
    }).join("");
  }

  /* ---------- Detalle: horario semanal ---------- */
  function abrir(id, scroll) {
    var p = perfilPorId(id);
    if (!p) return;
    abierto = id;
    var mine = miReserva(id);
    borrador = mine ? mine.celdas.slice() : [];
    hasta = mine ? mine.hasta : opcionesHasta()[2].v;
    $("detalle").hidden = false;
    renderPerfiles();
    renderDetalle();
    if (scroll) $("detalle").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function opcionesHasta() {
    var d = new Date(), out = [];
    for (var i = 1; i <= 6; i++) {
      var m = new Date(d.getFullYear(), d.getMonth() + i, 1);
      var v = m.getFullYear() + "-" + String(m.getMonth() + 1).padStart(2, "0");
      out.push({ v: v, t: mesLabel(v) + " (" + i + (i === 1 ? " mes)" : " meses)") });
    }
    return out;
  }

  function renderDetalle() {
    var p = perfilPorId(abierto), E = T.EMPRESAS[empresa], occ = ocupadas(p.id), mine = miReserva(p.id);
    var otrasH = reservasDe(p.id).filter(function (r) { return r.empresa !== empresa; }).reduce(function (a, r) { return a + horas(r.celdas); }, 0);
    var miasH = horas(borrador), quedan = p.horasMax - otrasH - miasH;

    $("det-titulo").textContent = "Horario semanal de " + p.nombre;
    $("det-sub").textContent = "Disponible " + p.horasMax + " h/sem · " + clp(p.valorHora) + "/hora bruto (supuesto) · trabajo remoto";

    var h = '<table class="sched"><thead><tr><th scope="col"><span class="sr-only">Bloque</span></th>' +
      T.DIAS.map(function (d) { return '<th scope="col">' + d + "</th>"; }).join("") + "</tr></thead><tbody>";
    T.BLOQUES.forEach(function (b, bi) {
      h += '<tr><th scope="row">' + b + "</th>";
      T.DIAS.forEach(function (d, di) {
        var c = di + "-" + bi, lab = T.DIAS_LARGO[di] + " " + b + ": ", peak = E.peak.indexOf(bi) >= 0;
        if (p.disponible.indexOf(c) < 0) {
          h += '<td><button class="slot off" type="button" disabled aria-label="' + lab + 'no disponible">·</button></td>';
        } else if (occ[c]) {
          var O = T.EMPRESAS[occ[c].empresa];
          h += '<td><button class="slot taken" type="button" disabled style="background:' + O.color + (occ[c].estado === "propuesta" ? ";opacity:.6" : "") +
            '" aria-label="' + lab + "tomado por " + esc(O.corto) + '" title="' + esc(O.nombre) + '">' + esc(O.emoji) + "</button></td>";
        } else {
          var sel = borrador.indexOf(c) >= 0;
          h += '<td><button class="slot ' + (sel ? "mine" : "free" + (peak ? " peak" : "")) + '" type="button" data-celda="' + c + '" aria-pressed="' + sel +
            '" aria-label="' + lab + (sel ? "seleccionado por ti" : "libre" + (peak ? ", en tu horario peak" : "")) + '">' + (sel ? "Tú" : peak ? "peak" : "") + "</button></td>";
        }
      });
      h += "</tr>";
    });
    $("det-horario").innerHTML = h + "</tbody></table>";

    // Empresas que comparten a esta persona
    var lista = reservasDe(p.id).filter(function (r) { return r.empresa !== empresa; }).map(function (r) {
      var O = T.EMPRESAS[r.empresa];
      return '<li><span class="dot" style="background:' + O.color + '"></span><span>' + esc(O.emoji + " " + O.corto) + '<br><span class="small muted">' +
        (r.estado === "confirmada" ? "confirmada" : "propuesta") + " · hasta " + mesLabel(r.hasta) + '</span></span><span class="h">' + horas(r.celdas) + " h · " + clp(costoMes(horas(r.celdas), p)) + "</span></li>";
    });
    lista.push('<li><span class="dot" style="background:var(--c-primary)"></span><span><strong>' + esc(E.emoji + " Tú (" + E.corto + ")") + '</strong><br><span class="small muted">' +
      (mine ? "propuesta enviada" : "sin enviar") + '</span></span><span class="h">' + miasH + " h · " + clp(costoMes(miasH, p)) + "</span></li>");
    var totalH = otrasH + miasH;
    $("det-empresas").innerHTML = lista.join("");
    $("det-total").innerHTML = "Sueldo total de " + esc(p.nombre.split(" ")[0]) + ": <strong>" + clp(costoMes(totalH, p)) + "/mes</strong> por " + totalH + " h/sem, pagado entre " +
      (lista.length) + (lista.length === 1 ? " empresa" : " empresas") + ". " + (quedan > 0 ? "Quedan " + quedan + " h/sem para otras pymes." : "Jornada completa cubierta. 🎉");

    $("det-mias").textContent = miasH + " h/sem";
    $("det-costo").textContent = clp(costoMes(miasH, p));
    $("det-ahorro").textContent = miasH ? "Pagas " + Math.round(costoMes(miasH, p) / COSTO_COMPLETO * 100) + "% de lo que costaría una jornada completa." : "Marca bloques libres en el horario.";
    $("det-hasta").innerHTML = opcionesHasta().map(function (o) { return '<option value="' + o.v + '"' + (o.v === hasta ? " selected" : "") + ">" + o.t + "</option>"; }).join("");
    $("btn-proponer").disabled = !miasH;
    $("btn-proponer").textContent = mine ? "Actualizar mi propuesta" : "Proponer co-contratación";
    $("btn-retirar").hidden = !mine;
  }

  /* ---------- Acciones ---------- */
  var toastT;
  function toast(msg) {
    var t = $("toast"); t.textContent = msg; t.hidden = false;
    clearTimeout(toastT); toastT = setTimeout(function () { t.hidden = true; }, 3500);
  }

  function toggleCelda(c) {
    var p = perfilPorId(abierto), i = borrador.indexOf(c);
    if (i >= 0) { borrador.splice(i, 1); }
    else {
      var otrasH = reservasDe(p.id).filter(function (r) { return r.empresa !== empresa; }).reduce(function (a, r) { return a + horas(r.celdas); }, 0);
      if (otrasH + horas(borrador) + T.HORAS_BLOQUE > p.horasMax) { toast(p.nombre.split(" ")[0] + " solo quiere trabajar " + p.horasMax + " h/sem en total."); return; }
      borrador.push(c);
    }
    renderDetalle();
  }

  function sugerir() {
    var p = perfilPorId(abierto), E = T.EMPRESAS[empresa], occ = ocupadas(p.id);
    var otrasH = reservasDe(p.id).filter(function (r) { return r.empresa !== empresa; }).reduce(function (a, r) { return a + horas(r.celdas); }, 0);
    var cupo = Math.min(10, p.horasMax - otrasH); // sugerencia: hasta 10 h/sem en el peak
    borrador = [];
    p.disponible.filter(function (c) { return E.peak.indexOf(+c.split("-")[1]) >= 0 && !occ[c]; }).forEach(function (c) {
      if (horas(borrador) + T.HORAS_BLOQUE <= cupo) borrador.push(c);
    });
    if (!borrador.length) toast("No quedan bloques libres en tu horario peak. Prueba con otro perfil.");
    renderDetalle();
  }

  function proponer() {
    if (!borrador.length) return;
    hasta = $("det-hasta").value;
    mias = mias.filter(function (r) { return !(r.perfil === abierto && r.empresa === empresa); });
    mias.push({ perfil: abierto, empresa: empresa, celdas: borrador.slice(), hasta: hasta, estado: "propuesta" });
    guardar();
    toast("Propuesta enviada: " + horas(borrador) + " h/sem hasta " + mesLabel(hasta) + ". Otras pymes ya pueden verla y sumarse.");
    renderTodo();
  }

  function retirar() {
    mias = mias.filter(function (r) { return !(r.perfil === abierto && r.empresa === empresa); });
    borrador = [];
    guardar();
    toast("Retiraste tu propuesta.");
    renderTodo();
  }

  function renderTodo() {
    renderEmpresa();
    renderOfertas();
    renderPerfiles();
    if (abierto) renderDetalle();
  }

  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-abrir],[data-celda],[data-empresa]");
    if (!t) return;
    if (t.dataset.abrir) abrir(t.dataset.abrir, true);
    else if (t.dataset.celda) toggleCelda(t.dataset.celda);
    else if (t.dataset.empresa) {
      empresa = t.dataset.empresa;
      history.replaceState(null, "", "?empresa=" + empresa);
      if (abierto) { var m = miReserva(abierto); borrador = m ? m.celdas.slice() : []; }
      renderTodo();
    }
  });
  $("det-hasta").addEventListener("change", function () { hasta = this.value; });
  $("btn-sugerir").addEventListener("click", sugerir);
  $("btn-proponer").addEventListener("click", proponer);
  $("btn-retirar").addEventListener("click", retirar);
  $("btn-cerrar").addEventListener("click", function () { abierto = null; $("detalle").hidden = true; renderPerfiles(); });
  $("btn-reiniciar").addEventListener("click", function () {
    mias = []; borrador = []; guardar(); toast("Se borraron las propuestas guardadas en este navegador."); renderTodo();
  });

  renderTodo();
  if (perfilPorId(params.get("perfil"))) abrir(params.get("perfil"), false);
})();
