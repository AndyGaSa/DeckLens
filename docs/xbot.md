# Bot de menciones de DeckLens

El proceso arranca dentro de la aplicación. Usa una única instancia con un
solo trabajador, un dominio HTTPS y un disco local persistente para /app/cache.
El despliegue actual de Azure Container Apps permite dos réplicas y pierde los
datos al reemplazar el contenedor. No actives el bot allí sin resolver antes
la persistencia y la ejecución única. El ejemplo de Docker funciona en un
servidor con disco persistente detrás de un proxy HTTPS.

1. Registra una cuenta dedicada en X, identifícala como automatizada y vincula
   la cuenta responsable. Explica en la biografía que al mencionar al bot
   el mazo se publica en la galería. Comprueba las reglas de automatización,
   permisos de respuesta, precios y límites de la API de X antes de activarlo.
2. En la consola de desarrolladores habilita OAuth 1.0a con lectura y escritura
   y genera los dos tokens de usuario para la cuenta del bot después de
   conceder los permisos. Necesita GET /2/users/me, GET /2/users/:id/mentions
   y POST /2/tweets. No uses las credenciales de una cuenta personal.
3. Crea .env.xbot con permisos 600 en el servidor. Sustituye el dominio y
   rellena los cuatro secretos sin incluirlos en Git ni en el chat.

```dotenv
DECKLENS_PUBLIC_ORIGIN=https://decklens.example.org
DECKLENS_X_MODE=preview
DECKLENS_X_API_KEY=
DECKLENS_X_API_SECRET=
DECKLENS_X_ACCESS_TOKEN=
DECKLENS_X_ACCESS_SECRET=
```

4. Ejecuta `docker compose -f compose.xbot.yml up -d --build`. El volumen se
   llama decklens-data. No ejecutes otro contenedor sobre ese volumen.
   Enruta el dominio a 127.0.0.1:3000. Verifica la web y consulta
   `docker compose -f compose.xbot.yml logs -f`.
5. Tras la primera consulta, menciona al bot desde otra cuenta pública
   en una respuesta a una foto pública de un mazo. También admite citas y
   fotos propias. Para inglés añade EN. En preview se consulta X y se
   cachean las imágenes, pero la respuesta solo sale en los registros.
   Los enlaces simulados a mazos nuevos aún no existen.
6. Cambia preview a live y repite el comando de arranque. Envía una mención
   nueva tras la primera consulta. Comprueba la respuesta, cada enlace en
   una ventana privada y el TXT. Para apagarlo usa off y recrea el contenedor.

Consulta cada dos minutos, con pausa de 15 minutos ante errores HTTP de
consulta o límite de X. Cada modo ignora el historial al inicializarse.
Los límites son un intento por usuario cada cinco minutos y 100 en 24 horas.
La base local conserva el cursor y, durante la actividad, depura registros
de intentos de más de 24 horas (ID de mención, hash del autor, hora y estado).
Si la entrega queda incierta no se repite automáticamente. Los fallos de
escaneo se registran y requieren una nueva mención. La importación de fotos
usa el importador público existente de DeckLens y depende de su disponibilidad.

En live se publican los mazos admisibles en Comunidad, incluso cuando la
mención procede de alguien distinto al autor de la foto. Se aplican los
límites existentes de 20 publicaciones nuevas al día, 80 almacenadas y
90 días de antigüedad. Los enlaces pueden caducar antes por capacidad.
No se sincronizan automáticamente las eliminaciones posteriores en X.
