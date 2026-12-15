# Modelo económico y simulador de contratación

Responde si a esta pyme le conviene contratar a una persona joven, con qué
jornada, bajo qué modalidad y en qué momento del año. Módulo: `src/simulator.py`.

## La pregunta que resuelve

El dueño de una pyme no deja de contratar porque no quiera. Deja de contratar
porque **no sabe si puede**. El módulo convierte esa intuición en tres números:

1. Cuánta venta adicional necesita al mes para que el sueldo se pague solo.
2. En cuántos meses recupera lo invertido.
3. Qué tan probable es que le resulte.

## Cómo se calcula

**El sueldo no se paga con la venta, se paga con el margen de contribución.**
De ahí sale la fórmula central:

```
Venta adicional de equilibrio = (Costo empresa - Subsidio) / margen de contribución
```

El costo empresa no es el sueldo del contrato. AFP y salud se descuentan *del*
trabajador; lo que la pyme paga por encima del bruto son las cargas legales
(8,3 % a 8,9 % según el tipo de contrato) más las provisiones de feriado y, en
contratos indefinidos, de indemnización. Con asignaciones, el factor es ~1,22.

Al beneficio se le aplican dos correcciones que casi siempre se omiten: una
**rampa de productividad** (40 % el primer mes, 70 % el segundo, 100 % desde el
tercero) y una **tasa de captura**, porque nadie convierte el 100 % de la
demanda detectada. Un **Monte Carlo** de 10.000 escenarios entrega la
probabilidad de que la contratación se pague, sorteando la demanda con el
WAPE de 24,49 % que midió `prediction.py`, la captura y el margen.

## Los cuatro mecanismos de valor

Un trabajador no siempre aporta igual, y sobre todo **no siempre hay la misma
evidencia**. El modelo los separa y reporta `medido_pct` por perfil:

| Mecanismo | Perfiles | Qué hace | Evidencia |
|---|---|---|---|
| Recuperación | Ventas digitales | Captura demanda que ya existe y se pierde | Medido en `consultas.csv` |
| Generación | Marketing digital | Crea demanda que hoy no existe | Supuesto |
| Habilitación | E-commerce, despacho | Abre un canal nuevo, con margen más bajo | Mixto |
| Eficiencia | Análisis de datos, administrativo, soporte TI | Ahorra costo en vez de vender | Supuesto |

En eficiencia el valor es ahorro, no venta: un peso ahorrado es un peso
completo y no se le aplica margen de contribución.

**El modelo no afirma cuánto subirán las ventas: dice cuánto tienen que subir.**
Cada perfil entrega su umbral de equilibrio en su unidad natural (consultas
recuperadas, % de alza, entregas al mes, horas del dueño liberadas). El supuesto
lo juzga el dueño de la pyme, que es quien sabe si ese número es alcanzable.
El ranking ordena primero por evidencia, para que un supuesto generoso no
desplace a un dato medido.

## Resultados sobre los datos de la panadería

**La jornada completa no se paga sola; el part-time sí.** Con margen de 60 % y
temporada alta, la demanda capturable ($608.332) cubre el 196 % del equilibrio
de una jornada de 28 h y solo el 83 % de una de 42 h.

**El umbral de las 30 horas decide la contratación.** El mínimo legal es
escalonado, no lineal: hasta 30 h es proporcional a las horas, sobre 30 h
corresponde el IMM completo. Pasar de 30 a 31 horas encarece el sueldo
$158.158 y hace caer la probabilidad de rentabilidad de 80 % a 5,7 %.

**El apoyo público mueve la decisión, no solo el costo.** En jornada de 30 h,
sin subsidio la probabilidad es 1,9 % y la pyme no contrata; con subsidio es
80 % y contrata.

**El cuello de botella cambia con la estación, y el perfil también.** En enero
la recuperación basta y sobra. En julio ya no alcanza: el umbral sube por sobre
las consultas disponibles y el valor tiene que venir de generar o ahorrar.

**Formalizar es mejor negocio que boletear.** A igual costo para la pyme, el
contrato formal le deja $60.488 más al mes al joven, porque la boleta no da
acceso ni al SUE ni al Programa Aprendices.

## Validación en tres negocios distintos

El módulo se corrió sobre los tres conjuntos de datos del equipo (panadería,
pizzería y tienda de regalos). Correr el mismo código en otro rubro destapó dos
errores que no se veían con un solo negocio:

1. **Las categorías discrecionales estaban escritas a mano** con las de la
   panadería, así que en la pizzería y en la tienda de regalos devolvían 0 % sin
   avisar, y el perfil de marketing valía cero. Ahora se deducen por penetración:
   lo que aparece en más del 70 % de las boletas es compra habitual, el resto es
   discrecional.
2. **Los meses incompletos se veían como caídas.** El filtro de "20 días o más"
   dejaba pasar un mes a medio registrar: en la pizzería, diciembre aparecía como
   el peor mes del año solo porque el historial partía el día 11. La
   estacionalidad se calcula ahora sobre la venta diaria promedio.

| | Panadería | Pizzería | Regalos |
|---|---|---|---|
| Peak | enero (1,75x) | noviembre (1,05x) | **noviembre (1,45x)** |
| Valle | julio (0,64x) | diciembre (0,91x) | **enero (0,52x)** |
| Ticket por pedido | $9.191 | $27.889 | $79.987 |
| Venta recuperable al mes | $594.461 | $1.023.660 | $2.358.182 |
| Jornada que recomienda | 20 h | 20 h | 28 h |
| Probabilidad | 80 % | 81 % | 82 % |

**La panadería y la tienda de regalos son contraestacionales entre sí.** La
panadería vive de enero y febrero y se muere en julio; la tienda de regalos vive
de noviembre y diciembre y se muere en enero. Es el caso exacto del empleo
compartido: una misma persona joven, dos empleadores con peaks complementarios y
un año completo de trabajo formal en vez de dos temporadas sueltas.

