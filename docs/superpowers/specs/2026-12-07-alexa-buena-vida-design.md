# Alexa "Buena Vida": anotar pendientes por voz - diseno

Fecha: 2026-12-07. Pedido por Francisco. Parte de la APP IDEAL (ASISTENTE V2/PLAN.md, punto 4).

## Para que y por que

Los chicos del local usan la lista de Alexa para anotar faltantes, cosas a comprar, a pagar y
tareas. Esa lista queda encerrada en Alexa: Amazon corto el acceso de programas externos a las
listas el 01/07/2024, asi que ni Tati ni la app ni el piloto la ven. Francisco eligio una habilidad
propia (no audio por Telegram: agarrar el telefono son mas pasos). Lo dicho tiene que caer en una
lista del servidor que leen el bot de Telegram (@BuenaVidaasistente_bot) y el piloto de los lunes.

Francisco: "mantenlo simple"; Claude evalua costo/beneficio.

## Objetivos

1. Anotar por voz, ordenado solo en 4 listas segun las palabras (sin IA): Faltantes ("falta",
   "faltan", "se termino", "no hay"), Compras ("comprar"), Pagos ("pagar", "pago"), Tareas (el resto).
2. Sucursal: hay UN solo Echo, en San Jorge. Todo va a San Jorge salvo que la frase nombre al
   Trebol ("para el Trebol", "en el Trebol", "Trebol") -> El Trebol. (Francisco 07/12.)
3. Confirmar en voz alta que se guardo, con lista y sucursal: "Anote para El Trebol, en faltantes:
   almendras". Para San Jorge no se dice la sucursal (es lo normal).
4. Preguntar lo pendiente: "que falta", "que hay pendiente" -> lee hasta 5 items abiertos de la
   lista pedida (o de todas), mas nuevos primero, y dice cuantos quedan.
5. Si el servidor no responde o falla: "No pude guardarlo, mandaselo al asistente de Telegram"
   (Francisco 07/12: el respaldo es el bot, no el cuaderno). Nunca decir
   "anote" si no se guardo.
6. Lo anotado lo usan: el bot de Telegram (avisa a Tati, tacha con botones) y el piloto del lunes
   (lee Faltantes para sugerir el pedido). Esas dos partes se construyen con el bot y el piloto;
   esta entrega deja la lista y su lectura listas para ellos.

## No objetivos (evaluados y descartados)

- Tachar por voz: el reconocimiento se confunde; se tacha en Telegram con botones.
- Reconocer quien habla: complicado y suma pasos.
- Avisos proactivos de Alexa: Amazon los permite solo con la habilidad publicada.
- Consultar stock de un producto por voz: nombres hablados fallan mucho. Para mas adelante.
- Publicar la habilidad en la tienda de Amazon: anda en modo desarrollo en el Echo de la cuenta
  de Tati (misma cuenta que la de desarrollador), sin publicar.

## Anti-objetivos

- Que algo se pierda en silencio (decir "anote" y no estar guardado).
- Que anotar cueste mas que la lista de Alexa de hoy.
- Tocar la planilla de Google (dato critico) para esto.

## Restricciones

- Cuenta de desarrollador = cuenta de Amazon de Tati (cobrosbuenavida). ASK CLI configurado en esta
  compu (perfil default, vendor M1P0AF5BADVCYK). Skill id amzn1.ask.skill.f5ed98a7-137e-4d24-9840-4ea7cf8fefd2,
  Alexa-hosted Node.js (runtime nodejs16.x), region us-east-1, locales es-US/es-MX/es-ES sincronizados.
- Servidor: app web en el VPS (contenedor buenavida-pedidos, FastAPI). Datos propios en DATA_DIR
  (/opt/data/pedidos, volumen). Deploy segun ROADMAP; publicar requiere OK de Francisco en el momento.
- Autenticacion de la habilidad al servidor: token propio (ALEXA_TOKEN en pedidos.env y como
  variable/constante del codigo hospedado). No va a git ni al tablero.
- ASCII en textos de la app; el texto hablado por Alexa si lleva tildes (pronunciacion).

## Enfoques considerados

- **A (elegido): lista en el servidor de la app web.** Endpoint nuevo + SQLite en DATA_DIR. La leen
  el bot y el piloto, no depende de la compu, se respalda con el volumen. Costo: una parte nueva en
  el servidor y un deploy.
- B: pestana "Pendientes" en la planilla de Google. Tati la veria en la planilla, pero la planilla
  es dato critico, lenta (3-5 s por escritura con Alexa esperando) y compartida con el sync de las 5.
