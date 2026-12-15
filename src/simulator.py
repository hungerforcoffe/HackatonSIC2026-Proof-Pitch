"""Modelo económico y simulador de contratación juvenil — Impulso Pyme.

Responde tres preguntas para una pyme que evalúa contratar a una persona joven:

1. ¿Cuánta venta adicional necesita al mes para que el sueldo se pague solo?
2. ¿En cuántos meses recupera lo invertido?
3. ¿Qué tan probable es que le resulte, y qué pasa si le va mal?

El módulo es de funciones puras: no importa Streamlit ni lee archivos. Recibe los
DataFrame ya cargados por ``data_manager`` y devuelve diccionarios serializables.

Todos los parámetros legales están en ``PARAMETROS`` con su fuente comentada.
Las cifras son de diciembre de 2026. Queda una marcada VERIFICAR: si la
bonificación del Programa Aprendices se prorratea por jornada parcial.

Autor: Integrante 3 (modelo económico y simulador).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

# =====================================================================
# PARÁMETROS LEGALES Y DE NEGOCIO
# Cada valor lleva su fuente. El equipo técnico revisa exactamente esto.
# =====================================================================

PARAMETROS: dict[str, Any] = {
    # --- Remuneración mínima ---
    # Ingreso Mínimo Mensual: $553.553 desde el 1-may-2026.
    # Ley 21.830; Dictamen DT 307/28 del 22-jun-2026.
    "imm": 553_553,
    # Jornada ordinaria máxima: 42 h desde el 26-abr-2026 (Ley 21.561, "40 horas").
    # Baja a 40 h en abril de 2028: es el divisor del cálculo proporcional.
    "jornada_ordinaria_h": 42,
    # UMBRAL DEL MÍNIMO PROPORCIONAL: 30 horas semanales.
    # Art. 44 del Código del Trabajo y Dictamen DT 827/48 del 30-dic-2025,
    # ratificado por el Dictamen 307/28 del 22-jun-2026.
    #   - Hasta 30 h: mínimo proporcional a las horas pactadas.
    #   - Sobre 30 h y bajo la jornada máxima: MÍNIMO COMPLETO, sin prorrateo.
    # Por eso el mínimo legal NO es lineal: hay un salto justo pasadas las 30 h.
    "tope_proporcional_h": 30,
    # Distinto del anterior: Art. 40 bis define el CONTRATO de jornada parcial
    # como el que no supera 2/3 de la ordinaria (28 h con jornada de 42 h).
    # Entre 29 y 30 h hay una zona gris: se paga proporcional pero el contrato
    # ya no es de jornada parcial. El modelo la reporta y no la recomienda.
    "tope_jornada_parcial_h": 28,
    "imm_proporcional": True,

    # --- Cargas de cargo del EMPLEADOR (se suman por sobre el bruto) ---
    # Ojo: AFP (~11 %) y salud (7 %) se DESCUENTAN del bruto del trabajador,
    # no las paga el empleador por encima. Error frecuente.
    "afc_indefinido": 0.024,          # Seguro de cesantía, contrato indefinido
    "afc_plazo_fijo": 0.030,          # Seguro de cesantía, contrato a plazo fijo
    "aporte_previsional": 0.035,      # Ley 21.735, 3,5 % desde ago-2026 (gradual a 8,5 % en 2033)
    "sis": 0.015,                     # Seguro de invalidez y sobrevivencia
    "mutual_sanna": 0.0093,           # Ley 16.744 (0,90 %) + SANNA Ley 21.063 (0,03 %)

    # --- Provisiones (no son caja del mes, pero son costo real) ---
    "prov_feriado": 0.058,            # 15 días hábiles al año
    "prov_indemnizacion": 0.083,      # 1 mes por año; NO aplica a plazo fijo

    # --- Costos no remuneracionales ---
    "colacion_movilizacion_completa": 80_000,
    "colacion_movilizacion_parcial": 40_000,
    "costo_inicial_reclutamiento": 250_000,   # Aviso, selección y capacitación inicial

    # --- Apoyos públicos a la contratación de jóvenes ---
    "subsidios": {
        "aprendices": {
            # Programa Aprendices (SENCE), instructivos 2019/2021/2023 y
            # Ficha de diseño 2026. 50 % de un IMM por mes de formación,
            # de 3 a 12 meses, para menores de 25 años.
            #
            # REGLA CLAVE: el contrato NO puede pactar una remuneración mensual
            # inferior a un IMM COMPLETO, aunque la jornada sea menor a la
            # ordinaria. La bonificación tampoco se prorratea por horas: solo
            # se prorratea por días efectivamente trabajados.
            # Consecuencia: Aprendices es incompatible con pagar el mínimo
            # proporcional de una jornada parcial.
            "monto_mensual": int(0.50 * 553_553),
            "bono_capacitacion": 400_000,
            "edad_max": 25,
            "meses_min": 3,
            "meses_max": 12,
            "piso_remuneracion_imm": 1.0,
            "prorratea_por_horas": False,
        },
        "sue": {
            # Subsidio Unificado al Empleo, Ley 21.808, vigente desde 1-oct-2026.
            # Reemplaza al Subsidio al Empleo Joven, Bono Trabajo Mujer y SPTJ.
            "monto_mensual": 132_250,
            "edad_max": 24,
            "tope_renta_imm": 2.25,
            "meses_min": 1,
            "meses_max": 24,
        },
    },

    # --- Boleta de honorarios (modalidad SII, sin contrato de trabajo) ---
    "honorarios": {
        # Retención del SII: 15,25 % en 2026 (Ley 21.133).
        # Calendario: 14,5 % 2025 · 15,25 % 2026 · 16 % 2027 · 17 % 2028.
        "retencion": 0.1525,
        # Multa máxima por simular un contrato: 60 UTM, más cotizaciones
        # retroactivas, si la DT recalifica por primacía de la realidad.
        "multa_utm_max": 60,
        "utm": 72_000,   # VERIFICAR el valor de la UTM de diciembre de 2026
    },

    # --- Supuestos del mecanismo de eficiencia (ahorro, no venta) ---
    "eficiencia": {
        # Merma de una panadería artesanal: 3 % a 8 % del valor vendido.
        # SUPUESTO: no hay datos de producción, solo de venta.
        "merma_pct": 0.05,
        "reduccion_merma_pct": 0.30,
        # Valor de una hora del dueño liberada de tareas administrativas.
        "valor_hora_dueno": 8_000,
        "horas_liberadas_semana": 8,
        "semanas_mes": 4.33,
    },

    # Descuentos previsionales del trabajador dependiente (AFP + comisión + salud).
    # Salen DEL bruto, no son costo del empleador. Sirven para estimar el líquido.
    "descuentos_trabajador": 0.184,

    # --- Supuestos de negocio (parametrizables desde la interfaz) ---
    # Margen de contribución: (precio - costo variable) / precio.
    # Panadería artesanal: rango habitual 0,55-0,65. Es el parámetro más sensible.
    "margen_contribucion": 0.60,
    # Productividad por mes de antigüedad: nadie rinde 100 % el primer día.
    "rampa_productividad": {1: 0.40, 2: 0.70},   # mes 3 en adelante: 1.00
    # Qué fracción de la demanda detectada alcanza a capturar una persona.
    "tasa_captura": {"pesimista": 0.40, "moderado": 0.60, "optimista": 0.80},
    # Error del modelo de pronóstico de prediction.py (Random Forest), medido en
    # results/model_comparison.csv: MAE $226.865, RMSE $363.262, R2 0,335.
    # Es un 43,3 % menos error que el baseline estacional (MAE $400.129).
    # Alimenta el Monte Carlo como desviación de la demanda proyectada.
    "error_pronostico_wape": 0.2449,
    # Cobertura mínima del punto de equilibrio para considerar viable una
    # jornada. Cubrirlo justo no basta: la rampa y el error del pronóstico se
    # comen el margen, y "viable" terminaba contradiciendo al Monte Carlo.
    "cobertura_minima": 1.30,
    # Umbrales de la regla de decisión sobre P(rentable).
    "umbral_recomendar": 0.70,
    "umbral_parcial": 0.45,
}

MESES_ES = {
    1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio",
    7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre", 11: "noviembre",
    12: "diciembre",
}


# =====================================================================
# UTILIDADES
# =====================================================================

# Rubros disponibles en el repositorio y el sufijo de sus archivos.
# main reorganizó los datos en data/<rubro>/, así que la ruta ya no es fija.
RUBROS: dict[str, str] = {
    "panaderia": "",
    "pizzeria": "_pizzeria",
    "tienda_regalos": "_regalos",
}


def carpeta_datos(raiz: Any, rubro: str = "panaderia") -> Any:
    """Dónde están los CSV de un rubro. Solo resuelve la ruta, no lee nada.

    Prueba las ubicaciones que ha tenido el repositorio, de la más nueva a la
    más vieja, para que el módulo siga corriendo aunque la estructura cambie:
      1. data/<rubro>/   estructura actual, con los tres rubros
      2. data/           estructura anterior, un solo rubro
      3. la raíz         como quedaron los archivos al generarlos
    """
    from pathlib import Path as _Path

    raiz = _Path(raiz)
    sufijo = RUBROS.get(rubro, "")
    for candidata in (raiz / "data" / rubro, raiz / "data", raiz):
        if (candidata / f"ventas{sufijo}.csv").exists():
            return candidata
    raise FileNotFoundError(
        f"No encontré ventas{sufijo}.csv para el rubro '{rubro}'. "
        f"Busqué en: {raiz/'data'/rubro}, {raiz/'data'}, {raiz}"
    )


def cargar_rubro(raiz: Any, rubro: str = "panaderia") -> dict[str, Any]:
    """Carga los cuatro CSV de un rubro. Para la autoprueba y las pruebas.

    Nunca carga ventas_futuro.csv: existe solo para medir el error del
    pronóstico fuera de la aplicación.
    """
    carpeta = carpeta_datos(raiz, rubro)
    sufijo = RUBROS.get(rubro, "")
    return {
        nombre: pd.read_csv(carpeta / f"{nombre}{sufijo}.csv")
        for nombre in ("ventas", "consultas", "pedidos", "clientes")
    }


def clp(valor: float) -> str:
    """Formatea un monto en pesos chilenos: 1234567 -> '$1.234.567'."""
    signo = "-" if valor < 0 else ""
    return f"{signo}${abs(int(round(valor))):,}".replace(",", ".")


def _a_bool(serie: pd.Series) -> pd.Series:
    """Convierte columnas 'True'/'False' (texto o bool) a booleano."""
    return serie.astype(str).str.strip().str.lower().eq("true")


def _productividad(mes: int) -> float:
    """Fracción de rendimiento en el mes N de antigüedad (1 = primer mes)."""
    return PARAMETROS["rampa_productividad"].get(mes, 1.0)


# =====================================================================
# 1. COSTO DE LA CONTRATACIÓN
# =====================================================================

def sueldo_minimo_legal(jornada_h: float) -> int:
    """Bruto mínimo legal para una jornada dada. NO es lineal.

    Regla de la Dirección del Trabajo (Art. 44 CdT; Dictamen 827/48):

        hasta 30 h  ->  IMM x horas semanales / jornada ordinaria (42)
        sobre 30 h  ->  IMM completo, sin prorrateo

    El salto en las 30 horas es la decisión económica más importante del
    modelo: pasar de 30 a 31 horas encarece el sueldo casi un 40 % a cambio
    de una hora más. Por eso las jornadas sensatas son 30 h o la completa,
    y nada intermedio.

    Si ``imm_proporcional`` es False, devuelve el IMM completo siempre, que
    es el escenario conservador.
    """
    imm = PARAMETROS["imm"]
    if not PARAMETROS["imm_proporcional"]:
        return imm

    ordinaria = PARAMETROS["jornada_ordinaria_h"]
    jornada_h = min(max(float(jornada_h), 1.0), ordinaria)
    if jornada_h > PARAMETROS["tope_proporcional_h"]:
        return imm
    return int(round(imm * jornada_h / ordinaria))


def regimen_jornada(jornada_h: float) -> dict[str, Any]:
    """Qué régimen aplica a una jornada y si cae en la zona gris.

    Entre 29 y 30 h el sueldo se paga proporcional (Dictamen 827/48) pero el
    contrato ya no califica como jornada parcial (Art. 40 bis, 2/3 de 42 h).
    Conviene avisarlo en vez de recomendar esas horas.
    """
    jornada_h = float(jornada_h)
    proporcional = jornada_h <= PARAMETROS["tope_proporcional_h"]
    parcial = jornada_h <= PARAMETROS["tope_jornada_parcial_h"]
    gris = proporcional and not parcial

    if gris:
        etiqueta = "zona gris"
        nota = (
            f"Con {jornada_h:.0f} h el sueldo se paga proporcional, pero el contrato "
            f"supera los 2/3 de la jornada ordinaria y ya no es jornada parcial. "
            f"Conviene pactar {PARAMETROS['tope_jornada_parcial_h']:.0f} h o la jornada completa."
        )
    elif proporcional:
        etiqueta = "jornada parcial"
        nota = "Contrato de jornada parcial con mínimo proporcional."
    else:
        etiqueta = "jornada completa"
        nota = (
            f"Sobre {PARAMETROS['tope_proporcional_h']:.0f} h corresponde el mínimo "
            f"completo ({clp(PARAMETROS['imm'])}), aunque no se llegue a la jornada máxima."
        )

    return {
        "jornada_h": jornada_h,
        "regimen": etiqueta,
        "minimo_proporcional": proporcional,
        "es_jornada_parcial": parcial,
        "zona_gris": gris,
        "sueldo_minimo": sueldo_minimo_legal(jornada_h),
        "nota": nota,
    }


def costo_empresa(
    sueldo_bruto: float,
    tipo_contrato: str = "plazo_fijo",
    jornada_h: float = 30.0,
) -> dict[str, Any]:
    """Costo mensual real para la pyme, desglosado.

    ``tipo_contrato``: 'plazo_fijo' o 'indefinido'. El plazo fijo paga más AFC
    (3,0 % vs 2,4 %) pero no provisiona indemnización por años de servicio,
    lo que lo hace más barato en contratos de temporada.
    """
    p = PARAMETROS
    es_plazo_fijo = tipo_contrato == "plazo_fijo"

    afc = p["afc_plazo_fijo"] if es_plazo_fijo else p["afc_indefinido"]
    tasa_cargas = afc + p["aporte_previsional"] + p["sis"] + p["mutual_sanna"]

    tasa_prov = p["prov_feriado"]
    if not es_plazo_fijo:
        tasa_prov += p["prov_indemnizacion"]

    es_parcial = jornada_h <= p["tope_proporcional_h"]
    asignaciones = (
        p["colacion_movilizacion_parcial"] if es_parcial
        else p["colacion_movilizacion_completa"]
    )

    cargas = sueldo_bruto * tasa_cargas
    provisiones = sueldo_bruto * tasa_prov
    total = sueldo_bruto + cargas + provisiones + asignaciones

    return {
        "sueldo_bruto": round(sueldo_bruto),
        "cargas_legales": round(cargas),
        "tasa_cargas_pct": round(tasa_cargas * 100, 2),
        "provisiones": round(provisiones),
        "tasa_provisiones_pct": round(tasa_prov * 100, 2),
        "asignaciones": asignaciones,
        "costo_empresa_mensual": round(total),
        "factor_sobre_bruto": round(total / max(sueldo_bruto, 1), 3),
        "tipo_contrato": tipo_contrato,
        "jornada_h": jornada_h,
        "es_jornada_parcial": es_parcial,
    }


def elegir_subsidio(
    edad: int = 21,
    jornada_h: float = 30.0,
    duracion_meses: int = 3,
    sueldo_bruto: float | None = None,
) -> dict[str, Any]:
    """Elige el apoyo público que más conviene entre Aprendices y SUE.

    Se asumen excluyentes entre sí (lo más probable) y se toma el mayor.
    Devuelve monto mensual, nombre y el motivo por el que se descartó el otro.
    """
    p = PARAMETROS
    imm = p["imm"]
    candidatos: list[dict[str, Any]] = []
    descartes: list[str] = []

    apr = p["subsidios"]["aprendices"]
    piso_apr = apr["piso_remuneracion_imm"] * imm
    cumple_edad_apr = edad < apr["edad_max"]
    cumple_meses_apr = duracion_meses >= apr["meses_min"]
    # El contrato de aprendizaje exige pagar al menos un IMM completo
    cumple_piso_apr = (sueldo_bruto or 0) >= piso_apr

    if cumple_edad_apr and cumple_meses_apr and cumple_piso_apr:
        candidatos.append({
            "nombre": "Programa Aprendices (SENCE)",
            "monto_mensual": apr["monto_mensual"],
            "bono_unico": apr["bono_capacitacion"],
            "meses_max": apr["meses_max"],
            "nota": (
                "Requiere contrato de aprendizaje, remuneración de al menos un IMM "
                f"({clp(piso_apr)}) y cupo disponible (1.100 a nivel nacional en 2026)."
            ),
        })
    elif cumple_edad_apr and cumple_meses_apr and not cumple_piso_apr:
        descartes.append(
            f"Aprendices: el contrato de aprendizaje exige pagar al menos un IMM completo "
            f"({clp(piso_apr)}); el sueldo propuesto es {clp(sueldo_bruto or 0)}. "
            f"Subiendo el sueldo al piso se desbloquean {clp(apr['monto_mensual'])}/mes."
        )
    else:
        descartes.append(
            f"Aprendices: exige menos de {apr['edad_max']} años y al menos {apr['meses_min']} meses de contrato."
        )

    sue = p["subsidios"]["sue"]
    tope_renta = sue["tope_renta_imm"] * imm
    if edad <= sue["edad_max"] and (sueldo_bruto or 0) <= tope_renta:
        candidatos.append({
            "nombre": "Subsidio Unificado al Empleo (SUE)",
            "monto_mensual": sue["monto_mensual"],
            "bono_unico": 0,
            "meses_max": sue["meses_max"],
            "nota": "Exige estar al día en cotizaciones y ser contribuyente de Primera Categoría.",
        })
    else:
        descartes.append(
            f"SUE: exige hasta {sue['edad_max']} años y renta bruta bajo {clp(tope_renta)}."
        )

    if not candidatos:
        return {
            "nombre": "Sin apoyo público aplicable",
            "monto_mensual": 0,
            "bono_unico": 0,
            "descartados": descartes,
        }

    mejor = max(candidatos, key=lambda c: c["monto_mensual"])
    mejor["descartados"] = descartes + [
        f"{c['nombre']}: aplica, pero aporta menos ({clp(c['monto_mensual'])}/mes)."
        for c in candidatos if c is not mejor
    ]
    return mejor


# =====================================================================
# 2. BENEFICIO: DEMANDA RECUPERABLE
# =====================================================================

def demanda_recuperable(datasets: dict[str, Any]) -> dict[str, Any]:
    """Estima la venta mensual que hoy se pierde y que una persona podría recuperar.

    Dos fuentes, ambas medidas sobre los datos sintéticos de consultas:

      A. Consultas que nadie respondió. Convierten en 0 %. Si se responden,
         convierten a la tasa histórica observada.
      B. Consultas respondidas con demora. Convierten peor que las rápidas.
         La diferencia entre la conversión del tramo y la del tramo rápido
         es venta recuperable sin recibir una sola consulta más.

    Las tasas de conversión salen de los propios datos, no están fijadas a mano.
    Son datos sintéticos: se tratan como escenario, no como efecto causal probado.
    """
    consultas = datasets.get("consultas", pd.DataFrame())
    pedidos = datasets.get("pedidos", pd.DataFrame())

    if consultas.empty or pedidos.empty:
        return {
            "disponible": False,
            "ticket": 9_190,
            "recuperable_mes_promedio": 603_000.0,
            "recuperable_por_mes": {},
            "nota": "Sin datos de consultas; se usan valores declarados por defecto.",
        }

    ticket = float(pd.to_numeric(pedidos["monto"], errors="coerce").dropna().mean())

    c = consultas.copy()
    c["periodo"] = c["fecha"].astype(str).str[:7]
    c["respondida_b"] = _a_bool(c["respondida"])
    c["vendio"] = _a_bool(c["termino_en_venta"])
    c["minutos"] = pd.to_numeric(c["minutos_respuesta"], errors="coerce")

    respondidas = c[c["respondida_b"]]
    conv_global = float(respondidas["vendio"].mean()) if not respondidas.empty else 0.0

    rapidas = respondidas[respondidas["minutos"] <= 15]
    conv_rapida = float(rapidas["vendio"].mean()) if len(rapidas) >= 30 else conv_global

    # Conversión observada por tramo de demora
    tramos = [
        ("<= 15 min", respondidas["minutos"] <= 15),
        ("16-60 min", (respondidas["minutos"] > 15) & (respondidas["minutos"] <= 60)),
        ("1-4 h", (respondidas["minutos"] > 60) & (respondidas["minutos"] <= 240)),
        ("> 4 h", respondidas["minutos"] > 240),
    ]
    conv_tramo = {}
    for etiqueta, mask in tramos:
        sub = respondidas[mask]
        conv_tramo[etiqueta] = {
            "n": int(len(sub)),
            "conversion": round(float(sub["vendio"].mean()), 4) if len(sub) else 0.0,
        }

    # Recuperable por mes
    por_mes: dict[str, dict[str, float]] = {}
    for periodo, grupo in c.groupby("periodo"):
        dias = grupo["fecha"].nunique()
        if dias < 20:          # mes incompleto: no distorsiona los promedios
            continue
        resp = grupo[grupo["respondida_b"]]
        sin_resp = grupo[~grupo["respondida_b"]]

        # Fuente A: responder lo que hoy no se responde
        fuente_a = len(sin_resp) * conv_global * ticket

        # Fuente B: responder rápido lo que hoy se responde tarde
        fuente_b = 0.0
        for etiqueta, mask in [
            ("16-60 min", (resp["minutos"] > 15) & (resp["minutos"] <= 60)),
            ("1-4 h", (resp["minutos"] > 60) & (resp["minutos"] <= 240)),
            ("> 4 h", resp["minutos"] > 240),
        ]:
            n = int(mask.sum())
            delta = max(0.0, conv_rapida - conv_tramo[etiqueta]["conversion"])
            fuente_b += n * delta * ticket

        por_mes[str(periodo)] = {
            "fuente_a_sin_responder": round(fuente_a),
            "fuente_b_respuesta_lenta": round(fuente_b),
            "total": round(fuente_a + fuente_b),
        }

    def _prom(clave: str, solo_verano: bool = False) -> float:
        vals = [
            v[clave] for k, v in por_mes.items()
            if (not solo_verano) or k[-2:] in ("01", "02")
        ]
        return float(np.mean(vals)) if vals else 0.0

    promedio = _prom("total")
    promedio_a = _prom("fuente_a_sin_responder")
    promedio_b = _prom("fuente_b_respuesta_lenta")

    hay_verano = any(k[-2:] in ("01", "02") for k in por_mes)
    promedio_verano = _prom("total", True) if hay_verano else promedio * 1.6
    promedio_verano_a = _prom("fuente_a_sin_responder", True) if hay_verano else promedio_a * 1.6
    promedio_verano_b = _prom("fuente_b_respuesta_lenta", True) if hay_verano else promedio_b * 1.6

    return {
        "disponible": True,
        "ticket": round(ticket),
        "conversion_global": round(conv_global, 4),
        "conversion_rapida": round(conv_rapida, 4),
        "conversion_por_tramo": conv_tramo,
        "recuperable_mes_promedio": round(promedio),
        "recuperable_mes_verano": round(promedio_verano),
        "fuente_a_mes_promedio": round(promedio_a),
        "fuente_b_mes_promedio": round(promedio_b),
        "fuente_a_mes_verano": round(promedio_verano_a),
        "fuente_b_mes_verano": round(promedio_verano_b),
        "recuperable_por_mes": por_mes,
        "nota": (
            "Datos sintéticos de consultas. Las tasas de conversión por demora "
            "son escenarios, no efectos causales comprobados."
        ),
    }


def _venta_diaria_por_periodo(datasets: dict[str, Any]) -> pd.DataFrame:
    """Venta diaria promedio de cada mes calendario del historial.

    Trabajar con la venta DIARIA y no con el total del mes es lo que permite
    usar meses incompletos sin que se vean como caídas. Antes el filtro de
    "20 días o más" dejaba pasar un mes a medio registrar y lo mostraba como
    valle: en la pizzería, diciembre aparecía como el peor mes del año solo
    porque el historial partía el día 11.
    """
    ventas = datasets.get("ventas", pd.DataFrame())
    if ventas.empty:
        return pd.DataFrame(columns=["periodo", "mes", "venta", "dias", "diaria"])

    v = ventas.assign(periodo=ventas["fecha"].astype(str).str[:7])
    g = (
        v.groupby("periodo")
        .agg(venta=("total", "sum"), dias=("fecha", "nunique"))
        .reset_index()
    )
    g = g[g["dias"] >= 7]           # descarta solo muestras demasiado chicas
    if g.empty:
        return pd.DataFrame(columns=["periodo", "mes", "venta", "dias", "diaria"])
    g["mes"] = g["periodo"].str[5:7].astype(int)
    g["diaria"] = g["venta"] / g["dias"]
    return g


def indice_estacional(datasets: dict[str, Any]) -> dict[int, float]:
    """Índice de estacionalidad por mes calendario, base 1,0 = mes promedio.

    Se calcula sobre la venta diaria promedio, de modo que un mes registrado a
    medias no se confunda con un mes malo.
    """
    g = _venta_diaria_por_periodo(datasets)
    if g.empty:
        return {m: 1.0 for m in range(1, 13)}
    base = float(g["diaria"].mean())
    por_mes = g.groupby("mes")["diaria"].mean() / max(base, 1e-9)
    return {m: round(float(por_mes.get(m, 1.0)), 3) for m in range(1, 13)}


# =====================================================================
# 3. PUNTO DE EQUILIBRIO, FLUJO Y RIESGO
# =====================================================================

def punto_equilibrio(costo_neto_mensual: float, margen: float) -> float:
    """Venta adicional mensual necesaria para que la contratación se pague sola.

        ΔV* = (Costo empresa - Subsidio) / margen de contribución

    En simple: el sueldo no se paga con la venta, se paga con el margen.
    """
    return costo_neto_mensual / max(margen, 0.01)


def flujo_acumulado(
    venta_extra_mensual: float,
    costo_neto_mensual: float,
    margen: float,
    meses: int = 12,
    costo_inicial: float = 0.0,
    bono_unico: float = 0.0,
) -> pd.DataFrame:
    """Flujo de caja acumulado mes a mes, con rampa de productividad.

    El mes 0 solo carga el costo inicial (reclutamiento y capacitación) menos
    el bono de capacitación si el subsidio lo incluye. La curva baja primero
    y después cruza el cero: esa forma de J es el gráfico del simulador.
    """
    filas = []
    acumulado = -costo_inicial + bono_unico
    filas.append({"mes": 0, "flujo": round(acumulado), "acumulado": round(acumulado),
                  "productividad": 0.0})

    for mes in range(1, meses + 1):
        prod = _productividad(mes)
        margen_mes = venta_extra_mensual * prod * margen
        flujo = margen_mes - costo_neto_mensual
        acumulado += flujo
        filas.append({
            "mes": mes,
            "productividad": prod,
            "margen_incremental": round(margen_mes),
            "flujo": round(flujo),
            "acumulado": round(acumulado),
        })
    return pd.DataFrame(filas)


def mes_de_payback(df_flujo: pd.DataFrame) -> int | None:
    """Primer mes con flujo acumulado no negativo. None si no ocurre."""
    positivos = df_flujo[(df_flujo["mes"] > 0) & (df_flujo["acumulado"] >= 0)]
    return int(positivos["mes"].iloc[0]) if not positivos.empty else None


def monte_carlo(
    venta_recuperable: float,
    costo_neto_mensual: float,
    margen: float,
    error_std_pct: float | None = None,
    meses_objetivo: int = 6,
    n_sim: int = 10_000,
    semilla: int = 42,
) -> dict[str, Any]:
    """Probabilidad de que la contratación se pague dentro del plazo objetivo.

    Se sortean las tres variables que de verdad son inciertas:
      - la demanda recuperable (error del modelo de pronóstico),
      - la tasa de captura (cuánto de esa demanda alcanza a tomar la persona),
      - el margen de contribución (el dueño no lo conoce con precisión).
    """
    if error_std_pct is None:
        error_std_pct = PARAMETROS["error_pronostico_wape"]
    rng = np.random.default_rng(semilla)

    demanda = rng.normal(venta_recuperable, venta_recuperable * error_std_pct, n_sim)
    demanda = np.clip(demanda, 0, None)
    captura = rng.triangular(0.30, 0.60, 0.85, n_sim)
    margen_sim = np.clip(rng.normal(margen, 0.05, n_sim), 0.15, 0.90)

    # Margen incremental con rampa aplicada al plazo objetivo
    factor_rampa = sum(_productividad(m) for m in range(1, meses_objetivo + 1))
    margen_total = demanda * captura * margen_sim * factor_rampa
    costo_total = costo_neto_mensual * meses_objetivo
    beneficio = margen_total - costo_total

    prob = float((beneficio >= 0).mean())
    return {
        "prob_rentable": round(prob, 4),
        "meses_objetivo": meses_objetivo,
        "beneficio_mediano": round(float(np.median(beneficio))),
        "beneficio_p10": round(float(np.percentile(beneficio, 10))),
        "beneficio_p90": round(float(np.percentile(beneficio, 90))),
        "n_simulaciones": n_sim,
    }


# =====================================================================
# 4. COMPARACIÓN DE JORNADAS Y CALENDARIO
# =====================================================================

def comparar_jornadas(
    datasets: dict[str, Any],
    edad: int = 21,
    margen: float | None = None,
    duracion_meses: int = 3,
    usar_verano: bool = True,
    tipo_contrato: str | None = None,
) -> pd.DataFrame:
    """Compara part-time y jornada completa sobre la misma demanda recuperable.

    Devuelve una tabla con el costo, el punto de equilibrio y qué porcentaje de
    ese equilibrio cubre la demanda que hoy se pierde. Así la recomendación no
    es una opinión: sale de comparar dos números.
    """
    margen = margen if margen is not None else PARAMETROS["margen_contribucion"]
    dem = demanda_recuperable(datasets)
    recuperable = (
        dem.get("recuperable_mes_verano", dem["recuperable_mes_promedio"])
        if usar_verano else dem["recuperable_mes_promedio"]
    )

    # La demanda detectada no se captura entera: se descuenta la tasa de captura
    # del escenario moderado, igual que hace el Monte Carlo. Comparar el bruto
    # contra el equilibrio sobreestima la cobertura.
    captura = PARAMETROS["tasa_captura"]["moderado"]
    capturable = recuperable * captura

    if tipo_contrato is None:
        opciones = [
            ("Part-time 20 h", 20.0, "plazo_fijo"),
            ("Part-time 28 h", 28.0, "plazo_fijo"),
            ("Part-time 30 h", 30.0, "plazo_fijo"),
            ("Jornada completa 42 h", 42.0, "plazo_fijo"),
            ("Jornada completa 42 h (indefinido)", 42.0, "indefinido"),
        ]
    else:
        etiqueta = "plazo fijo" if tipo_contrato == "plazo_fijo" else "indefinido"
        opciones = [
            (f"Part-time 20 h ({etiqueta})", 20.0, tipo_contrato),
            (f"Part-time 28 h ({etiqueta})", 28.0, tipo_contrato),
            (f"Part-time 30 h ({etiqueta})", 30.0, tipo_contrato),
            (f"Jornada completa 42 h ({etiqueta})", 42.0, tipo_contrato),
        ]

    filas = []
    for etiqueta, horas, contrato in opciones:
        bruto = sueldo_minimo_legal(horas)
        costo = costo_empresa(bruto, tipo_contrato=contrato, jornada_h=horas)
        sub = elegir_subsidio(edad=edad, jornada_h=horas,
                              duracion_meses=duracion_meses, sueldo_bruto=bruto)
        neto = costo["costo_empresa_mensual"] - sub["monto_mensual"]
        equilibrio = punto_equilibrio(neto, margen)
        filas.append({
            "opcion": etiqueta,
            "jornada_h": horas,
            "regimen": regimen_jornada(horas)["regimen"],
            "contrato": contrato,
            "sueldo_bruto": bruto,
            "costo_empresa": costo["costo_empresa_mensual"],
            "subsidio": sub["monto_mensual"],
            "costo_neto": round(neto),
            "venta_equilibrio": round(equilibrio),
            "venta_capturable": round(capturable),
            "cobertura_pct": round(100 * capturable / max(equilibrio, 1), 1),
        })

    df = pd.DataFrame(filas)
    # Margen de seguridad: cubrir el equilibrio justo no basta. La rampa de
    # productividad se come los primeros meses y el pronóstico trae error, así
    # que una cobertura de 100 % convive con una probabilidad baja. Se exige
    # 130 % para que "viable" no contradiga al Monte Carlo.
    df["cobertura_minima_pct"] = round(PARAMETROS["cobertura_minima"] * 100, 0)
    df["viable"] = df["cobertura_pct"] >= PARAMETROS["cobertura_minima"] * 100
    return df


def calendario_contratacion(
    datasets: dict[str, Any],
    fecha_referencia: str | pd.Timestamp = "2026-12-15",
    umbral_peak: float = 1.3,
    rampa_meses: int = 2,
    semanas_seleccion: int = 3,
    semanas_tramite_subsidio: int = 4,
) -> dict[str, Any]:
    """Dice CUÁNDO hay que contratar para llegar a tiempo al próximo peak.

    Planifica hacia atrás desde el primer mes de temporada alta:
      peak - rampa - selección - trámite del subsidio = cuándo empezar.

    Es la diferencia entre contratar a tiempo y contratar tarde: si la persona
    entra el 1 de enero, el peak se atiende con alguien al 40 % de rendimiento.
    """
    hoy = pd.Timestamp(fecha_referencia)
    indices = indice_estacional(datasets)

    meses_peak = sorted(m for m, idx in indices.items() if idx >= umbral_peak)
    if not meses_peak:
        meses_peak = [max(indices, key=lambda m: indices[m])]

    # Primer mes de peak a partir de hoy
    candidatos = []
    for año in (hoy.year, hoy.year + 1):
        for m in meses_peak:
            inicio = pd.Timestamp(year=año, month=m, day=1)
            if inicio >= hoy.normalize().replace(day=1):
                candidatos.append(inicio)
    inicio_peak = min(candidatos)

    # Peak contiguo (ej. enero y febrero juntos)
    largo_peak = 1
    m = inicio_peak.month
    while ((m % 12) + 1) in meses_peak and largo_peak < 12:
        largo_peak += 1
        m = (m % 12) + 1

    inicio_contrato = inicio_peak - pd.DateOffset(months=rampa_meses)
    publicar_aviso = inicio_contrato - pd.Timedelta(weeks=semanas_seleccion)
    postular_subsidio = inicio_contrato - pd.Timedelta(weeks=semanas_tramite_subsidio)

    atrasado = hoy > publicar_aviso
    return {
        "mes_peak": f"{MESES_ES[inicio_peak.month]} {inicio_peak.year}",
        "indice_peak": indices.get(inicio_peak.month, 1.0),
        "duracion_peak_meses": largo_peak,
        "duracion_contrato_sugerida_meses": largo_peak + rampa_meses,
        "fecha_inicio_contrato": inicio_contrato.date().isoformat(),
        "fecha_publicar_aviso": publicar_aviso.date().isoformat(),
        "fecha_postular_subsidio": postular_subsidio.date().isoformat(),
        "atrasado": bool(atrasado),
        "mensaje": (
            f"El peak parte en {MESES_ES[inicio_peak.month]} (índice {indices.get(inicio_peak.month, 1.0)}x "
            f"sobre el mes promedio). Para que la persona llegue al peak rindiendo al 100 %, "
            f"el contrato debe empezar el {inicio_contrato.date().isoformat()}, "
            f"el aviso se publica el {publicar_aviso.date().isoformat()} y el subsidio "
            f"se postula el {postular_subsidio.date().isoformat()}."
            + (" Según la fecha de hoy, ya vas atrasado: contrata lo antes posible y "
               "asume rampa dentro del peak." if atrasado else "")
        ),
    }


# =====================================================================
# 5. SIMULACIÓN COMPLETA
# =====================================================================

def simular_contratacion(
    datasets: dict[str, Any],
    jornada_h: float = 30.0,
    tipo_contrato: str = "plazo_fijo",
    duracion_meses: int = 5,
    edad: int = 21,
    margen: float | None = None,
    sueldo_bruto: float | None = None,
    aplica_subsidio: bool = True,
    usar_verano: bool = True,
    error_std_pct: float | None = None,
) -> dict[str, Any]:
    """Simulación completa de una contratación. Es la función principal.

    Devuelve costo, punto de equilibrio, escenarios, flujo acumulado,
    probabilidad de ser rentable y una recomendación accionable.
    """
    p = PARAMETROS
    margen = margen if margen is not None else p["margen_contribucion"]

    # --- Costo ---
    regimen = regimen_jornada(jornada_h)
    minimo = regimen["sueldo_minimo"]
    bruto = max(float(sueldo_bruto), minimo) if sueldo_bruto else minimo
    ajustado_a_minimo = bool(sueldo_bruto and sueldo_bruto < minimo)
    costo = costo_empresa(bruto, tipo_contrato=tipo_contrato, jornada_h=jornada_h)

    # --- Subsidio ---
    if aplica_subsidio:
        sub = elegir_subsidio(edad=edad, jornada_h=jornada_h,
                              duracion_meses=duracion_meses, sueldo_bruto=bruto)
    else:
        sub = {"nombre": "Sin subsidio (desactivado)", "monto_mensual": 0,
               "bono_unico": 0, "descartados": []}

    costo_neto = costo["costo_empresa_mensual"] - sub["monto_mensual"]

    # --- Beneficio ---
    dem = demanda_recuperable(datasets)
    recuperable = (
        dem.get("recuperable_mes_verano", dem["recuperable_mes_promedio"])
        if usar_verano else dem["recuperable_mes_promedio"]
    )

    equilibrio = punto_equilibrio(costo_neto, margen)

    # --- Escenarios ---
    # Las dos fuentes se reportan por separado: la interfaz las muestra como
    # "margen por nuevas ventas" (responder rápido) y "recuperación de encargos
    # perdidos" (responder lo que hoy nadie responde).
    if usar_verano:
        fuente_a = dem.get("fuente_a_mes_verano", recuperable * 0.5)
        fuente_b = dem.get("fuente_b_mes_verano", recuperable * 0.5)
    else:
        fuente_a = dem.get("fuente_a_mes_promedio", recuperable * 0.5)
        fuente_b = dem.get("fuente_b_mes_promedio", recuperable * 0.5)

    horizonte = max(duracion_meses, 12)
    escenarios: dict[str, dict[str, Any]] = {}
    for nombre, captura in p["tasa_captura"].items():
        venta_extra = recuperable * captura
        margen_a = fuente_a * captura * margen
        margen_b = fuente_b * captura * margen
        beneficio = margen_a + margen_b - costo_neto
        df = flujo_acumulado(
            venta_extra, costo_neto, margen, meses=horizonte,
            costo_inicial=p["costo_inicial_reclutamiento"],
            bono_unico=sub.get("bono_unico", 0),
        )
        payback = mes_de_payback(df)
        escenarios[nombre] = {
            "tasa_captura": captura,
            "ventas_extra_brutas_clp": round(venta_extra),
            "ingreso_adicional_clp": round(margen_b),
            "ahorro_operativo_clp": round(margen_a),
            "beneficio_neto_clp": round(beneficio),
            "roi_pct": round(100 * beneficio / max(costo_neto, 1), 1),
            "payback_meses": payback if payback is not None else f"> {horizonte}",
            "payback_meses_num": payback,
            "payback_dentro_contrato": bool(payback is not None and payback <= duracion_meses),
        }

    # --- Riesgo ---
    mc = monte_carlo(
        recuperable, costo_neto, margen,
        error_std_pct=error_std_pct,
        meses_objetivo=min(duracion_meses, 6),
    )
    prob = mc["prob_rentable"]

    # --- Regla de decisión ---
    if prob >= p["umbral_recomendar"]:
        decision = "contratar"
        texto = (
            f"Conviene contratar. Con {prob:.0%} de probabilidad la contratación se paga "
            f"en {mc['meses_objetivo']} meses. Necesita {clp(equilibrio)} de venta adicional al mes "
            f"y hoy se pierden {clp(recuperable)} mensuales, de los que una persona "
            f"alcanzaría a capturar unos {clp(recuperable * p['tasa_captura']['moderado'])}."
        )
    elif prob >= p["umbral_parcial"]:
        decision = "contratar_acotado"
        texto = (
            f"Conviene, pero acotado. Con {prob:.0%} de probabilidad conviene partir con jornada "
            f"parcial o contrato a plazo fijo de {max(duracion_meses, 3)} meses antes de comprometer "
            f"un indefinido. Punto de equilibrio: {clp(equilibrio)} de venta adicional al mes."
        )
    else:
        falta = max(0.0, equilibrio - recuperable * p["tasa_captura"]["moderado"])
        decision = "aun_no"
        texto = (
            f"Todavía no conviene: solo {prob:.0%} de probabilidad de pagarse en "
            f"{mc['meses_objetivo']} meses. Faltan {clp(falta)} de venta adicional al mes. "
            f"Primer paso sugerido: reducir el tiempo de respuesta en los canales digitales "
            f"antes de sumar a alguien al equipo."
        )

    # --- Calidad del empleo: el desafío pide más Y MEJORES oportunidades ---
    holgura = (recuperable * p["tasa_captura"]["moderado"] * margen) - costo_neto
    calidad = {
        "contrato_formal": True,
        "tipo_contrato": tipo_contrato,
        "jornada_h": jornada_h,
        "sobre_minimo_legal": bruto > minimo,
        "minimo_legal_jornada": minimo,
        "holgura_mensual_clp": round(holgura),
        "margen_para_mejorar_sueldo_clp": round(max(0.0, holgura * 0.5)),
        "nota": (
            "La holgura permite ofrecer por sobre el mínimo legal de la jornada."
            if holgura > 0 else
            "Sin holgura para ofrecer por sobre el mínimo legal de la jornada."
        ),
    }

    return {
        "decision": decision,
        "recomendacion_financiera": texto,
        "prob_rentable": prob,
        "monte_carlo": mc,
        "costo": costo,
        "sueldo_bruto_clp": bruto,
        "sueldo_ajustado_a_minimo": ajustado_a_minimo,
        "regimen_jornada": regimen,
        "subsidio": sub,
        "subsidio_estimado_clp": sub["monto_mensual"],
        "costo_neto_mensual_clp": round(costo_neto),
        "margen_supuesto_pct": round(margen * 100, 1),
        "venta_equilibrio_mensual_clp": round(equilibrio),
        "demanda_recuperable_clp": round(recuperable),
        "demanda_capturable_clp": round(recuperable * p["tasa_captura"]["moderado"]),
        "cobertura_equilibrio_pct": round(
            100 * recuperable * p["tasa_captura"]["moderado"] / max(equilibrio, 1), 1
        ),
        "detalle_demanda": dem,
        "escenarios": escenarios,
        "flujo_moderado": flujo_acumulado(
            recuperable * p["tasa_captura"]["moderado"], costo_neto, margen,
            meses=max(duracion_meses, 12),
            costo_inicial=p["costo_inicial_reclutamiento"],
            bono_unico=sub.get("bono_unico", 0),
        ).to_dict("records"),
        "calidad_empleo": calidad,
        "parametros_usados": {
            "imm": p["imm"],
            "imm_proporcional": p["imm_proporcional"],
            "jornada_ordinaria_h": p["jornada_ordinaria_h"],
            "duracion_meses": duracion_meses,
            "edad": edad,
        },
    }


# =====================================================================
# 7. BOLETA DE HONORARIOS Y EMPLEO COMPARTIDO
#
# El boleteo se usa mucho para servicios puntuales de pocas horas, y en la
# práctica también para encubrir empleo. Son dos cosas distintas:
#
#   HONORARIOS LEGÍTIMOS  Servicio puntual y autónomo, sin horario impuesto,
#                         sin supervisión directa, con entregable propio.
#                         Ejemplo: una campaña de invierno, una sesión de fotos.
#
#   EMPLEO ENCUBIERTO     Mismo trabajo de siempre, con horario, en el local y
#                         bajo jefatura. La DT lo recalifica por primacía de la
#                         realidad: multa de hasta 60 UTM más cotizaciones
#                         retroactivas. El modelo NO lo cotiza como alternativa.
#
# Y el empleo compartido resuelve el caso que el modelo declaró inviable: una
# panadería sola no sostiene jornada completa, pero dos pymes que comparten a
# la misma persona sí. Es el mecanismo francés del groupement d'employeurs.
# =====================================================================

INDICIOS_LABORALIDAD: dict[str, str] = {
    "horario_fijo": "Debe cumplir un horario que define la pyme",
    "lugar_empleador": "Presta el servicio en el local de la pyme",
    "jefatura_directa": "Recibe instrucciones y supervisión directa",
    "continuidad": "El servicio es continuo en el tiempo, no puntual",
    "exclusividad": "No puede prestar el mismo servicio a otros clientes",
}


def test_laboralidad(indicios: dict[str, bool] | None = None) -> dict[str, Any]:
    """¿Esto es un servicio a honorarios o es un contrato de trabajo disfrazado?

    Aplica el principio de primacía de la realidad: lo que manda son los hechos
    de la prestación, no el papel que se firma. Con dos indicios ya hay riesgo;
    con tres o más, para efectos del modelo es empleo y no se cotiza a honorarios.
    """
    indicios = indicios or {}
    presentes = [k for k, v in indicios.items() if v and k in INDICIOS_LABORALIDAD]
    n = len(presentes)

    if n >= 3:
        riesgo, apto = "alto", False
        texto = (
            f"Con {n} de 5 indicios de subordinación, esto es una relación laboral, "
            "no un servicio a honorarios. Emitir boletas acá expone a recalificación "
            "por la Dirección del Trabajo. El modelo no lo evalúa como alternativa."
        )
    elif n == 2:
        riesgo, apto = "medio", False
        texto = (
            "Dos indicios de subordinación: zona de riesgo. Conviene rediseñar el "
            "servicio para que sea realmente autónomo, o derechamente contratar."
        )
    else:
        riesgo, apto = "bajo", True
        texto = (
            "Servicio puntual y autónomo: la boleta de honorarios es la modalidad "
            "adecuada. No corresponde contrato de trabajo."
        )

    h = PARAMETROS["honorarios"]
    return {
        "indicios_presentes": presentes,
        "n_indicios": n,
        "riesgo": riesgo,
        "apto_para_honorarios": apto,
        "multa_maxima_clp": round(h["multa_utm_max"] * h["utm"]),
        "texto": texto,
    }


def costo_honorarios(honorario_bruto: float) -> dict[str, Any]:
    """Costo para la pyme y líquido del prestador en una boleta de honorarios.

    Para la pyme el costo es el honorario, sin cargas ni provisiones. La
    retención del SII NO es costo del empleador: se descuenta del prestador
    y le sirve de abono a sus propias cotizaciones.

    Lo que la pyme no paga, tampoco lo recibe el joven: sin seguro de cesantía,
    sin mutual por accidentes del trabajo, sin feriado y sin finiquito.
    """
    h = PARAMETROS["honorarios"]
    retencion = honorario_bruto * h["retencion"]
    return {
        "modalidad": "Boleta de honorarios",
        "honorario_bruto": round(honorario_bruto),
        "costo_empresa_mensual": round(honorario_bruto),
        "retencion_sii": round(retencion),
        "retencion_pct": h["retencion"],
        "liquido_prestador": round(honorario_bruto - retencion),
        "subsidio_disponible": 0,
        "protecciones": [],
        "nota": (
            "Sin seguro de cesantía, sin mutual, sin feriado legal y sin finiquito. "
            "Tampoco da acceso al Programa Aprendices ni al SUE, que exigen contrato."
        ),
    }


def comparar_modalidades(
    datasets: dict[str, Any],
    jornada_h: float = 28.0,
    tipo_contrato: str = "plazo_fijo",
    duracion_meses: int = 5,
    edad: int = 21,
    margen: float | None = None,
    usar_verano: bool = True,
) -> pd.DataFrame:
    """Boleta de honorarios frente a las dos rutas de contrato formal.

    Pone lado a lado lo que paga la pyme y lo que recibe el joven, para que la
    comparación no se haga solo por el costo. Las tres filas son:

      1. Boleta de honorarios, al mismo costo que la ruta más barata.
      2. Contrato con mínimo proporcional + Subsidio Unificado al Empleo.
      3. Contrato de aprendizaje con un IMM completo + Programa Aprendices.
    """
    p = PARAMETROS
    margen = margen if margen is not None else p["margen_contribucion"]
    desc = p["descuentos_trabajador"]

    filas: list[dict[str, Any]] = []

    # --- Ruta 1: contrato con mínimo proporcional + SUE ---
    bruto_prop = sueldo_minimo_legal(jornada_h)
    c1 = costo_empresa(bruto_prop, tipo_contrato=tipo_contrato, jornada_h=jornada_h)
    s1 = elegir_subsidio(edad=edad, jornada_h=jornada_h,
                         duracion_meses=duracion_meses, sueldo_bruto=bruto_prop)
    neto1 = c1["costo_empresa_mensual"] - s1["monto_mensual"]
    filas.append({
        "modalidad": f"Contrato {jornada_h:.0f} h, mínimo proporcional",
        "apoyo": s1["nombre"],
        "paga_la_pyme": c1["costo_empresa_mensual"],
        "subsidio": s1["monto_mensual"],
        "costo_neto": round(neto1),
        "recibe_bruto": bruto_prop,
        "recibe_liquido": round(bruto_prop * (1 - desc) + c1["asignaciones"]),
        "protecciones": "AFC, mutual, feriado, finiquito",
        "riesgo_legal": "ninguno",
    })

    # --- Ruta 2: contrato de aprendizaje con un IMM completo + Aprendices ---
    bruto_imm = p["imm"]
    c2 = costo_empresa(bruto_imm, tipo_contrato=tipo_contrato, jornada_h=jornada_h)
    s2 = elegir_subsidio(edad=edad, jornada_h=jornada_h,
                         duracion_meses=duracion_meses, sueldo_bruto=bruto_imm)
    neto2 = c2["costo_empresa_mensual"] - s2["monto_mensual"]
    filas.append({
        "modalidad": f"Contrato {jornada_h:.0f} h, un IMM completo",
        "apoyo": s2["nombre"],
        "paga_la_pyme": c2["costo_empresa_mensual"],
        "subsidio": s2["monto_mensual"],
        "costo_neto": round(neto2),
        "recibe_bruto": bruto_imm,
        "recibe_liquido": round(bruto_imm * (1 - desc) + c2["asignaciones"]),
        "protecciones": "AFC, mutual, feriado, finiquito, capacitación",
        "riesgo_legal": "ninguno",
    })

    # --- Ruta 3: boleta de honorarios al mismo costo neto que la ruta más barata ---
    equivalente = min(neto1, neto2)
    hon = costo_honorarios(equivalente)
    filas.append({
        "modalidad": "Boleta de honorarios (mismo costo para la pyme)",
        "apoyo": "Ninguno: exige contrato de trabajo",
        "paga_la_pyme": hon["costo_empresa_mensual"],
        "subsidio": 0,
        "costo_neto": hon["costo_empresa_mensual"],
        "recibe_bruto": hon["honorario_bruto"],
        "recibe_liquido": hon["liquido_prestador"],
        "protecciones": "ninguna",
        "riesgo_legal": "alto si hay horario, local y jefatura",
    })

    df = pd.DataFrame(filas)
    df["venta_equilibrio"] = (df["costo_neto"] / margen).round()
    return df


def empleo_compartido(
    datasets: dict[str, Any],
    n_empleadores: int = 2,
    jornada_h: float = 42.0,
    tipo_contrato: str = "plazo_fijo",
    duracion_meses: int = 5,
    edad: int = 21,
    margen: float | None = None,
    usar_verano: bool = True,
) -> dict[str, Any]:
    """Varias pymes comparten a la misma persona y se reparten el costo.

    Es la salida al caso que el modelo declara inviable: una panadería sola no
    sostiene una jornada completa, pero dos pymes del mismo balneario, con el
    mismo peak de verano, sí la sostienen entre las dos. El joven consigue un
    empleo formal de jornada completa en vez de dos part-time precarios.
    """
    p = PARAMETROS
    margen = margen if margen is not None else p["margen_contribucion"]

    bruto = sueldo_minimo_legal(jornada_h)
    costo = costo_empresa(bruto, tipo_contrato=tipo_contrato, jornada_h=jornada_h)
    sub = elegir_subsidio(edad=edad, jornada_h=jornada_h,
                          duracion_meses=duracion_meses, sueldo_bruto=bruto)
    neto_total = costo["costo_empresa_mensual"] - sub["monto_mensual"]
    neto_cada_uno = neto_total / max(n_empleadores, 1)

    dem = demanda_recuperable(datasets)
    recuperable = (
        dem.get("recuperable_mes_verano", dem["recuperable_mes_promedio"])
        if usar_verano else dem["recuperable_mes_promedio"]
    )
    capturable = recuperable * p["tasa_captura"]["moderado"]

    eq_solo = punto_equilibrio(neto_total, margen)
    eq_compartido = punto_equilibrio(neto_cada_uno, margen)

    return {
        "n_empleadores": n_empleadores,
        "jornada_h": jornada_h,
        "sueldo_bruto": bruto,
        "costo_empresa_total": costo["costo_empresa_mensual"],
        "subsidio": sub["monto_mensual"],
        "costo_neto_total": round(neto_total),
        "costo_neto_por_empleador": round(neto_cada_uno),
        "venta_equilibrio_en_solitario": round(eq_solo),
        "venta_equilibrio_compartido": round(eq_compartido),
        "venta_capturable": round(capturable),
        "viable_en_solitario": bool(capturable >= eq_solo),
        "viable_compartido": bool(capturable >= eq_compartido),
        "texto": (
            f"Una sola pyme necesita {clp(eq_solo)} de venta adicional al mes para "
            f"sostener la jornada de {jornada_h:.0f} h y puede capturar {clp(capturable)}. "
            f"Repartida entre {n_empleadores}, cada una necesita {clp(eq_compartido)}: "
            f"{'alcanza' if capturable >= eq_compartido else 'sigue sin alcanzar'}."
        ),
    }


# =====================================================================
# 8. RIESGO DE RECALIFICACIÓN Y RUTAS DE INTERMEDIACIÓN
# =====================================================================

def riesgo_recalificacion(
    honorario_mensual: float,
    meses_prestados: int = 12,
    indicios: dict[str, bool] | None = None,
    costo_contrato_neto: float | None = None,
    subsidio_perdido: float | None = None,
) -> dict[str, Any]:
    """Cuánto cuesta que la DT recalifique una boleta como contrato de trabajo.

    No es una probabilidad: es la exposición máxima, que es lo que se puede
    afirmar sin inventar una tasa de fiscalización. Suma tres cosas:

      1. Multa por simular un contrato: hasta 60 UTM.
      2. Cotizaciones retroactivas de todo el período (del empleador y las que
         se debieron descontar al trabajador).
      3. Feriado legal devengado y no pagado.

    Y lo compara con el supuesto ahorro, que en este modelo es negativo: la
    boleta no da acceso al subsidio, así que boletear ya cuesta plata antes
    de cualquier multa.
    """
    p = PARAMETROS
    h = p["honorarios"]
    test = test_laboralidad(indicios)

    multa = h["multa_utm_max"] * h["utm"]
    tasa_retro = (
        p["afc_indefinido"] + p["aporte_previsional"] + p["sis"] + p["mutual_sanna"]
        + p["descuentos_trabajador"]
    )
    cotizaciones = honorario_mensual * tasa_retro * meses_prestados
    feriado = honorario_mensual * p["prov_feriado"] * meses_prestados
    exposicion = multa + cotizaciones + feriado

    # El "ahorro" de boletear: diferencia de costo menos el subsidio perdido
    ahorro_mes = 0.0
    if costo_contrato_neto is not None:
        ahorro_mes = costo_contrato_neto - honorario_mensual
    if subsidio_perdido is not None:
        ahorro_mes -= subsidio_perdido

    meses_para_cubrir = (
        exposicion / ahorro_mes if ahorro_mes > 0 else None
    )

    return {
        "riesgo_laboralidad": test["riesgo"],
        "apto_para_honorarios": test["apto_para_honorarios"],
        "indicios_presentes": test["indicios_presentes"],
        "multa_clp": round(multa),
        "multa_utm": h["multa_utm_max"],
        "cotizaciones_retroactivas_clp": round(cotizaciones),
        "feriado_adeudado_clp": round(feriado),
        "exposicion_total_clp": round(exposicion),
        "meses_prestados": meses_prestados,
        "ahorro_mensual_clp": round(ahorro_mes),
        "meses_de_ahorro_que_borra_la_multa": (
            round(meses_para_cubrir, 1) if meses_para_cubrir else None
        ),
        "texto": (
            f"Exposición máxima de {clp(exposicion)} tras {meses_prestados} meses: "
            f"{clp(multa)} de multa ({h['multa_utm_max']} UTM), "
            f"{clp(cotizaciones)} de cotizaciones retroactivas y "
            f"{clp(feriado)} de feriado adeudado."
            + (
                f" Y el ahorro mensual es negativo ({clp(ahorro_mes)}): boletear ya "
                "cuesta plata antes de cualquier multa, porque deja fuera el subsidio."
                if ahorro_mes <= 0 else
                f" El ahorro de {clp(ahorro_mes)}/mes se borra entero con "
                f"{meses_para_cubrir:.1f} meses de multa."
            )
        ),
    }


def rutas_intermediacion(
    datasets: dict[str, Any],
    jornada_h: float = 42.0,
    n_pymes: int = 2,
    edad: int = 21,
    duracion_meses: int = 5,
    margen: float | None = None,
    usar_verano: bool = True,
) -> dict[str, Any]:
    """Las tres formas de organizar el empleo compartido, con su marco legal.

    Importa distinguirlas porque solo una no convierte a la plataforma en
    empleador, y las otras dos exigen cumplir la Ley 20.123:

      A. DOS CONTRATOS PART-TIME. Cada pyme contrata directamente su fracción.
         La plataforma solo orienta y ayuda con el trámite del subsidio.
         Sin registro, sin garantía y sin responsabilidad laboral.

      B. EMPRESA DE SERVICIOS TRANSITORIOS. La plataforma es la empleadora y
         suministra la persona a las pymes usuarias. Exige inscripción en el
         registro de la Dirección del Trabajo y constituir garantía; operar sin
         cumplirlo arriesga multas de 80 a 500 UTM. La ley fija además causales
         tasadas y plazos máximos (Código del Trabajo, arts. 183-A y siguientes):
         hay que leerlos antes de prometer esta vía.

      C. ASOCIACIÓN DE EMPLEADORES. El modelo francés del groupement
         d'employeurs. No tiene una figura equivalente directa en Chile.

    Para el prototipo la ruta A es la correcta: la plataforma no emplea a nadie.
    """
    p = PARAMETROS
    margen = margen if margen is not None else p["margen_contribucion"]
    horas_cada_una = jornada_h / max(n_pymes, 1)

    # Ruta A: cada pyme contrata su fracción con mínimo proporcional
    bruto_fraccion = sueldo_minimo_legal(horas_cada_una)
    costo_fraccion = costo_empresa(bruto_fraccion, "plazo_fijo", horas_cada_una)
    sub_a = elegir_subsidio(edad=edad, jornada_h=horas_cada_una,
                            duracion_meses=duracion_meses, sueldo_bruto=bruto_fraccion)

    # Ruta B: un solo contrato de jornada completa, repartido entre las pymes
    compartido = empleo_compartido(
        datasets, n_empleadores=n_pymes, jornada_h=jornada_h,
        duracion_meses=duracion_meses, edad=edad, margen=margen,
        usar_verano=usar_verano,
    )

    return {
        "ruta_a_contratos_separados": {
            "nombre": f"{n_pymes} contratos part-time de {horas_cada_una:.0f} h",
            "empleador": "cada pyme, directamente",
            "sueldo_bruto_por_contrato": bruto_fraccion,
            "sueldo_bruto_total_del_joven": bruto_fraccion * n_pymes,
            "costo_por_pyme": costo_fraccion["costo_empresa_mensual"],
            "subsidio_por_contrato": sub_a["monto_mensual"],
            "apoyo": sub_a["nombre"],
            "exige_registro_dt": False,
            "la_plataforma_es_empleadora": False,
            "nota": (
                "Dos contratos proporcionales de media jornada suman exactamente un "
                "IMM completo, porque el prorrateo es lineal. VERIFICAR si el subsidio "
                "se puede percibir por cada contrato o es uno por trabajador."
            ),
        },
        "ruta_b_servicios_transitorios": {
            "nombre": f"Jornada completa de {jornada_h:.0f} h suministrada por la plataforma",
            "empleador": "la plataforma (Empresa de Servicios Transitorios)",
            "sueldo_bruto_del_joven": compartido["sueldo_bruto"],
            "costo_por_pyme": compartido["costo_neto_por_empleador"],
            "subsidio": compartido["subsidio"],
            "exige_registro_dt": True,
            "la_plataforma_es_empleadora": True,
            "nota": (
                "Exige inscripción en el registro de EST de la Dirección del Trabajo y "
                "constituir garantía. Operar sin cumplirlo arriesga multas de 80 a 500 UTM. "
                "Revisar causales y plazos máximos en los arts. 183-A y siguientes."
            ),
        },
        "recomendacion": (
            "Para el prototipo, la ruta A: la plataforma orienta, calcula y ayuda con "
            "el trámite del apoyo público, pero el empleador es la pyme. No requiere "
            "registro ni garantía, y no traslada la responsabilidad laboral a la "
            "plataforma. La ruta B es un modelo de negocio distinto y hay que decirlo "
            "como tal si se menciona."
        ),
    }


def cargar_plan_jornadas(carpeta: Any) -> dict[str, Any]:
    """Enganche con los resultados del optimizador de jornadas de prediction.py.

    Lee, si existen, los archivos que entrega el módulo de análisis:
      - weekly_options.csv    opciones de jornada semanal y su cobertura
      - monthly_schedules.csv jornada sugerida por mes
      - summer_monthly.csv    proyección de los meses de verano

    Tolera que falten: devuelve lo que encuentre, para que el simulador siga
    corriendo con sus propias jornadas candidatas mientras tanto.
    """
    from pathlib import Path as _Path

    carpeta = _Path(carpeta)
    archivos = {
        # Nombres reales que entrega prediction.py en su carpeta results/
        "schedule_results": "schedule_results.csv",    # ventanas diarias y cobertura
        "weekly_schedule": "weekly_schedule.csv",      # ventana por día de la semana
        "monthly_schedules": "monthly_schedules.csv",  # cobertura e ingreso potencial
        "sales_forecast": "sales_forecast.csv",        # proyección de ventas
        "model_comparison": "model_comparison.csv",    # MAE, RMSE, WAPE, R2
    }
    salida: dict[str, Any] = {"disponibles": [], "faltantes": []}
    for clave, nombre in archivos.items():
        ruta = carpeta / nombre
        if ruta.exists():
            salida[clave] = pd.read_csv(ruta)
            salida["disponibles"].append(nombre)
        else:
            salida[clave] = None
            salida["faltantes"].append(nombre)
    return salida


def jornadas_candidatas(
    plan: dict[str, Any] | None = None,
    dias_semana: int = 6,
) -> list[float]:
    """Jornadas semanales que el simulador evalúa.

    El optimizador de prediction.py entrega ventanas DIARIAS (columna
    ``duration``, en horas). Para convertirlas en jornada semanal se multiplican
    por los días que el negocio abre. Sin esos archivos, usa las jornadas de
    referencia: 20 h y 28 h (jornada parcial), 30 h (tope del mínimo
    proporcional) y la jornada completa.
    """
    maximo = float(PARAMETROS["jornada_ordinaria_h"])
    por_defecto = [20.0, 28.0, 30.0, maximo]
    if not plan:
        return por_defecto

    df = plan.get("schedule_results")
    if df is None:
        df = plan.get("monthly_schedules")
    if df is None or "duration" not in getattr(df, "columns", []):
        return por_defecto

    horas = sorted({
        round(min(float(d) * dias_semana, maximo), 1)
        for d in pd.to_numeric(df["duration"], errors="coerce").dropna()
        if float(d) > 0
    })
    return horas or por_defecto


def ingreso_potencial_por_jornada(
    plan: dict[str, Any] | None,
    dias_semana: int = 6,
) -> dict[float, float]:
    """Ingreso mensual potencial por jornada, según el optimizador de jornadas.

    ``monthly_schedules.csv`` trae ``potential_revenue`` para cada ventana
    diaria: es la venta que esa ventana alcanzaría a cubrir. Es una medida más
    estrecha que ``demanda_recuperable()``, porque solo cuenta lo que entra en
    la ventana horaria; sirve como cota inferior y para contrastar.
    """
    if not plan or plan.get("monthly_schedules") is None:
        return {}
    df = plan["monthly_schedules"]
    if "duration" not in df.columns or "potential_revenue" not in df.columns:
        return {}
    maximo = float(PARAMETROS["jornada_ordinaria_h"])
    salida: dict[float, float] = {}
    for _, fila in df.iterrows():
        try:
            horas = round(min(float(fila["duration"]) * dias_semana, maximo), 1)
            salida[horas] = float(fila["potential_revenue"])
        except (TypeError, ValueError):
            continue
    return salida


# =====================================================================
# 9. ADAPTADOR PARA app.py
# app.py llama src.simulator.simulate_scenarios(...) con estos 5 argumentos
# posicionales y mezcla el resultado sobre su propio fallback.
# =====================================================================

def simulate_scenarios(
    datasets: dict[str, Any],
    costo_contratacion_clp: float = 680_000.0,
    margen_bruto_pct: float = 60.0,
    aplica_subsidio: bool = True,
    modo_temporada: str = "Temporada Alta Verano (Dic - Feb)",
) -> dict[str, Any]:
    """Interfaz que consume app.py. Traduce sus argumentos al modelo real.

    ``costo_contratacion_clp`` se interpreta como el costo empresa mensual que
    la pyme tiene en mente. De ahí se deduce el sueldo bruto compatible y se
    recalcula todo con las cargas y los apoyos públicos vigentes.
    """
    es_verano = "Verano" in modo_temporada
    margen = max(min(margen_bruto_pct / 100.0, 0.85), 0.20)

    # En temporada alta el contrato a plazo fijo calza con el peak y con el
    # mínimo de 3 meses del Programa Aprendices. Fuera de temporada, indefinido.
    contrato = "plazo_fijo" if es_verano else "indefinido"
    duracion = 5 if es_verano else 12

    # El modelo no asume la jornada: la elige. ``costo_contratacion_clp`` se
    # trata como presupuesto máximo de costo empresa, y entre las jornadas que
    # caben en ese presupuesto se prefiere LA MÁS LARGA que se pague sola,
    # porque el objetivo es generar más y mejor empleo, no el costo mínimo.
    comp = comparar_jornadas(
        datasets, margen=margen, duracion_meses=duracion,
        usar_verano=es_verano, tipo_contrato=contrato,
    )
    dentro = comp[comp["costo_empresa"] <= costo_contratacion_clp]
    if dentro.empty:
        dentro = comp.nsmallest(1, "costo_empresa")
    viables = dentro[dentro["viable"]]
    # Entre las viables se prefiere la jornada más larga, pero descartando la
    # zona gris de 29-30 h cuando hay otra opción: ahí el sueldo es proporcional
    # pero el contrato ya no es de jornada parcial.
    limpias = viables[viables["regimen"] != "zona gris"]
    candidatas = limpias if not limpias.empty else viables
    elegida = (
        dentro.loc[[candidatas["jornada_h"].idxmax()]] if not candidatas.empty
        else dentro.loc[[dentro["cobertura_pct"].idxmax()]]
    ).iloc[0]

    res = simular_contratacion(
        datasets,
        jornada_h=float(elegida["jornada_h"]),
        tipo_contrato=str(elegida["contrato"]),
        duracion_meses=duracion,
        margen=margen,
        aplica_subsidio=aplica_subsidio,
        usar_verano=es_verano,
    )

    # Claves que la interfaz ya lee, más todo lo demás del modelo
    res["modo_temporada"] = modo_temporada
    res["jornada_recomendada"] = str(elegida["opcion"])
    res["presupuesto_costo_empresa_clp"] = round(costo_contratacion_clp)
    res["comparacion_jornadas"] = comp.to_dict("records")
    res["calendario"] = calendario_contratacion(datasets)
    return res


# =====================================================================
# 6. PERFILES Y MECANISMOS DE VALOR
#
# Un trabajador no siempre aporta de la misma forma. Hay tres mecanismos
# distintos y conviene no mezclarlos, porque no tienen la misma evidencia:
#
#   RECUPERACIÓN  Captura demanda que YA existe y hoy se pierde.
#                 Está MEDIDA en consultas.csv y pedidos.csv.
#                 Su valor sigue al volumen: alto en temporada alta.
#
#   GENERACIÓN    Crea demanda que hoy no existe (campañas, redes).
#                 Es un SUPUESTO: no hay forma de medirlo en el histórico.
#                 Se aplica solo sobre las categorías discrecionales.
#
#   HABILITACIÓN  Abre un canal nuevo (despacho, e-commerce).
#                 Parte MEDIDA (pedidos no retirados) y parte supuesta.
#                 Baja el margen, porque cada entrega cuesta plata.
#
# El cuello de botella cambia con la estación y por eso el perfil también:
# en verano falta quién atienda, en invierno falta a quién atender.
# =====================================================================

PERFILES: dict[str, dict[str, Any]] = {
    "ventas_digitales": {
        "nombre": "Asistente de ventas digitales y gestión de pedidos",
        "mecanismo": "recuperacion",
        "temporada_objetivo": "alta",
        "descripcion": (
            "Responde WhatsApp e Instagram en la franja 10:00-13:00 y toma encargos. "
            "El 85,3 % de las consultas sin responder viene de esos dos canales."
        ),
        "competencias": ["comunicación escrita", "atención de clientes", "redes sociales"],
    },
    "marketing_digital": {
        "nombre": "Asistente de marketing digital",
        "mecanismo": "generacion",
        "temporada_objetivo": "baja",
        "descripcion": (
            "Campañas, historias y contenido para mover las categorías discrecionales "
            "en los meses bajos, cuando sobra capacidad y falta demanda."
        ),
        "competencias": ["creación de contenido", "Instagram", "diseño básico", "copywriting"],
        # SUPUESTO, no medido: alza sobre las categorías discrecionales.
        "uplift_pct": 0.04,
        "uplift_rango": (0.02, 0.08),
    },
    "ecommerce": {
        "nombre": "Asistente de comercio electrónico",
        "mecanismo": "habilitacion",
        "temporada_objetivo": "baja",
        "descripcion": (
            "Monta y mantiene el catálogo con pago en línea, integrado a WhatsApp "
            "e Instagram. Abre la venta a clientes fuera del radio local."
        ),
        "competencias": ["catálogo digital", "medios de pago", "fotografía de producto"],
        "costo_por_entrega": 1_800,
        "uplift_encargos_pct": 0.20,
    },
    "analisis_datos": {
        "nombre": "Asistente de análisis de datos",
        "mecanismo": "eficiencia",
        "temporada_objetivo": "ambas",
        "descripcion": (
            "Ajusta la producción diaria a la demanda real por día y hora. "
            "El ahorro está en la merma, no en vender más."
        ),
        "competencias": ["Excel", "lectura de datos", "tableros"],
        "palanca": "merma",
    },
    "administrativo": {
        "nombre": "Asistente administrativo",
        "mecanismo": "eficiencia",
        "temporada_objetivo": "ambas",
        "descripcion": (
            "Libera horas del dueño en boletas, proveedores y pagos, para que "
            "vuelva a vender y producir."
        ),
        "competencias": ["organización", "documentación", "Excel"],
        "palanca": "horas_dueno",
    },
    "soporte_ti": {
        "nombre": "Asistente de soporte TI",
        "mecanismo": "eficiencia",
        "temporada_objetivo": "ambas",
        "descripcion": (
            "Mantiene punto de venta, impresoras y respaldos. En una pyme de un "
            "solo mesón la palanca es chica: el modelo lo dirá."
        ),
        "competencias": ["hardware", "software", "soporte"],
        "palanca": "continuidad_operacional",
    },
    "pedidos_despacho": {
        "nombre": "Encargado de pedidos y despacho",
        "mecanismo": "habilitacion",
        "temporada_objetivo": "baja",
        "descripcion": (
            "Consolida encargos y coordina entregas en las comunas vecinas. "
            "Resuelve los pedidos que hoy se pierden por no retiro."
        ),
        "competencias": ["organización", "manejo de pedidos", "trato con clientes"],
        "costo_por_entrega": 1_800,          # Reparto propio o courier por pedido
        "uplift_encargos_pct": 0.15,         # SUPUESTO: volumen nuevo al abrir el canal
    },
}

def categorias_discrecionales(
    datasets: dict[str, Any],
    umbral_penetracion: float = 0.70,
) -> list[str]:
    """Qué categorías puede mover una campaña, deducido de los propios datos.

    El criterio es la PENETRACIÓN: en qué porcentaje de las boletas aparece la
    categoría. Lo que va en casi todas las boletas es compra habitual y se vende
    igual se publique o no una historia; el resto es compra discrecional, que es
    donde una campaña puede empujar.

    Con un umbral de 70 % el criterio funciona en negocios distintos:
      - Panadería: el pan va en el 83,7 % de las boletas, es lo habitual.
        El resto (bollería, pastelería, comida preparada) es discrecional.
      - Pizzería: ninguna categoría llega al 70 %. Comer afuera ya es
        discrecional, y el modelo lo trata como tal.
      - Tienda de regalos: ninguna categoría es habitual. Todo es discrecional.

    Antes esta lista estaba escrita a mano con las categorías de la panadería,
    y devolvía 0 % en cualquier otro negocio sin avisar.
    """
    ventas = datasets.get("ventas", pd.DataFrame())
    if ventas.empty or "categoria" not in ventas.columns:
        return []
    if "venta_id" not in ventas.columns:
        return sorted(ventas["categoria"].dropna().unique().tolist())

    boletas = ventas["venta_id"].nunique()
    if boletas == 0:
        return []
    penetracion = (
        ventas.groupby("categoria")["venta_id"].nunique() / boletas
    )
    return sorted(penetracion[penetracion < umbral_penetracion].index.tolist())


def share_discrecional(datasets: dict[str, Any], mes: int | None = None) -> float:
    """Fracción de la venta que está en categorías sensibles a campañas."""
    ventas = datasets.get("ventas", pd.DataFrame())
    if ventas.empty or "categoria" not in ventas.columns:
        return 0.40
    discrecionales = categorias_discrecionales(datasets)
    if not discrecionales:
        return 0.40
    v = ventas
    if mes is not None:
        v = v[v["fecha"].astype(str).str[5:7] == f"{mes:02d}"]
    if v.empty:
        return 0.40
    total = float(v["total"].sum())
    disc = float(v[v["categoria"].isin(discrecionales)]["total"].sum())
    return round(disc / max(total, 1.0), 4)


def venta_base_mes(datasets: dict[str, Any], mes: int, dias_mes: int = 30) -> float:
    """Venta mensual esperada del mes calendario indicado.

    Se proyecta desde la venta diaria promedio de ese mes en el historial, para
    que un mes parcialmente registrado no subestime el mes completo.
    """
    g = _venta_diaria_por_periodo(datasets)
    if g.empty:
        return 0.0
    del_mes = g[g["mes"] == mes]
    diaria = float(del_mes["diaria"].mean()) if not del_mes.empty else float(g["diaria"].mean())
    return diaria * dias_mes


def pedidos_perdidos_mes(datasets: dict[str, Any]) -> float:
    """Venta mensual perdida en pedidos no retirados. MEDIDO en pedidos.csv.

    Es el caso que el despacho resuelve de forma directa: el cliente encargó,
    no fue a buscarlo y la venta se perdió entera.
    """
    pedidos = datasets.get("pedidos", pd.DataFrame())
    if pedidos.empty or "estado" not in pedidos.columns:
        return 0.0
    no_retirados = pedidos[pedidos["estado"] == "No retirado"]
    if no_retirados.empty:
        return 0.0
    meses = pd.to_datetime(pedidos["fecha"], errors="coerce").dt.to_period("M").nunique()
    return float(no_retirados["monto"].sum()) / max(meses, 1)


def valor_perfil(
    datasets: dict[str, Any],
    perfil_id: str,
    mes: int = 1,
    margen: float | None = None,
    captura: float | None = None,
) -> dict[str, Any]:
    """Valor mensual que aporta un perfil en un mes calendario dado.

    Separa de forma explícita qué parte del valor está medida en los datos y
    qué parte es un supuesto. ``medido_pct`` es esa proporción: es el dato más
    honesto del modelo y conviene mostrarlo en la interfaz.
    """
    if perfil_id not in PERFILES:
        raise KeyError(f"Perfil desconocido: {perfil_id}. Opciones: {list(PERFILES)}")

    perfil = PERFILES[perfil_id]
    margen = margen if margen is not None else PARAMETROS["margen_contribucion"]
    captura = captura if captura is not None else PARAMETROS["tasa_captura"]["moderado"]
    mecanismo = perfil["mecanismo"]

    dem = demanda_recuperable(datasets)
    por_mes = dem.get("recuperable_por_mes", {})
    del_mes = [v["total"] for k, v in por_mes.items() if int(k[5:7]) == mes]
    recuperable = (
        float(np.mean(del_mes)) if del_mes
        else float(dem.get("recuperable_mes_promedio", 0.0))
    )

    componentes: dict[str, dict[str, Any]] = {}
    margen_efectivo = margen
    ahorro = 0.0

    if mecanismo == "recuperacion":
        componentes["consultas_recuperadas"] = {
            "venta": round(recuperable * captura),
            "origen": "medido",
            "detalle": "Consultas sin responder y respondidas con demora.",
        }

    elif mecanismo == "generacion":
        base = venta_base_mes(datasets, mes)
        share = share_discrecional(datasets, mes)
        uplift = perfil["uplift_pct"]
        componentes["campanas_categorias_discrecionales"] = {
            "venta": round(base * share * uplift),
            "origen": "supuesto",
            "detalle": (
                f"{uplift:.0%} sobre el {share:.0%} de venta discrecional de "
                f"{MESES_ES[mes]} ({clp(base)}). Supuesto, no medido."
            ),
        }

    elif mecanismo == "habilitacion":
        ticket = float(dem.get("ticket", 9_190))
        no_retirados = pedidos_perdidos_mes(datasets)
        # El despacho resuelve los no retirados y además toma encargos nuevos
        encargos_nuevos = recuperable * captura * perfil["uplift_encargos_pct"]
        componentes["pedidos_no_retirados"] = {
            "venta": round(no_retirados),
            "origen": "medido",
            "detalle": "Pedidos encargados que el cliente nunca retiró.",
        }
        componentes["encargos_nuevos_por_despacho"] = {
            "venta": round(encargos_nuevos),
            "origen": "supuesto",
            "detalle": (
                f"{perfil['uplift_encargos_pct']:.0%} de volumen nuevo al abrir "
                "el canal de entrega. Supuesto, no medido."
            ),
        }
        # Cada entrega cuesta: el margen del canal es más bajo que el del mesón
        castigo = perfil["costo_por_entrega"] / max(ticket, 1.0)
        margen_efectivo = max(margen - castigo, 0.05)

    elif mecanismo == "eficiencia":
        # Acá el valor es AHORRO de costo, no venta adicional. Un peso ahorrado
        # es un peso completo: no se le aplica margen de contribución.
        ef = p_ef = PARAMETROS["eficiencia"]
        base = venta_base_mes(datasets, mes)
        palanca = perfil.get("palanca")

        if palanca == "merma":
            costo_insumos = base * (1 - margen)
            ahorro = costo_insumos * ef["merma_pct"] * ef["reduccion_merma_pct"]
            componentes["reduccion_de_merma"] = {
                "venta": 0,
                "ahorro": round(ahorro),
                "origen": "supuesto",
                "detalle": (
                    f"Reducir {ef['reduccion_merma_pct']:.0%} una merma supuesta de "
                    f"{ef['merma_pct']:.0%} sobre insumos de {clp(costo_insumos)}. "
                    "No hay datos de producción: es un supuesto."
                ),
            }
        elif palanca == "horas_dueno":
            ahorro = (ef["horas_liberadas_semana"] * ef["semanas_mes"]
                      * ef["valor_hora_dueno"])
            componentes["horas_del_dueno_liberadas"] = {
                "venta": 0,
                "ahorro": round(ahorro),
                "origen": "supuesto",
                "detalle": (
                    f"{ef['horas_liberadas_semana']} h/semana del dueño valoradas a "
                    f"{clp(ef['valor_hora_dueno'])}/h. Supuesto, no medido."
                ),
            }
        else:
            # Continuidad operacional: en una pyme de un solo punto de venta la
            # palanca es marginal. Se deja explícito en vez de inventarla.
            ahorro = base * 0.002
            componentes["continuidad_operacional"] = {
                "venta": 0,
                "ahorro": round(ahorro),
                "origen": "supuesto",
                "detalle": (
                    "0,2 % de la venta del mes por caídas evitadas del punto de "
                    "venta. Palanca marginal en una pyme de un solo mesón."
                ),
            }

    venta_total = sum(c["venta"] for c in componentes.values())
    ahorro_total = sum(c.get("ahorro", 0) for c in componentes.values())
    valor_bruto = venta_total + ahorro_total
    medido = sum(
        c["venta"] + c.get("ahorro", 0)
        for c in componentes.values() if c["origen"] == "medido"
    )

    return {
        "perfil_id": perfil_id,
        "perfil": perfil["nombre"],
        "mecanismo": mecanismo,
        "mes": mes,
        "mes_nombre": MESES_ES[mes],
        "venta_adicional_mes": round(venta_total),
        "ahorro_mes": round(ahorro_total),
        "margen_efectivo": round(margen_efectivo, 4),
        "margen_incremental_mes": round(venta_total * margen_efectivo + ahorro_total),
        "componentes": componentes,
        "medido_pct": round(100 * medido / max(valor_bruto, 1), 1),
        "nota_margen": (
            f"Margen castigado de {margen:.0%} a {margen_efectivo:.0%} por el "
            f"costo de cada entrega ({clp(perfil.get('costo_por_entrega', 0))})."
            if mecanismo == "habilitacion" else ""
        ),
    }


def umbral_equilibrio(
    datasets: dict[str, Any],
    perfil_id: str,
    costo_neto_mensual: float,
    mes: int = 1,
    margen: float | None = None,
) -> dict[str, Any]:
    """¿Qué tiene que pasar para que este perfil se pague solo?

    En vez de afirmar un alza de ventas que nadie midió, el modelo invierte la
    pregunta y entrega el umbral en la unidad natural de cada mecanismo:
    cuántas consultas, qué porcentaje de alza, cuántas entregas al mes.

    Así el supuesto no lo pone el modelo: lo juzga el dueño de la pyme, que es
    quien sabe si ese número es alcanzable en su negocio.
    """
    perfil = PERFILES[perfil_id]
    margen = margen if margen is not None else PARAMETROS["margen_contribucion"]
    mecanismo = perfil["mecanismo"]

    dem = demanda_recuperable(datasets)
    ticket = float(dem.get("ticket", 9_190))
    venta_necesaria = punto_equilibrio(costo_neto_mensual, margen)

    if mecanismo == "recuperacion":
        conv = max(float(dem.get("conversion_global", 0.30)), 0.01)
        consultas = venta_necesaria / (conv * ticket)
        por_mes = dem.get("recuperable_por_mes", {})
        disponibles = [
            v["fuente_a_sin_responder"] / max(conv * ticket, 1)
            for k, v in por_mes.items() if int(k[5:7]) == mes
        ]
        hay = float(np.mean(disponibles)) if disponibles else 0.0
        return {
            "unidad": "consultas recuperadas al mes",
            "umbral": round(consultas, 1),
            "disponible_hoy": round(hay, 1),
            "alcanzable": bool(hay >= consultas),
            "texto": (
                f"Necesita recuperar {consultas:.0f} consultas al mes. "
                f"En {MESES_ES[mes]} quedan {hay:.0f} sin responder."
            ),
        }

    if mecanismo == "generacion":
        base = venta_base_mes(datasets, mes)
        share = share_discrecional(datasets, mes)
        denominador = max(base * share, 1.0)
        uplift = venta_necesaria / denominador
        minimo, maximo = perfil.get("uplift_rango", (0.02, 0.08))
        return {
            "unidad": "alza % sobre las categorías discrecionales",
            "umbral": round(uplift * 100, 2),
            "base_discrecional": round(denominador),
            "alcanzable": bool(uplift <= maximo),
            "texto": (
                f"Necesita subir {uplift:.1%} las categorías discrecionales de "
                f"{MESES_ES[mes]} ({clp(denominador)} de base). Rango de referencia "
                f"para una campaña sostenida: {minimo:.0%} a {maximo:.0%}."
            ),
        }

    if mecanismo == "eficiencia":
        ef = PARAMETROS["eficiencia"]
        base = venta_base_mes(datasets, mes)
        palanca = perfil.get("palanca")
        if palanca == "merma":
            costo_insumos = max(base * (1 - margen), 1.0)
            pct = costo_neto_mensual / costo_insumos
            return {
                "unidad": "% de los insumos del mes ahorrado en merma",
                "umbral": round(pct * 100, 2),
                "base_insumos": round(costo_insumos),
                "alcanzable": bool(pct <= ef["merma_pct"]),
                "texto": (
                    f"Necesita ahorrar {pct:.1%} de los insumos de {MESES_ES[mes]} "
                    f"({clp(costo_insumos)}). La merma supuesta del rubro es "
                    f"{ef['merma_pct']:.0%}: hay que capturar {pct / ef['merma_pct']:.0%} de ella."
                ),
            }
        if palanca == "horas_dueno":
            horas = costo_neto_mensual / (ef["semanas_mes"] * ef["valor_hora_dueno"])
            return {
                "unidad": "horas del dueño liberadas por semana",
                "umbral": round(horas, 1),
                "alcanzable": bool(horas <= 20),
                "texto": (
                    f"Necesita liberar {horas:.1f} h/semana del dueño, valoradas a "
                    f"{clp(ef['valor_hora_dueno'])}/h."
                ),
            }
        pct = costo_neto_mensual / max(base, 1.0)
        return {
            "unidad": "% de la venta del mes en caídas evitadas",
            "umbral": round(pct * 100, 2),
            "alcanzable": bool(pct <= 0.002),
            "texto": (
                f"Necesita evitar pérdidas por {pct:.2%} de la venta de "
                f"{MESES_ES[mes]}. En una pyme de un mesón es poco probable."
            ),
        }

    # habilitacion
    castigo = perfil["costo_por_entrega"] / max(ticket, 1.0)
    margen_efectivo = max(margen - castigo, 0.05)
    venta_necesaria = punto_equilibrio(costo_neto_mensual, margen_efectivo)
    entregas = venta_necesaria / max(ticket, 1.0)
    no_retirados = pedidos_perdidos_mes(datasets) / max(ticket, 1.0)
    return {
        "unidad": "entregas al mes",
        "umbral": round(entregas, 1),
        "disponible_hoy": round(no_retirados, 1),
        "alcanzable": bool(entregas <= 120),
        "texto": (
            f"Necesita {entregas:.0f} entregas al mes (unas {entregas / 26:.1f} por día). "
            f"Hoy ya se pierden {no_retirados:.0f} pedidos al mes por no retiro. "
            f"El margen del canal baja de {margen:.0%} a {margen_efectivo:.0%} por el costo de reparto."
        ),
    }


def comparar_perfiles(
    datasets: dict[str, Any],
    mes: int = 1,
    jornada_h: float = 30.0,
    tipo_contrato: str = "plazo_fijo",
    edad: int = 21,
    margen: float | None = None,
    duracion_meses: int = 5,
    aplica_subsidio: bool = True,
) -> pd.DataFrame:
    """Compara los perfiles disponibles en un mes dado, con el mismo costo.

    Permite responder: en enero conviene este perfil, en julio este otro.
    """
    margen = margen if margen is not None else PARAMETROS["margen_contribucion"]
    bruto = sueldo_minimo_legal(jornada_h)
    costo = costo_empresa(bruto, tipo_contrato=tipo_contrato, jornada_h=jornada_h)
    sub = (
        elegir_subsidio(edad=edad, jornada_h=jornada_h,
                        duracion_meses=duracion_meses, sueldo_bruto=bruto)
        if aplica_subsidio else {"monto_mensual": 0, "nombre": "Sin subsidio"}
    )
    costo_neto = costo["costo_empresa_mensual"] - sub["monto_mensual"]

    filas = []
    for pid in PERFILES:
        v = valor_perfil(datasets, pid, mes=mes, margen=margen)
        u = umbral_equilibrio(datasets, pid, costo_neto, mes=mes, margen=margen)
        beneficio = v["margen_incremental_mes"] - costo_neto
        filas.append({
            "perfil": PERFILES[pid]["nombre"],
            "perfil_id": pid,
            "mecanismo": v["mecanismo"],
            "mes": MESES_ES[mes],
            "venta_adicional": v["venta_adicional_mes"],
            "margen_efectivo_pct": round(v["margen_efectivo"] * 100, 1),
            "margen_incremental": v["margen_incremental_mes"],
            "costo_neto": round(costo_neto),
            "beneficio_neto": round(beneficio),
            "medido_pct": v["medido_pct"],
            "umbral": u["umbral"],
            "umbral_unidad": u["unidad"],
            "umbral_alcanzable": u["alcanzable"],
            "viable": beneficio > 0,
        })

    df = pd.DataFrame(filas)
    # Un perfil sin evidencia no puede desplazar a uno medido solo por tener un
    # supuesto más generoso. Se ordena primero por evidencia, después por plata.
    df["evidencia"] = pd.cut(
        df["medido_pct"], bins=[-0.1, 20, 80, 100.1],
        labels=["supuesto", "mixto", "medido"],
    )
    orden_evidencia = {"medido": 0, "mixto": 1, "supuesto": 2}
    df["_orden"] = df["evidencia"].astype(str).map(orden_evidencia)
    df = (
        df.sort_values(["viable", "_orden", "beneficio_neto"], ascending=[False, True, False])
        .drop(columns="_orden")
        .reset_index(drop=True)
    )
    return df


def plan_anual(
    datasets: dict[str, Any],
    jornada_h: float = 30.0,
    edad: int = 21,
    margen: float | None = None,
    aplica_subsidio: bool = True,
) -> pd.DataFrame:
    """Qué perfil conviene cada mes del año, con el mismo presupuesto.

    Es el argumento del empleo ANUAL: si en verano conviene recuperación y en
    invierno generación o despacho, la pyme puede sostener un contrato de 12
    meses en vez de dos contratos precarios de temporada.
    """
    margen = margen if margen is not None else PARAMETROS["margen_contribucion"]
    filas = []
    for mes in range(1, 13):
        comp = comparar_perfiles(
            datasets, mes=mes, jornada_h=jornada_h, edad=edad,
            margen=margen, aplica_subsidio=aplica_subsidio,
            tipo_contrato="indefinido",
        )
        mejor = comp.iloc[0]
        filas.append({
            "mes": MESES_ES[mes],
            "mes_num": mes,
            "venta_base": round(venta_base_mes(datasets, mes)),
            "mejor_perfil": mejor["perfil"],
            "mecanismo": mejor["mecanismo"],
            "margen_incremental": mejor["margen_incremental"],
            "costo_neto": mejor["costo_neto"],
            "beneficio_neto": mejor["beneficio_neto"],
            "medido_pct": mejor["medido_pct"],
            "evidencia": str(mejor["evidencia"]),
            "umbral": mejor["umbral"],
            "umbral_unidad": mejor["umbral_unidad"],
            "viable": bool(mejor["viable"]),
        })
    return pd.DataFrame(filas)


def comparar_con_sin_subsidio(
    datasets: dict[str, Any],
    jornadas: tuple[float, ...] = (20.0, 30.0, 31.0, 42.0),
    tipo_contrato: str = "plazo_fijo",
    edad: int = 21,
    margen: float | None = None,
    duracion_meses: int = 5,
    usar_verano: bool = True,
) -> pd.DataFrame:
    """El mismo caso con y sin apoyo público, lado a lado.

    Es la tabla que responde a "¿quién sostiene esto?": muestra cuánta venta
    adicional necesita la pyme en cada caso y si el apoyo público es lo que
    mueve la decisión de 'no puedo' a 'sí puedo'.
    """
    margen = margen if margen is not None else PARAMETROS["margen_contribucion"]
    dem = demanda_recuperable(datasets)
    recuperable = (
        dem.get("recuperable_mes_verano", dem["recuperable_mes_promedio"])
        if usar_verano else dem["recuperable_mes_promedio"]
    )
    capturable = recuperable * PARAMETROS["tasa_captura"]["moderado"]

    filas = []
    for horas in jornadas:
        bruto = sueldo_minimo_legal(horas)
        costo = costo_empresa(bruto, tipo_contrato=tipo_contrato, jornada_h=horas)["costo_empresa_mensual"]
        sub = elegir_subsidio(edad=edad, jornada_h=horas,
                              duracion_meses=duracion_meses, sueldo_bruto=bruto)

        for etiqueta, monto_sub in (("Sin subsidio", 0), ("Con subsidio", sub["monto_mensual"])):
            neto = costo - monto_sub
            equilibrio = punto_equilibrio(neto, margen)
            mc = monte_carlo(recuperable, neto, margen,
                             meses_objetivo=min(duracion_meses, 6))
            filas.append({
                "jornada": f"{horas:.0f} h",
                "escenario": etiqueta,
                "sueldo_bruto": bruto,
                "costo_empresa": costo,
                "subsidio": monto_sub,
                "costo_neto": round(neto),
                "venta_equilibrio": round(equilibrio),
                "cobertura_pct": round(100 * capturable / max(equilibrio, 1), 1),
                "prob_rentable_pct": round(mc["prob_rentable"] * 100, 1),
                "viable": capturable >= equilibrio,
            })
    return pd.DataFrame(filas)


# =====================================================================
# AUTOPRUEBA: python src/simulator.py
# =====================================================================

if __name__ == "__main__":
    from pathlib import Path

    raiz = Path(__file__).resolve().parent.parent
    datos = cargar_rubro(raiz, "panaderia")
    print(f"Datos leídos desde: {carpeta_datos(raiz, 'panaderia')}")

    print("=" * 70)
    print("DEMANDA RECUPERABLE (de los datos de consultas)")
    print("=" * 70)
    d = demanda_recuperable(datos)
    print(f"Ticket por pedido:            {clp(d['ticket'])}")
    print(f"Conversión global:            {d['conversion_global']:.1%}")
    print(f"Conversión respuesta rápida:  {d['conversion_rapida']:.1%}")
    print(f"Recuperable mes promedio:     {clp(d['recuperable_mes_promedio'])}")
    print(f"Recuperable mes de verano:    {clp(d['recuperable_mes_verano'])}")

    print()
    print("=" * 70)
    print("COMPARACIÓN DE JORNADAS (verano, margen 60 %)")
    print("=" * 70)
    print(comparar_jornadas(datos).to_string(index=False))

    print()
    print("=" * 70)
    print("CALENDARIO DE CONTRATACIÓN")
    print("=" * 70)
    cal = calendario_contratacion(datos)
    print(cal["mensaje"])

    print()
    print("=" * 70)
    print("CON Y SIN APOYO PÚBLICO (temporada alta, plazo fijo)")
    print("=" * 70)
    print(comparar_con_sin_subsidio(datos).to_string(index=False))

    print()
    print("=" * 70)
    print("QUÉ PERFIL CONVIENE EN CADA TEMPORADA (part-time 20 h)")
    print("=" * 70)
    columnas = ["perfil_id", "mecanismo", "beneficio_neto", "evidencia",
                "umbral", "umbral_unidad", "viable"]
    for mes_, contrato_, dur_ in ((1, "plazo_fijo", 5), (7, "indefinido", 12)):
        print(f"\n--- {MESES_ES[mes_].upper()} ---")
        print(comparar_perfiles(datos, mes=mes_, jornada_h=20,
                               tipo_contrato=contrato_,
                               duracion_meses=dur_)[columnas].to_string(index=False))

    print()
    print("=" * 70)
    print("UMBRALES EN JULIO: qué tiene que pasar para que cada perfil se pague")
    print("=" * 70)
    bruto_ = sueldo_minimo_legal(20)
    neto_ = (costo_empresa(bruto_, "indefinido", 20)["costo_empresa_mensual"]
             - elegir_subsidio(edad=21, jornada_h=20, duracion_meses=12,
                               sueldo_bruto=bruto_)["monto_mensual"])
    for pid_ in PERFILES:
        print(f"· {PERFILES[pid_]['nombre']}")
        print(f"    {umbral_equilibrio(datos, pid_, neto_, mes=7)['texto']}")

    print()
    print("=" * 70)
    print("BOLETA DE HONORARIOS FRENTE AL CONTRATO FORMAL (28 h)")
    print("=" * 70)
    print(comparar_modalidades(datos, jornada_h=28).to_string(index=False))

    print()
    print("=" * 70)
    print("TEST DE LABORALIDAD DEL CASO CONCRETO")
    print("=" * 70)
    caso = test_laboralidad({"horario_fijo": True, "lugar_empleador": True,
                             "jefatura_directa": True, "continuidad": True})
    print(f"Atender el mesón 10-13 h en el local, bajo el dueño, todos los días:")
    print(f"  Riesgo {caso['riesgo'].upper()} · multa máxima {clp(caso['multa_maxima_clp'])}")
    print(f"  {caso['texto']}")

    print()
    print("=" * 70)
    print("EMPLEO COMPARTIDO ENTRE DOS PYMES (jornada completa)")
    print("=" * 70)
    print(empleo_compartido(datos, n_empleadores=2)["texto"])

    print()
    print("=" * 70)
    print("RIESGO DE RECALIFICACIÓN (boleta por 12 meses)")
    print("=" * 70)
    rr = riesgo_recalificacion(
        331_144, meses_prestados=12,
        indicios={"horario_fijo": True, "lugar_empleador": True,
                  "jefatura_directa": True, "continuidad": True},
        costo_contrato_neto=331_144,
        subsidio_perdido=PARAMETROS["subsidios"]["sue"]["monto_mensual"],
    )
    print(rr["texto"])

    print()
    print("=" * 70)
    print("RUTAS DE INTERMEDIACIÓN")
    print("=" * 70)
    print(rutas_intermediacion(datos)["recomendacion"])

    print()
    print("=" * 70)
    print("PLAN ANUAL (part-time 20 h indefinido, con subsidio)")
    print("=" * 70)
    plan = plan_anual(datos, jornada_h=20)
    print(plan[["mes", "venta_base", "mecanismo", "beneficio_neto",
                "evidencia", "viable"]].to_string(index=False))
    print(f"\nBeneficio neto anual: {clp(plan['beneficio_neto'].sum())} "
          f"| meses viables: {int(plan['viable'].sum())}/12")

    print()
    print("=" * 70)
    print("SIMULACIÓN: part-time 28 h, plazo fijo 5 meses, 21 años")
    print("=" * 70)
    r = simular_contratacion(datos, jornada_h=28, tipo_contrato="plazo_fijo",
                             duracion_meses=5, edad=21)
    print(f"Sueldo bruto (mínimo legal):  {clp(r['sueldo_bruto_clp'])}")
    print(f"Costo empresa:                {clp(r['costo']['costo_empresa_mensual'])}")
    print(f"Subsidio:                     {clp(r['subsidio_estimado_clp'])}  ({r['subsidio']['nombre']})")
    print(f"Costo neto mensual:           {clp(r['costo_neto_mensual_clp'])}")
    print(f"Punto de equilibrio:          {clp(r['venta_equilibrio_mensual_clp'])} de venta adicional/mes")
    print(f"Demanda recuperable:          {clp(r['demanda_recuperable_clp'])}  ({r['cobertura_equilibrio_pct']}% del equilibrio)")
    print(f"Probabilidad de rentabilidad: {r['prob_rentable']:.1%}")
    print(f"Decisión:                     {r['decision']}")
    print()
    print(r["recomendacion_financiera"])
