# HackatonSIC2026-Proof-Pitch

Desarrollo del proyecto Hackaton Samsung Innovation Campus hacia la empleabilidad joven y el apoyo a Pymes.

**Impulso Pyme** analiza el historial de ventas de una pyme, detecta dónde pierde clientes y calcula si contratar a una persona joven se paga sola. Al final entrega el perfil del cargo y el aviso laboral listo para publicar.

## Sitio web (GitHub Pages)

https://hungerforcoffe.github.io/HackatonSIC2026-Proof-Pitch/

| Archivo | Qué es |
|---|---|
| `index.html` | Landing: botones "Soy pyme/empresa/startup" y "Soy joven" + pitch |
| `empresa.html` | Elegir negocio de ejemplo (panadería, pizzería, tienda de regalos) |
| `demo.html` | Análisis del negocio: diagnóstico, predicción, simulador y perfil joven (`?dataset=`) |
| `talento.html` | Talento joven compartido entre pymes, solo trabajo remoto (`?empresa=`, `?perfil=`). Prototipo: guarda en el navegador |
| `joven.html` | Vista del joven que busca trabajo. **Prototipo visual, no guarda ni envía nada** |
| `assets/js/talento-data.js` | Perfiles y empresas **ficticios** del prototipo de talento compartido (valor hora = supuesto) |
| `assets/js/talento.js` | Lógica de talento compartido |
| `assets/css/styles.css` | Estilos. Los colores y la tipografía están en las variables de `:root` |
| `assets/js/data.js` | Resultados del pipeline. **Se genera con `exportar_web.py`, no se edita a mano** |
| `assets/js/sim.js` | Simulador y perfil, portados desde `app.py` (si cambia la fórmula allá, hay que cambiarla aquí) |
| `assets/js/demo.js` | Gráficos y lógica de la demo |

El workflow `.github/workflows/static.yml` corre los tests y publica todos los `*.html` y `assets/` en cada push a `main`. Hay que activarlo una vez en **Settings → Pages → Source: GitHub Actions**.

**Textos pendientes:** busca `TODO` (`grep -rn TODO index.html assets/`) para encontrar el equipo, el contacto, el logo y la cifra de desempleo juvenil.

**Actualizar los datos de la demo** (después de cambiar `data/` o la lógica de `app.py`):

```bash
python exportar_web.py
```

**Ver el sitio en local:**

```bash
python -m http.server 8000   # y abrir http://localhost:8000
```

## App Streamlit

```bash
pip install -r requirements.txt
streamlit run app.py
```

Sobre los datos (qué es real y qué es sintético), ver [DATOS.md](DATOS.md).