La pizzería, en cambio, casi no tiene estacionalidad mensual (1,05x entre peak y
promedio): ahí la oportunidad no está en la temporada sino en la franja horaria.

## Parámetros y fuentes

Todos en `PARAMETROS`, al inicio del módulo, con su fuente comentada.

| Parámetro | Valor | Fuente |
|---|---|---|
| Ingreso Mínimo Mensual | $553.553 desde 1-may-2026 | Ley 21.830; Dictamen DT 307/28 |
| Jornada ordinaria máxima | 42 h desde 26-abr-2026 | Ley 21.561 |
| Umbral del mínimo proporcional | 30 h | Art. 44 CdT; Dictamen DT 827/48 |
| Aporte previsional del empleador | 3,5 % (gradual a 8,5 % en 2033) | Ley 21.735 |
| Seguro de cesantía | 2,4 % indefinido / 3,0 % plazo fijo | Código del Trabajo |
| Mutual + SANNA | 0,90 % + 0,03 % | Ley 16.744; Ley 21.063 |
| Programa Aprendices | 50 % de un IMM, 3 a 12 meses, menores de 25 | SENCE, ficha de diseño 2026 |
| Subsidio Unificado al Empleo | $132.250/mes al empleador | Ley 21.808, vigente 1-oct-2026 |
| Retención de honorarios | 15,25 % en 2026 | SII, Ley 21.133 |

### Reglas que condicionan el modelo

- **Aprendices exige pagar al menos un IMM completo**, aunque la jornada sea
  menor, y no se prorratea por horas. Es incompatible con el mínimo proporcional
  de una jornada parcial: o se paga proporcional y se usa el SUE, o se paga un
  IMM completo y se usa Aprendices.
- **Entre 29 y 30 horas hay una zona gris**: el sueldo se paga proporcional,
  pero el contrato supera los 2/3 de la jornada ordinaria y ya no califica como
  jornada parcial del Art. 40 bis. El modelo la marca y no la recomienda.

### Pendientes de verificación

- Si la bonificación de Aprendices se prorratea por jornada parcial.
- El valor de la UTM de diciembre de 2026 (se usa $72.000).
- Si el subsidio se percibe por cada contrato o es uno por trabajador, lo que
  afecta el cálculo del empleo compartido.

## Boleta de honorarios y riesgo de recalificación

El módulo distingue honorarios legítimos de empleo encubierto con un test de
cinco indicios de subordinación: horario fijo, local del empleador, jefatura
directa, continuidad y exclusividad. Con tres o más, para efectos del modelo es
una relación laboral y no se cotiza como alternativa.

El caso de atender el mesón de 10 a 13 en el local y bajo el dueño presenta
cuatro de los cinco indicios. La exposición por 12 meses de prestación es de
**$5.612.654**: $4.320.000 de multa (60 UTM), $1.062.177 de cotizaciones
retroactivas y $230.476 de feriado adeudado. Y el ahorro mensual es **negativo
en $132.250**, porque la boleta deja fuera el subsidio: boletear cuesta plata
antes de cualquier multa.

## Empleo compartido entre pymes

Una sola pyme necesita $730.525 de venta adicional al mes para sostener una
jornada completa y puede capturar $608.332. Repartida entre dos pymes, cada una
necesita $365.262 y alcanza. Hay dos formas de organizarlo, y la diferencia
legal es sustantiva:

- **Ruta A, dos contratos part-time.** Cada pyme contrata su fracción. La
  plataforma orienta, calcula y ayuda con el trámite del apoyo público, pero el
  empleador es la pyme. Sin registro, sin garantía y sin responsabilidad
  laboral para la plataforma. Dos contratos proporcionales de media jornada
  suman exactamente un IMM completo, porque el prorrateo es lineal.
- **Ruta B, suministro de trabajadores.** La plataforma es la empleadora y
  provee la persona a las pymes usuarias. Es una Empresa de Servicios
  Transitorios bajo la Ley 20.123: exige inscripción en el registro de la
  Dirección del Trabajo y constituir garantía, y operar sin cumplirlo arriesga
  multas de 80 a 500 UTM. La ley fija además causales tasadas y plazos máximos
  (Código del Trabajo, arts. 183-A y siguientes).

**Para el prototipo rige la ruta A.** Si se menciona la ruta B en el pitch, hay
que decir que es un modelo de negocio distinto y que requiere ser EST.

## Interfaz

`simulate_scenarios(datasets, costo, margen_pct, aplica_subsidio, modo)` es lo
que consume `app.py`. Trata el costo como presupuesto máximo y **elige** la
jornada: entre las que caben en el presupuesto prefiere la más larga que se
pague sola, descartando la zona gris, porque el objetivo es generar más y mejor
empleo, no el costo mínimo.

Funciones principales: `simular_contratacion`, `comparar_jornadas`,
`comparar_perfiles`, `comparar_modalidades`, `comparar_con_sin_subsidio`,
`plan_anual`, `calendario_contratacion`, `empleo_compartido`,
`rutas_intermediacion`, `riesgo_recalificacion`, `umbral_equilibrio`.

## Limitaciones

Los datos de consultas, pedidos y clientes son sintéticos, y las ventas provienen
de una panadería francesa con fechas corridas. Las relaciones entre tiempo de
respuesta y conversión son escenarios, no efectos causales comprobados. Los
mecanismos de generación y eficiencia no tienen respaldo en los datos y por eso
se reportan como supuestos con su umbral de equilibrio explícito.

## Cómo correrlo

```
.venv/bin/python src/simulator.py
.venv/bin/python -m pytest tests/ -q
```
