// Datos de EJEMPLO para el prototipo de talento compartido. Personas y empresas ficticias.
// TODO: reemplazar por perfiles reales cuando exista el registro de jóvenes (joven.html).
window.TALENTO = (function () {
  "use strict";

  var DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"];
  var DIAS_LARGO = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"];
  var BLOQUES = ["08–10", "10–12", "12–14", "14–16", "16–18", "18–20", "20–22"]; // bloques de 2 horas
  var HORAS_BLOQUE = 2;
  var SEMANAS_MES = 4.33;

  // Celdas "d-b" (día-bloque). dias y bloques son índices de DIAS y BLOQUES.
  function celdas(dias, bloques) {
    var out = [];
    dias.forEach(function (d) { bloques.forEach(function (b) { out.push(d + "-" + b); }); });
    return out;
  }

  // Empresas: las 3 del análisis (demo.html) + otras ficticias que ya participan.
  // peak = bloques del horario crítico que mostró el análisis de cada negocio.
  var EMPRESAS = {
    panaderia: { nombre: "Panadería y Pastelería del Litoral Central", corto: "Panadería", sigla: "PA", color: "#b7791f", peak: [1, 2], necesita: ["whatsapp", "pedidos", "instagram"], demo: true },
    pizzeria: { nombre: "Pizzería del Litoral Central", corto: "Pizzería", sigla: "PZ", color: "#c0392b", peak: [2, 5], necesita: ["whatsapp", "pedidos", "delivery"], demo: true },
    tienda_regalos: { nombre: "Tienda de Regalos y Decoración", corto: "Tienda de Regalos", sigla: "TR", color: "#6b5bd6", peak: [2, 3], necesita: ["catalogo", "instagram", "ecommerce", "diseno"], demo: true },
    cafe: { nombre: "Café Puerto Algarrobo", corto: "Café Puerto", sigla: "CP", color: "#0f7c80" },
    ferreteria: { nombre: "Ferretería El Tabo", corto: "Ferretería", sigla: "FT", color: "#5c6674" },
    ecolitoral: { nombre: "EcoLitoral (startup)", corto: "EcoLitoral", sigla: "EL", color: "#2e7d4f" }
  };

  // skills: [etiqueta visible, tag para cruzar con lo que necesita cada empresa].
  // valorHora: valor hora bruto referencial (SUPUESTO, ajustar). horasMax: horas/semana que la persona quiere trabajar en total.
  var PERFILES = [
    { id: "camila", nombre: "Camila Rojas", edad: 21, comuna: "El Quisco", estudio: "Técnico en Administración (estudia vespertino)",
      bio: "Atiendo rápido por chat y ordeno pedidos. Busco mi primera experiencia formal.",
      skills: [["WhatsApp Business", "whatsapp"], ["Atención al cliente", "whatsapp"], ["Gestión de pedidos", "pedidos"], ["Google Sheets", "planillas"]],
      horasMax: 30, valorHora: 4300, disponible: celdas([0, 1, 2, 3, 4, 5], [0, 1, 2]).concat(celdas([1, 3], [5])) },
    { id: "matias", nombre: "Matías Soto", edad: 23, comuna: "Algarrobo", estudio: "Egresado de Marketing Digital",
      bio: "Manejo redes de pequeños negocios: contenido, campañas y respuestas por DM.",
      skills: [["Instagram", "instagram"], ["Reels", "video"], ["Meta Ads", "ads"], ["Canva", "diseno"]],
      horasMax: 25, valorHora: 4800, disponible: celdas([0, 1, 2, 3, 4], [2, 3, 4, 5]) },
    { id: "valentina", nombre: "Valentina Pérez", edad: 19, comuna: "San Antonio", estudio: "Estudiante de Diseño Gráfico",
      bio: "Armo catálogos y fotos de producto que venden. Me encantan las tiendas de regalos.",
      skills: [["Canva", "diseno"], ["Catálogo de productos", "catalogo"], ["Foto de producto", "diseno"], ["Instagram", "instagram"]],
      horasMax: 20, valorHora: 4200, disponible: celdas([1, 2, 3, 4, 5], [1, 2, 3]) },
    { id: "benjamin", nombre: "Benjamín Torres", edad: 24, comuna: "El Tabo", estudio: "Técnico en Logística",
      bio: "Ordeno stock, publico productos en tiendas online y coordino despachos.",
      skills: [["Google Sheets", "planillas"], ["Control de stock", "stock"], ["Tienda online", "ecommerce"], ["Coordinación de despachos", "delivery"]],
      horasMax: 30, valorHora: 4500, disponible: celdas([0, 1, 2, 3, 4, 5], [2, 3, 4, 5, 6]) },
    { id: "josefa", nombre: "Josefa Muñoz", edad: 22, comuna: "Cartagena", estudio: "Técnico en Comercio",
      bio: "Vendo por chat y hago seguimiento a cada pedido hasta que llega.",
      skills: [["Ventas por chat", "pedidos"], ["WhatsApp Business", "whatsapp"], ["Instagram", "instagram"], ["Seguimiento de despachos", "delivery"]],
      horasMax: 30, valorHora: 4400, disponible: celdas([0, 1, 2, 3, 4], [1, 2]).concat(celdas([0, 1, 2, 3, 4, 5], [5, 6])) },
    { id: "diego", nombre: "Diego Araya", edad: 20, comuna: "Algarrobo", estudio: "Estudiante de Comunicación Audiovisual",
      bio: "Edito videos cortos para que tu negocio aparezca en TikTok y Reels.",
      skills: [["Edición de video", "video"], ["TikTok / Reels", "instagram"], ["Canva", "diseno"], ["Fotografía", "diseno"]],
      horasMax: 16, valorHora: 4600, disponible: celdas([0, 2, 4], [4, 5, 6]).concat(celdas([5], [1, 2, 3, 4])) }
  ];

  // Co-contrataciones de ejemplo ya acordadas por otras empresas (ficticias).
  var RESERVAS_EJEMPLO = [
    { perfil: "camila", empresa: "cafe", celdas: celdas([0, 1, 2, 3, 4], [0]), hasta: "2027-03", estado: "confirmada" },
    { perfil: "matias", empresa: "ecolitoral", celdas: celdas([0, 2, 4], [3]), hasta: "2027-06", estado: "confirmada" },
    { perfil: "benjamin", empresa: "ferreteria", celdas: celdas([5], [2, 3, 4]), hasta: "2027-02", estado: "confirmada" },
    { perfil: "josefa", empresa: "ecolitoral", celdas: celdas([1, 3], [6]), hasta: "2027-04", estado: "propuesta" },
    { perfil: "valentina", empresa: "cafe", celdas: celdas([5], [1]), hasta: "2027-01", estado: "propuesta" }
  ];

  return {
    DIAS: DIAS, DIAS_LARGO: DIAS_LARGO, BLOQUES: BLOQUES, HORAS_BLOQUE: HORAS_BLOQUE, SEMANAS_MES: SEMANAS_MES,
    EMPRESAS: EMPRESAS, PERFILES: PERFILES, RESERVAS_EJEMPLO: RESERVAS_EJEMPLO
  };
})();
