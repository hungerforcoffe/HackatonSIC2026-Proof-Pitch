"""Deja la raíz del repositorio en sys.path para pytest.

Sin este archivo, `pytest` recorre tests/ e inserta esa carpeta en sys.path,
pero no la raíz, así que `from app import ...` y `from src import ...` fallan
con ModuleNotFoundError al recolectar.

Localmente no se notaba porque `python -m pytest` agrega el directorio actual
por su cuenta. El CI corre `pytest` pelado, que no lo hace: por eso el workflow
venía fallando en «Install dependencies and run integration tests».

La sola presencia de este archivo en la raíz ya basta para que pytest la trate
como rootdir y la agregue; el insert explícito lo deja a prueba de cambios en
el modo de importación.
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
