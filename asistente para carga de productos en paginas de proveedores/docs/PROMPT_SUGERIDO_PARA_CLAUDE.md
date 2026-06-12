# Prompt sugerido para otra IA

Quiero una revision tecnica profunda y honesta de este proyecto.

Contexto:
- Es un asistente local + extension Chrome para cargar pedidos en webs de proveedores.
- Pepino es hoy la referencia de UX y flujo operativo.
- El objetivo del usuario final es que todos los proveedores se vean y se usen igual que Pepino, aunque por detras cada proveedor tenga un motor distinto.
- La compra final siempre la revisa una humana. El sistema no debe comprar solo ni aprender equivalencias solo por cargar carrito.

Lo que necesito de esta revision:
1. Detecta bugs reales y fragilidad estructural.
2. Dime si la arquitectura actual tiene sentido o si hay que cambiar el enfoque.
3. Explica por que Pepino todavia puede caer en URLs prohibidas o no operables durante la autocarga.
4. Explica por que el panel comun no logro heredar toda la experiencia de Pepino.
5. Revisa Bensor, CV Natural y Nutrer Foods: catalogo, busqueda, equivalencias y carga.
6. Propon cambios concretos, chicos y aplicables. No quiero recomendaciones vagas.

Restricciones:
- no guardar credenciales ni tokens;
- no finalizar compras;
- usar la sesion ya abierta del navegador;
- conservar equivalencias confirmadas;
- no romper Pepino mientras se corrigen los otros proveedores.

Quiero que respondas con esta estructura:
1. Diagnostico principal
2. Bugs concretos encontrados
3. Riesgos de arquitectura
4. Plan de correccion por etapas
5. Si hay una mejor estrategia, explicala sin vueltas
