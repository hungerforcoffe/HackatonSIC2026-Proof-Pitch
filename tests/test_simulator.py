"""Pruebas del modelo económico (src/simulator.py).

Verifican dos cosas:
  1. Que la matemática sea coherente (el punto de equilibrio, el costo, la rampa).
  2. Que el contrato con app.py no se rompa: las claves que lee la interfaz.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src import simulator as sim

RAIZ = Path(__file__).resolve().parent.parent

# Claves que app.py lee del resultado. Si alguna falta, la interfaz se cae.
CLAVES_UI = [
    "costo_neto_mensual_clp",
    "subsidio_estimado_clp",
    "margen_supuesto_pct",
    "modo_temporada",
    "escenarios",
    "recomendacion_financiera",
]
CLAVES_ESCENARIO = [
    "ventas_extra_brutas_clp",
    "ingreso_adicional_clp",
    "ahorro_operativo_clp",
    "beneficio_neto_clp",
    "roi_pct",
    "payback_meses",
]


@pytest.fixture(scope="module")
def datos() -> dict[str, pd.DataFrame]:
    """Datos de la panadería, estén donde estén en el árbol del repositorio."""
    return sim.cargar_rubro(RAIZ, "panaderia")


@pytest.fixture(scope="module")
def datos_por_rubro() -> dict[str, dict[str, pd.DataFrame]]:
    """Los rubros que estén disponibles en el repositorio."""
    salida = {}
    for rubro in sim.RUBROS:
        try:
            salida[rubro] = sim.cargar_rubro(RAIZ, rubro)
        except FileNotFoundError:
            continue
    return salida


# ---------------------------------------------------------------- costo

def test_sueldo_minimo_proporcional_a_la_jornada():
    completa = sim.sueldo_minimo_legal(42)
    media = sim.sueldo_minimo_legal(21)
    assert completa == sim.PARAMETROS["imm"]
    assert media == pytest.approx(completa / 2, rel=0.01)


def test_el_minimo_salta_pasadas_las_30_horas():
    """Art. 44 CdT y Dictamen DT 827/48: sobre 30 h corresponde el mínimo completo."""
    assert sim.sueldo_minimo_legal(30) < sim.PARAMETROS["imm"]
    assert sim.sueldo_minimo_legal(31) == sim.PARAMETROS["imm"]
    assert sim.sueldo_minimo_legal(35) == sim.PARAMETROS["imm"]
    salto = sim.sueldo_minimo_legal(31) - sim.sueldo_minimo_legal(30)
    assert salto > 100_000   # una hora más cuesta más de cien mil pesos


def test_el_minimo_no_es_lineal_en_el_umbral():
    """Entre 31 y 42 h el mínimo no cambia: no tiene sentido pactar 35 h."""
    assert sim.sueldo_minimo_legal(31) == sim.sueldo_minimo_legal(42)


def test_zona_gris_entre_29_y_30_horas():
    """Proporcional para la DT, pero ya no es jornada parcial del Art. 40 bis."""
    assert sim.regimen_jornada(28)["regimen"] == "jornada parcial"
    assert sim.regimen_jornada(30)["zona_gris"] is True
    assert sim.regimen_jornada(42)["regimen"] == "jornada completa"


def test_flag_imm_proporcional_desactiva_el_prorrateo():
    original = sim.PARAMETROS["imm_proporcional"]
    try:
        sim.PARAMETROS["imm_proporcional"] = False
        assert sim.sueldo_minimo_legal(20) == sim.PARAMETROS["imm"]
    finally:
        sim.PARAMETROS["imm_proporcional"] = original


def test_jornada_completa_nunca_baja_del_imm():
    assert sim.sueldo_minimo_legal(60) == sim.PARAMETROS["imm"]


def test_plazo_fijo_cuesta_menos_que_indefinido():
    """No provisiona indemnización, aunque pague más seguro de cesantía."""
    bruto = 500_000
    pf = sim.costo_empresa(bruto, "plazo_fijo", 42)["costo_empresa_mensual"]
    ind = sim.costo_empresa(bruto, "indefinido", 42)["costo_empresa_mensual"]
    assert pf < ind


def test_costo_empresa_supera_al_bruto():
    c = sim.costo_empresa(500_000, "indefinido", 42)
    assert c["costo_empresa_mensual"] > 500_000
    assert 1.15 < c["factor_sobre_bruto"] < 1.40


# ------------------------------------------------------------ subsidios

def test_aprendices_exige_un_imm_completo():
    """El contrato de aprendizaje no admite el mínimo proporcional de jornada parcial."""
    imm = sim.PARAMETROS["imm"]
    bajo = sim.elegir_subsidio(edad=21, duracion_meses=3, sueldo_bruto=400_000)
    pleno = sim.elegir_subsidio(edad=21, duracion_meses=3, sueldo_bruto=imm)
    assert "Aprendices" not in bajo["nombre"]
    assert "Aprendices" in pleno["nombre"]
    assert pleno["monto_mensual"] > bajo["monto_mensual"]


def test_el_descarte_de_aprendices_explica_el_piso():
    s = sim.elegir_subsidio(edad=21, duracion_meses=3, sueldo_bruto=400_000)
    assert any("IMM completo" in d for d in s["descartados"])


def test_part_time_proporcional_cae_en_el_sue():
    bruto = sim.sueldo_minimo_legal(28)
    s = sim.elegir_subsidio(edad=21, jornada_h=28, duracion_meses=5, sueldo_bruto=bruto)
    assert "SUE" in s["nombre"]
    assert s["monto_mensual"] == sim.PARAMETROS["subsidios"]["sue"]["monto_mensual"]


def test_sin_subsidio_si_supera_la_edad():
    s = sim.elegir_subsidio(edad=30, duracion_meses=6, sueldo_bruto=400_000)
    assert s["monto_mensual"] == 0


# -------------------------------------------------------------- modelo

def test_punto_de_equilibrio():
    """ΔV* = costo neto / margen."""
    assert sim.punto_equilibrio(300_000, 0.60) == pytest.approx(500_000)


def test_el_subsidio_baja_el_punto_de_equilibrio(datos):
    con = sim.simular_contratacion(datos, aplica_subsidio=True)
    sin = sim.simular_contratacion(datos, aplica_subsidio=False)
    assert con["venta_equilibrio_mensual_clp"] < sin["venta_equilibrio_mensual_clp"]


def test_la_rampa_hace_negativo_el_primer_mes():
    df = sim.flujo_acumulado(1_000_000, 400_000, 0.60, meses=6, costo_inicial=250_000)
    assert df.loc[df["mes"] == 1, "acumulado"].iloc[0] < 0
    assert df.loc[df["mes"] == 1, "productividad"].iloc[0] == 0.40
    assert df["acumulado"].iloc[-1] > 0


def test_monte_carlo_devuelve_probabilidad_valida():
    mc = sim.monte_carlo(1_000_000, 200_000, 0.60)
    assert 0.0 <= mc["prob_rentable"] <= 1.0
    assert mc["beneficio_p10"] <= mc["beneficio_mediano"] <= mc["beneficio_p90"]


def test_monte_carlo_es_reproducible():
    a = sim.monte_carlo(1_000_000, 200_000, 0.60, semilla=7)
    b = sim.monte_carlo(1_000_000, 200_000, 0.60, semilla=7)
    assert a["prob_rentable"] == b["prob_rentable"]


def test_demanda_recuperable_usa_los_datos(datos):
    d = sim.demanda_recuperable(datos)
    assert d["disponible"] is True
    # Responder rápido convierte mejor que el promedio
    assert d["conversion_rapida"] > d["conversion_global"]
    # El verano pierde más venta que el mes promedio
    assert d["recuperable_mes_verano"] > d["recuperable_mes_promedio"]


def test_enero_es_el_peak(datos):
    idx = sim.indice_estacional(datos)
    assert idx[1] > 1.5
    assert idx[1] == max(idx.values())


def test_calendario_planifica_antes_del_peak(datos):
    cal = sim.calendario_contratacion(datos, fecha_referencia="2026-09-01")
    assert cal["fecha_postular_subsidio"] < cal["fecha_inicio_contrato"]
    assert cal["fecha_publicar_aviso"] <= cal["fecha_inicio_contrato"]
    assert "enero" in cal["mes_peak"]


def test_part_time_tiene_menor_equilibrio_que_jornada_completa(datos):
    df = sim.comparar_jornadas(datos)
    pt = df[df["opcion"] == "Part-time 30 h"]["venta_equilibrio"].iloc[0]
    jc = df[df["opcion"] == "Jornada completa 42 h"]["venta_equilibrio"].iloc[0]
    assert pt < jc


# ------------------------------------------------- contrato con app.py

def test_simulate_scenarios_entrega_las_claves_de_la_interfaz(datos):
    """app.py llama con 5 argumentos posicionales. No cambiar la firma."""
    res = sim.simulate_scenarios(
        datos, 680_000.0, 60.0, True, "Temporada Alta Verano (Dic - Feb)"
    )
    for clave in CLAVES_UI:
        assert clave in res, f"falta la clave {clave} que lee app.py"
    for nombre in ("pesimista", "moderado", "optimista"):
        assert nombre in res["escenarios"]
        for clave in CLAVES_ESCENARIO:
            assert clave in res["escenarios"][nombre], f"falta {clave} en {nombre}"


def test_los_escenarios_estan_ordenados(datos):
    res = sim.simulate_scenarios(datos)
    e = res["escenarios"]
    assert (
        e["pesimista"]["beneficio_neto_clp"]
        < e["moderado"]["beneficio_neto_clp"]
        < e["optimista"]["beneficio_neto_clp"]
    )


def test_modo_baja_temporada_tambien_corre(datos):
    res = sim.simulate_scenarios(datos, 680_000.0, 60.0, True, "Baja Temporada")
    assert res["modo_temporada"] == "Baja Temporada"
    assert res["costo_neto_mensual_clp"] > 0


# ---------------------------------------- perfiles y mecanismos de valor

def test_cada_perfil_declara_su_mecanismo():
    mecanismos = {p["mecanismo"] for p in sim.PERFILES.values()}
    assert mecanismos == {"recuperacion", "generacion", "habilitacion", "eficiencia"}


def test_estan_las_seis_areas_del_equipo():
    """marketing, ventas, análisis de datos, soporte TI, administración, e-commerce."""
    assert len(sim.PERFILES) == 7
    for pid in ("marketing_digital", "ventas_digitales", "analisis_datos",
                "soporte_ti", "administrativo", "ecommerce", "pedidos_despacho"):
        assert pid in sim.PERFILES


def test_la_eficiencia_ahorra_en_vez_de_vender(datos):
    """Un peso ahorrado es un peso: no se le aplica margen de contribución."""
    v = sim.valor_perfil(datos, "analisis_datos", mes=1)
    assert v["venta_adicional_mes"] == 0
    assert v["ahorro_mes"] > 0
    assert v["margen_incremental_mes"] == v["ahorro_mes"]


def test_soporte_ti_es_marginal_en_esta_pyme(datos):
    """El modelo debe poder decir que un perfil no aplica."""
    df = sim.comparar_perfiles(datos, mes=1, jornada_h=20)
    ti = df[df["perfil_id"] == "soporte_ti"].iloc[0]
    assert not ti["viable"]


def test_recuperacion_esta_medida_y_generacion_no(datos):
    """La diferencia de evidencia entre mecanismos es el dato más honesto."""
    rec = sim.valor_perfil(datos, "ventas_digitales", mes=1)
    gen = sim.valor_perfil(datos, "marketing_digital", mes=1)
    assert rec["medido_pct"] == 100.0
    assert gen["medido_pct"] == 0.0


def test_el_despacho_castiga_el_margen(datos):
    """Cada entrega cuesta: el canal no puede valorarse al margen del mesón."""
    base = sim.PARAMETROS["margen_contribucion"]
    desp = sim.valor_perfil(datos, "pedidos_despacho", mes=1, margen=base)
    assert desp["margen_efectivo"] < base
    assert desp["nota_margen"]


def test_perfil_desconocido_falla_claro(datos):
    with pytest.raises(KeyError):
        sim.valor_perfil(datos, "astronauta", mes=1)


def test_pedidos_no_retirados_salen_de_los_datos(datos):
    assert sim.pedidos_perdidos_mes(datos) > 0


def test_share_discrecional_excluye_el_pan(datos):
    """El pan va en el 83,7 % de las boletas: es compra habitual, no discrecional."""
    assert "Pan" not in sim.categorias_discrecionales(datos)
    assert "Pastelería" in sim.categorias_discrecionales(datos)
    share = sim.share_discrecional(datos, mes=1)
    assert 0.20 < share < 0.75


def test_las_categorias_discrecionales_salen_del_dato_no_de_una_lista(datos):
    """Un negocio sin categorías de panadería no puede devolver 0 % en silencio."""
    otro = {"ventas": pd.DataFrame({
        "venta_id": [1, 1, 2, 3, 4, 5],
        "fecha": ["2026-01-05"] * 6,
        "categoria": ["Pizza", "Bebida", "Pizza", "Pizza", "Bebida", "Pizza"],
        "total": [10000, 2000, 12000, 9000, 1500, 11000],
    })}
    disc = sim.categorias_discrecionales(otro)
    assert disc, "no debe quedar vacío en un negocio con otras categorías"
    assert sim.share_discrecional(otro) > 0


# ------------------------------------------------ umbrales de equilibrio

def test_umbral_recuperacion_se_expresa_en_consultas(datos):
    u = sim.umbral_equilibrio(datos, "ventas_digitales", 200_000, mes=1)
    assert "consultas" in u["unidad"]
    assert u["umbral"] > 0


def test_umbral_generacion_se_expresa_en_porcentaje(datos):
    u = sim.umbral_equilibrio(datos, "marketing_digital", 200_000, mes=7)
    assert "%" in u["unidad"]
    assert 0 < u["umbral"] < 100


def test_umbral_baja_si_baja_el_costo(datos):
    caro = sim.umbral_equilibrio(datos, "ventas_digitales", 400_000, mes=1)["umbral"]
    barato = sim.umbral_equilibrio(datos, "ventas_digitales", 100_000, mes=1)["umbral"]
    assert barato < caro


def test_en_julio_la_recuperacion_sola_no_alcanza(datos):
    """Hallazgo central: en el valle hay que cambiar de mecanismo."""
    bruto = sim.sueldo_minimo_legal(20)
    costo = sim.costo_empresa(bruto, "indefinido", 20)["costo_empresa_mensual"]
    sub = sim.elegir_subsidio(edad=21, jornada_h=20, duracion_meses=12,
                              sueldo_bruto=bruto)["monto_mensual"]
    u = sim.umbral_equilibrio(datos, "ventas_digitales", costo - sub, mes=7)
    assert u["umbral"] > u["disponible_hoy"]


# ---------------------------------------------------- ranking y plan anual

def test_el_ranking_no_deja_que_un_supuesto_desplace_a_lo_medido(datos):
    """Entre dos perfiles viables, primero va el que tiene evidencia."""
    df = sim.comparar_perfiles(datos, mes=1, jornada_h=20)
    viables = df[df["viable"]]
    assert len(viables) >= 2
    assert viables.iloc[0]["evidencia"] == "medido"


def test_plan_anual_cubre_los_doce_meses(datos):
    pa = sim.plan_anual(datos, jornada_h=20)
    assert len(pa) == 12
    assert set(pa["mes_num"]) == set(range(1, 13))
    assert pa["venta_base"].iloc[0] > pa["venta_base"].iloc[6]   # enero > julio


# ------------------------------------------------------ con y sin subsidio

def test_el_subsidio_cambia_el_veredicto_en_28_horas(datos):
    """El argumento de política pública: el apoyo mueve el 'no puedo' a 'sí puedo'."""
    df = sim.comparar_con_sin_subsidio(datos, jornadas=(30.0,))
    sin = df[df["escenario"] == "Sin subsidio"].iloc[0]
    con = df[df["escenario"] == "Con subsidio"].iloc[0]
    assert not sin["viable"]
    assert con["viable"]
    assert con["venta_equilibrio"] < sin["venta_equilibrio"]


def test_con_sin_subsidio_entrega_ambos_escenarios_por_jornada(datos):
    df = sim.comparar_con_sin_subsidio(datos, jornadas=(20.0, 30.0, 42.0))
    assert len(df) == 6
    assert set(df["escenario"]) == {"Sin subsidio", "Con subsidio"}



# --------------------------------------- boleta de honorarios y laboralidad

def test_servicio_puntual_admite_honorarios():
    t = sim.test_laboralidad({"continuidad": False})
    assert t["riesgo"] == "bajo"
    assert t["apto_para_honorarios"] is True


def test_el_caso_de_la_panaderia_es_empleo_no_honorarios():
    """Atender el mesón 10-13 h en el local y bajo el dueño es subordinación."""
    t = sim.test_laboralidad({
        "horario_fijo": True,
        "lugar_empleador": True,
        "jefatura_directa": True,
        "continuidad": True,
    })
    assert t["riesgo"] == "alto"
    assert t["apto_para_honorarios"] is False
    assert t["n_indicios"] == 4


def test_dos_indicios_ya_son_zona_de_riesgo():
    t = sim.test_laboralidad({"horario_fijo": True, "lugar_empleador": True})
    assert t["riesgo"] == "medio"
    assert t["apto_para_honorarios"] is False


def test_indicios_desconocidos_se_ignoran():
    t = sim.test_laboralidad({"usa_delantal": True, "horario_fijo": True})
    assert t["n_indicios"] == 1


def test_la_retencion_sale_del_prestador_no_de_la_pyme():
    h = sim.costo_honorarios(500_000)
    assert h["costo_empresa_mensual"] == 500_000
    assert h["liquido_prestador"] < 500_000
    assert h["retencion_pct"] == 0.1525
    assert h["subsidio_disponible"] == 0


def test_honorarios_no_dan_acceso_a_subsidio(datos):
    df = sim.comparar_modalidades(datos)
    boleta = df[df["modalidad"].str.contains("honorarios")].iloc[0]
    assert boleta["subsidio"] == 0
    assert boleta["protecciones"] == "ninguna"


def test_a_igual_costo_el_contrato_le_da_mas_al_joven(datos):
    """Con el apoyo público vigente, formalizar no es más caro: es mejor negocio."""
    df = sim.comparar_modalidades(datos)
    boleta = df[df["modalidad"].str.contains("honorarios")].iloc[0]
    contratos = df[~df["modalidad"].str.contains("honorarios")]
    mejor = contratos.loc[contratos["recibe_liquido"].idxmax()]
    assert mejor["recibe_liquido"] > boleta["recibe_liquido"]


# ------------------------------------------------------- empleo compartido

def test_compartir_el_empleo_hace_viable_la_jornada_completa(datos):
    ec = sim.empleo_compartido(datos, n_empleadores=2)
    assert ec["viable_en_solitario"] is False
    assert ec["viable_compartido"] is True
    assert ec["costo_neto_por_empleador"] < ec["costo_neto_total"]


def test_el_empleo_compartido_paga_un_imm_completo(datos):
    ec = sim.empleo_compartido(datos, n_empleadores=2, jornada_h=42)
    assert ec["sueldo_bruto"] == sim.PARAMETROS["imm"]
    assert "Aprendices" not in str(ec.get("subsidio", ""))  # es un monto, no un nombre
    assert ec["subsidio"] > 0


# --------------------------------------------- error del pronóstico (WAPE)

def test_el_monte_carlo_usa_el_wape_medido():
    """WAPE 24,49 % de results/model_comparison.csv (Random Forest)."""
    assert sim.PARAMETROS["error_pronostico_wape"] == pytest.approx(0.2449)
    mc = sim.monte_carlo(1_000_000, 200_000, 0.60)
    assert 0.0 <= mc["prob_rentable"] <= 1.0


def test_mas_error_de_pronostico_baja_la_probabilidad():
    cierto = sim.monte_carlo(900_000, 300_000, 0.60, error_std_pct=0.05)
    incierto = sim.monte_carlo(900_000, 300_000, 0.60, error_std_pct=0.60)
    assert cierto["beneficio_p90"] - cierto["beneficio_p10"] < \
           incierto["beneficio_p90"] - incierto["beneficio_p10"]


# ------------------------------------ riesgo de recalificación (multas)

def test_la_exposicion_suma_multa_cotizaciones_y_feriado():
    r = sim.riesgo_recalificacion(400_000, meses_prestados=12)
    assert r["multa_clp"] > 0
    assert r["cotizaciones_retroactivas_clp"] > 0
    assert r["feriado_adeudado_clp"] > 0
    assert r["exposicion_total_clp"] == pytest.approx(
        r["multa_clp"] + r["cotizaciones_retroactivas_clp"] + r["feriado_adeudado_clp"],
        rel=0.01,
    )


def test_la_exposicion_crece_con_los_meses():
    corto = sim.riesgo_recalificacion(400_000, meses_prestados=3)
    largo = sim.riesgo_recalificacion(400_000, meses_prestados=24)
    assert largo["exposicion_total_clp"] > corto["exposicion_total_clp"]
    assert largo["multa_clp"] == corto["multa_clp"]   # la multa es un tope fijo


def test_la_multa_es_de_60_utm():
    r = sim.riesgo_recalificacion(400_000)
    assert r["multa_utm"] == 60
    assert r["multa_clp"] == 60 * sim.PARAMETROS["honorarios"]["utm"]


def test_sin_subsidio_el_ahorro_de_boletear_es_negativo():
    """Boletear cuesta plata antes de cualquier multa: deja fuera el subsidio."""
    r = sim.riesgo_recalificacion(
        331_144, meses_prestados=12,
        costo_contrato_neto=331_144,
        subsidio_perdido=sim.PARAMETROS["subsidios"]["sue"]["monto_mensual"],
    )
    assert r["ahorro_mensual_clp"] < 0
    assert r["meses_de_ahorro_que_borra_la_multa"] is None


# ------------------------------------------- rutas de intermediación

def test_la_ruta_segura_no_hace_empleadora_a_la_plataforma(datos):
    r = sim.rutas_intermediacion(datos)
    a = r["ruta_a_contratos_separados"]
    assert a["la_plataforma_es_empleadora"] is False
    assert a["exige_registro_dt"] is False


def test_la_ruta_de_suministro_exige_registro(datos):
    r = sim.rutas_intermediacion(datos)
    b = r["ruta_b_servicios_transitorios"]
    assert b["la_plataforma_es_empleadora"] is True
    assert b["exige_registro_dt"] is True
    assert "EST" in b["empleador"] or "Servicios Transitorios" in b["empleador"]


def test_dos_medias_jornadas_suman_un_imm(datos):
    """El prorrateo es lineal: 2 x 21 h proporcionales = 1 IMM completo."""
    r = sim.rutas_intermediacion(datos, jornada_h=42, n_pymes=2)
    a = r["ruta_a_contratos_separados"]
    assert a["sueldo_bruto_total_del_joven"] == pytest.approx(
        sim.PARAMETROS["imm"], rel=0.01
    )


# ------------------------- enganche con el optimizador de prediction.py

def test_el_plan_de_jornadas_tolera_que_falten_los_archivos(tmp_path):
    plan = sim.cargar_plan_jornadas(tmp_path)
    assert plan["schedule_results"] is None
    assert len(plan["faltantes"]) == 5
    assert plan["disponibles"] == []


def test_jornadas_por_defecto_cuando_no_hay_optimizador():
    jornadas = sim.jornadas_candidatas(None)
    assert 20.0 in jornadas and 30.0 in jornadas
    assert float(sim.PARAMETROS["jornada_ordinaria_h"]) in jornadas


def test_jornadas_salen_del_optimizador_si_existe():
    """prediction.py entrega ventanas diarias; se vuelven jornada semanal."""
    plan = {"schedule_results": pd.DataFrame(
        {"duration": [1.0, 2.0, 3.0], "coverage_pct": [23.0, 39.6, 55.2]}
    )}
    assert sim.jornadas_candidatas(plan, dias_semana=6) == [6.0, 12.0, 18.0]


def test_el_ingreso_potencial_se_indexa_por_jornada_semanal():
    plan = {"monthly_schedules": pd.DataFrame(
        {"duration": [3.0, 5.0], "potential_revenue": [154_501.9, 206_002.5]}
    )}
    ip = sim.ingreso_potencial_por_jornada(plan, dias_semana=6)
    assert ip[18.0] == pytest.approx(154_501.9)
    assert ip[30.0] == pytest.approx(206_002.5)



# ------------------------------------ el modelo corre en cualquier rubro

def test_los_datos_se_encuentran_donde_sea_que_esten():
    """main reorganizó los CSV en data/<rubro>/; el resolver debe seguirlos."""
    carpeta = sim.carpeta_datos(RAIZ, "panaderia")
    assert (carpeta / "ventas.csv").exists()


def test_rubro_inexistente_falla_con_mensaje_util(tmp_path):
    with pytest.raises(FileNotFoundError) as e:
        sim.carpeta_datos(tmp_path, "panaderia")
    assert "Busqué en" in str(e.value)


def test_el_modelo_corre_en_todos_los_rubros_disponibles(datos_por_rubro):
    """Un negocio distinto no puede devolver cero en silencio."""
    assert datos_por_rubro, "no se encontró ningún rubro"
    for rubro, d in datos_por_rubro.items():
        disc = sim.categorias_discrecionales(d)
        assert disc, f"{rubro}: ninguna categoría discrecional"
        assert sim.share_discrecional(d) > 0, f"{rubro}: share discrecional en 0"

        idx = sim.indice_estacional(d)
        assert len(idx) == 12 and max(idx.values()) > 0

        r = sim.simulate_scenarios(d)
        assert r["costo_neto_mensual_clp"] > 0
        assert r["venta_equilibrio_mensual_clp"] > 0
        assert r["decision"] in ("contratar", "contratar_acotado", "aun_no")
        assert 0.0 <= r["prob_rentable"] <= 1.0