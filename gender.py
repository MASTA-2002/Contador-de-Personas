"""Compatibilidad: el análisis de género vive ahora en ``analisis.py``.

Se mantiene este módulo para no romper imports antiguos. Devuelve 'Man'/'Woman'
como la versión original.
"""

from analisis import detectar_genero  # noqa: F401  (reexport)