- C: guardar dentro de Amazon (DynamoDB de Alexa-hosted). Gratis y sin deploy, pero el bot y el
  piloto no lo ven: repite el problema de hoy.

## Lo decidido del como

- Frases: probar primero la de una vez, "Alexa, pedile a Buena Vida que anote faltan almendras"
  (y variantes "decile a", "abri Buena Vida y anota"). Si no anda en el Echo real, quedan dos pasos:
  "Alexa, abri Buena Vida" -> "faltan almendras". Nombre de invocacion: "buena vida".
- Clasificacion por palabras en el servidor (un solo lugar para ajustar reglas). Las palabras de
  sucursal ("para el Trebol") se sacan del texto guardado.
- Cada item guarda: id, texto, lista, sucursal, origen ("alexa" o "telegram"), fecha/hora, estado (abierto/hecho),
  quien lo cerro y cuando.
- Endpoints (con token): POST /api/pendientes (crea, devuelve lista y sucursal para la
  confirmacion), GET /api/pendientes?lista=&sucursal=&estado=abierto (leer), POST
  /api/pendientes/{id}/hecho (para el bot).
- Si el servidor tarda mas de ~4 s, la habilidad responde el mensaje de falla (Alexa corta a los 8 s).

## Decisiones de Claude tras el chequeo (Francisco puede corregirlas)

- URL que llama la habilidad: https://erp.buenavidaonline.com (la app web, HTTPS publico, la misma que usa el piloto).
- Token aparte: ALEXA_TOKEN solo abre /api/pendientes. No se reusa la llave del piloto, asi Alexa
  no tiene acceso al resto de la app. El bot de Telegram (corre en el VPS) usa el mismo token.
- "Quien lo cerro" lo manda el bot en el pedido (ej. "telegram:Tati").
- Una frase = un item. Si hay varias palabras clave gana: Pagos > Compras > Faltantes > Tareas
  ("falta pagar la luz" -> Pagos; "falta comprar leche" -> Compras).
- Repetidos: si llega el mismo texto, lista y sucursal con un item abierto creado hace menos de 2
  minutos, se devuelve ese y no se crea otro (cubre reintentos).
- Runtime: al construir se pasa al Node mas nuevo que ofrezca Alexa-hosted (16 esta viejo). Las
  habilidades Alexa-hosted pueden llamar a internet por HTTPS.

## Lenguaje flexible (Francisco 07/12: "esta muy estricto")

- Sin nombrar a Buena Vida no se puede: "Alexa, anota que falta avena" va a la lista propia de
  Alexa. Atajo a probar en el Echo: rutina de la app de Alexa con frase corta ("Alexa, pendiente";
  "anota" quizas choca con la lista de Alexa) que abre la habilidad; despues se dice lo que falta.
- Muchas formas de arrancar (muestras del modelo): anota/anota que/anota para, apunta, agrega,
  hay que, necesitamos, falta/faltan, se termino, se acabo, no hay, no queda, quedan pocas, comprar,
  pagar, vence, acordate de, llamar a, pendiente.
- Mas palabras por lista: Faltantes += "se acabo", "no queda", "quedan pocas", "necesitamos";
  Pagos += "vence", "pagarle a". El texto se limpia ("anota para comprar yerba" -> "yerba", Compras).
- Si no reconoce lista, va a Tareas. Nunca "no entendi" si hubo texto.
- Prueba de unas 30 frases distintas (como las diria alguien apurado) antes del Echo.
- Cartel para pegar al lado del Echo: ASISTENTE V2/alexa-prueba/cartel-comandos.html (version de
  prueba; se reimprime despues de probar las frases en el Echo).

## El bot de Telegram (Francisco 07/12)

- El bot tiene las mismas funciones que la habilidad (anotar, preguntar lo pendiente) y mas:
  tachar con botones y IA propia (como el Turnero) para entender frases libres. Es el respaldo
  cuando Alexa falla. Se disena aparte, despues de esta entrega.
- Para que el bot use la misma lista: POST /api/pendientes acepta "lista" y "sucursal" opcionales
  (si vienen, no se clasifica por palabras; la IA del bot ya decidio) y "origen".

## Para el que lo construye

- Modelo de interaccion (intents, muestras con palabra de arranque para AMAZON.SearchQuery).
- Tabla SQLite y migracion inicial; tests del clasificador y de la sucursal.
- Como guardar ALEXA_TOKEN en el codigo hospedado sin subirlo a git propio (el repo de Alexa-hosted
  es de Amazon; el proyecto local en ASISTENTE V2/alexa-prueba/skill/ no se commitea al repo nuestro).
- Pruebas: `ask dialog` en es-US/es-MX antes del Echo; despues prueba real en el Echo de San Jorge.
