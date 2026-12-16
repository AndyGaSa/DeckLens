# V17 · Multiplicadores a la derecha del número

Caso de desarrollo [BountyLog, imagen 2](https://x.com/nambanain/status/2132985272514076858/photo/2). Gunko.txt transcribe manualmente el líder y las 15 casillas, incluidas las cinco copias legales de OP18-093. El programa de producción no usa esta lista.

En V16 la API de Oracle devolvía 14 cartas más el líder, con una omisión y 12 cantidades erróneas. V17 reconoce tanto 4x como ×4. Estima la separación entre filas para ajustar el recorte de los códigos. Si el OCR duplica un código o da uno inexistente, una coincidencia visual fuerte conserva su identidad y permite leer la cantidad de la propia casilla.

Reproducción desde la raíz con el índice instalado

    PYTHONPATH=. python tools/bounty-v17/check.py cache/posts/2132985272514076858-1.jpg
    PYTHONPATH=. python -m unittest discover -s tests

La columna total incluye al líder. La primera fila es la foto recuperada de X sin otra compresión. Las tres restantes son copias de la misma imagen, no mazos independientes. Se mantuvieron los resultados en las 12 réplicas de Luffy y los 31 controles históricos con detecciones en caché.

En el primer despliegue, solo con DejaVu, Oracle se abstuvo en el 3 de OP18-088. Se reprodujo localmente con el juego de fuentes restringido. Open Sans resolvió el problema localmente pero la producción seguía en 48 cartas. El ajuste final mantiene el contenedor inicial y exige dos aperturas a la izquierda sin huecos cerrados cuando el 3 supera por poco al 8. Se mantiene la votación multiumbral.
