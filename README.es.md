<p align="center"><img src="custom_components/deco_local/brand/icon.png" width="104" height="104" alt="Deco Local"></p>

# Deco Local

[![Tests](https://github.com/GuillermoRivero/ha-deco-local/actions/workflows/tests.yml/badge.svg)](https://github.com/GuillermoRivero/ha-deco-local/actions/workflows/tests.yml) · [MIT](LICENSE) · **0.7.1 · Experimental**

[English](README.md) · **Español**

Consulta el estado del router principal y enciende o apaga el WiFi de invitados de un sistema TP-Link Deco desde Home Assistant. Un solo interruptor controla las bandas de 2,4 y 5 GHz y comprueba el estado real tras cada cambio. La integración usa [deco-local](https://github.com/ukbodypilot/deco-local) y TMP para comunicarse con el Deco principal por la red local, sin Alexa ni servicios en la nube para el control.

Proyecto independiente de la comunidad, sin afiliación con TP-Link ni con el proyecto Home Assistant.

## Tráfico y control de dispositivos

El Deco principal muestra tiempo encendido, LED y horario nocturno, dispositivos bloqueados, reservas DHCP, configuración de QoS, tráfico de clientes y consumo estimado diario y mensual. Cada Deco, incluidos los nuevos satélites, tiene dos sensores de velocidad. Para un cliente concreto, abre **Deco Local → Entidades**, muestra las deshabilitadas y habilita los sensores de subida y descarga o los interruptores que necesites.

- **Bloquear acceso a la red** desconecta la MAC elegida. Apaga el interruptor para desbloquear. Solo se permite añadir bloqueos en modo lista de bloqueo. Se protege a Home Assistant y a los propios Deco. Conserva otra vía de acceso al router. Una MAC privada rotatoria puede eludir el bloqueo.
- **Prioridad alta** solicita prioridad continua hasta desactivarla. Configura primero el ancho de banda en la app Deco. La integración conserva el modo de acceso, los límites y la configuración general de QoS. Los controles usan [operaciones TMP locales](https://github.com/averagenative/deco-local/blob/main/docs/WRITES.md). Las escrituras solo se han probado en simulación. Comprueba el resultado en el router.
- **Saturación estimada** se activa cuando la subida o la descarga alcanza el porcentaje configurado de su límite QoS en dos muestras consecutivas. El umbral inicial del 85 % se ajusta en las opciones. Los atributos muestran los clientes con más tráfico por sentido. Sin límites de referencia, el sensor queda sin datos. No envía notificaciones ni cambia prioridades.
- Las velocidades de clientes se muestrean en KB/s. Los totales suman clientes conectados y omiten muestras incompletas. El consumo integra muestras consecutivas de subida y descarga, conserva los acumulados entre reinicios y cambia de día y mes en hora local. Se omiten intervalos largos sin datos. Puede incluir tráfico local y perder picos breves. No mide la capacidad instantánea de una conexión variable. Los nombres, las MAC y las IP pueden quedar en los atributos y en el historial.

## Control por banda y recuperación

El interruptor de invitados original sigue cambiando ambas bandas a la vez. Dos interruptores adicionales permiten gestionar 2,4 y 5 GHz por separado. La integración consulta el estado antes de escribir, comprueba ambas bandas después y evita repetir la escritura si se pierde la respuesta. Mientras el Deco aplica un cambio, espera a que la biblioteca libere el bloqueo local de TMP. La orden puede tardar varios minutos.

Los dos interruptores de la red principal y **Reiniciar Deco principal** vienen deshabilitados. Actívalos individualmente en Home Assistant solo si dispones de otra vía de acceso al router. La integración impide apagar la última banda principal. Guardar cambios puede desconectar clientes de otras bandas. Reiniciar el router puede interrumpir toda la red. Se envía una única petición al Deco principal identificado en ese momento. La confirmación de recepción no garantiza que haya terminado de arrancar.

Los controles experimentales usan [WIRELESS_SET y DEVICE_LIST_REBOOT](https://github.com/averagenative/deco-local/blob/main/docs/WRITES.md). El reinicio depende de funciones internas de la versión fijada de la biblioteca. En el X55 se verificaron las lecturas y, en versiones anteriores, el control conjunto de invitados. Las nuevas escrituras por banda y el reinicio solo se han probado en simulación.

Cada Deco incorpora un rastreador de presencia en la red local. El principal puede estar presente aunque falle Internet. Un satélite desconectado aparece como ausente. Si falta el registro de un nodo, queda sin datos.

## Presencia de dispositivos

Cada MAC conocida tiene una entidad device_tracker opcional. En Deco Local, abre Entidades, muestra las deshabilitadas y activa las que necesites. Los rastreadores anteriores se conservan. La presencia se actualiza en cada consulta al Deco. Solo se indica ausencia si el router confirma la desconexión. Si falta el registro, la entidad queda sin datos. Un móvil con MAC privada rotatoria puede generar varias entradas.

Los atributos incluyen IP, MAC, nombre, red, nodo Deco, banda, señal (dBm) y velocidades de enlace RX/TX (Mbit/s) cuando están disponibles. La consulta opcional client_list_speed añade up_speed y down_speed en unidades nativas de TMP (interpretadas como KB/s). Se omiten las lecturas ausentes. Los identificadores pueden quedar en el registro y en el historial de las entidades habilitadas. Protege las copias de seguridad.

## Nodos de la malla

El dispositivo original representa al Deco principal y conserva sus entidades. Cada satélite aparece como un dispositivo adicional con su modelo, hardware, firmware y sensores según los datos que proporciona. Los nodos y sus clientes muestran los nombres personalizados de la app Deco. Si mueves un Deco, cambia el área del dispositivo en Home Assistant, que conserva las asignaciones anteriores.

En los M4R que solo informan del nivel de señal, se muestra un nivel sin unidades por banda activa. Se omiten los sensores de dBm y velocidades de enlace ausentes. El tráfico real se muestra por separado. Tras actualizar, puedes retirar los sensores antiguos sin soporte cuando Home Assistant indique que ya no se proporcionan.

- Enlace de malla y acceso a Internet por separado. El atributo `connection_type` muestra los enlaces que comunica el Deco.
- Señal en dBm y velocidades de recepción y transmisión en Mbit/s para 2,4 y 5 GHz. Son velocidades del enlace entre nodos, no del tráfico actual ni de la conexión a Internet.

La detección usa la misma consulta del router. Si un nodo desaparece de la respuesta, sus entidades quedan no disponibles hasta que vuelva. Las bandas inactivas o sin datos no muestran ceros ficticios. El identificador es independiente del nombre del nodo y de la IP.

## Monitorización del router

Abre el dispositivo Deco Local para ver el interruptor de invitados y 12 entidades nuevas.

| Grupo | Datos |
| --- | --- |
| Conectividad | Estado de Internet según el Deco principal, tipo de conexión, IPv4 WAN y LAN |
| Recursos | Uso de CPU y RAM del router principal (%) |
| Clientes conectados | Total, WiFi principal, invitados, IoT, cable y otros |

En **Ajustes → Dispositivos y servicios → Deco Local → Configurar**, elige un intervalo de 60 a 3600 segundos (120 por defecto). Cada consulta usa una sesión TMP local. Si falta un dato, se marca como no disponible sin poner los recuentos a cero. Cada cliente por cable se cuenta una sola vez, aunque también figure en la red principal. Con NAT, la IP WAN puede ser distinta de la IP pública. Las direcciones IP se muestran en Home Assistant y pueden quedar en el historial.

## Compatibilidad

| Modelo | Hardware | Firmware | Pruebas |
| --- | --- | --- | --- |
| Deco X55 | V3 | 1.7.5 | Interruptor probado en Home Assistant 2026.12.3. Lectura en una malla de tres X55 con dos satélites inalámbricos. |
| Deco M4R (EU) | V1 y V2 | - | Lectura como satélites de una malla X55, incluidos los niveles de señal y el tráfico. |
| Otros modelos o versiones | — | — | Sin probar. Indica la revisión exacta al compartir resultados. |

La biblioteca clasifica la escritura como experimental. Los controles de banda solo envían los indicadores de activación seleccionados. Esta versión no controla 6 GHz ni incluye temporizador, QR o frases de voz propias.

## Antes de instalar

- Necesitas Home Assistant Core 2026.12.0 o posterior, una red de invitados ya configurada y acceso al Deco principal mediante TMP sobre SSH (TCP 20001).
- **Usa una red local de confianza.** El cliente no verifica la clave SSH del router. Confirma la dirección del Deco principal antes de introducir el correo y la contraseña de la cuenta TP-Link propietaria. Protege la configuración de Home Assistant y sus copias de seguridad, que contienen esas credenciales.
- La instalación y las actualizaciones pueden descargar software desde GitHub y PyPI. El control es local. Falta comprobar el funcionamiento con Internet desconectado.

## Instalación desde Marketplace

[![Abrir Deco Local en el Marketplace de Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=GuillermoRivero&repository=ha-deco-local&category=integration)

El repositorio se añade por enlace, fuera del catálogo predeterminado. El botón abre tu instancia de Home Assistant. También puedes añadirlo manualmente.

1. Abre **Ajustes → Marketplace → Añadir desde enlace**. Vincula GitHub si te lo solicita.
2. Pega `https://github.com/GuillermoRivero/ha-deco-local` y selecciona **Integración** si te pide el tipo. Pulsa **Añadir**, abre **Deco Local** e instálalo. Reinicia Home Assistant si lo solicita.
3. Ve a **Ajustes → Dispositivos y servicios → Añadir integración → Deco Local**. Introduce la IPv4 privada del Deco principal y las credenciales de la cuenta propietaria.
4. Compara el interruptor con la app Deco antes de usarlo. **Al apagarlo se desconectan los invitados.** Haz la primera prueba cuando nadie necesite esa red.

Para desarrollo, copia solo [custom_components/deco_local](custom_components/deco_local) dentro de la configuración de Home Assistant en `custom_components/deco_local`, reinicia y continúa en el paso 3.

## Cómo interpretar el interruptor

El interruptor aparece encendido si al menos una banda de invitados está activa. Los atributos `guest_2_4_ghz` y `guest_5_ghz` muestran cada banda. Si `partial` vale `true`, solo una está activa. Por defecto, Home Assistant consulta el estado cada dos minutos. Si no puede confirmar un cambio, el interruptor pasa a no disponible. Espera al menos dos minutos y comprueba la app Deco antes de repetir la orden. Algunos firmwares cierran temporalmente el acceso TMP tras un cambio.

Puedes conservar los rastreadores de dispositivos actuales. Evita las escrituras simultáneas desde otras integraciones. Eliminar Deco Local no apaga la red de invitados.

## Colaborar

Ejecuta `python -m unittest discover -s tests -v` desde la raíz del repositorio. Las pruebas usan respuestas simuladas y no necesitan credenciales ni red. [Comunica un fallo o propón una mejora](https://github.com/GuillermoRivero/ha-deco-local/issues/new/choose) en español o inglés. No publiques credenciales, identificadores de red, códigos QR ni registros sin revisar.
