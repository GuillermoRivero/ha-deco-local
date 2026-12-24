# Deco Local

Integración experimental de Home Assistant para gestionar la red de invitados del TP-Link Deco X55 V3 desde la LAN. Versión 0.1.0.

## Funciones

- Interruptor conjunto de 2,4 y 5 GHz. Si solo una banda está activa, el interruptor permanece encendido y el atributo `partial` lo indica.
- Consulta cada dos minutos y comprobación tras cada cambio. Si la lectura falla, la entidad pasa a no disponible.
- Configuración en español e inglés. Puede convivir con TP-Link Router.

## Instalación de desarrollo

1. Copia `custom_components/deco_local` en la carpeta `custom_components` de la configuración de Home Assistant y reinicia Home Assistant.
2. En Ajustes → Dispositivos y servicios → Añadir integración, selecciona Deco Local.
3. Introduce la IPv4 privada del Deco principal y el correo y la contraseña de la cuenta TP-Link propietaria. Reserva esa IP en tu red.

La instalación puede descargar dependencias. El control usa [deco-local](https://github.com/ukbodypilot/deco-local) 1.1.0 mediante TMP en la red local. El cliente no verifica la identidad SSH del equipo. Úsalo solo en una LAN de confianza. Protege la configuración de Home Assistant y sus copias de seguridad, que contienen las credenciales.

## Límites

El cliente considera experimental la escritura de invitados. La prueba previa en X55 V3 con firmware 1.7.5 verificó ambos sentidos. Otros modelos o versiones pueden comportarse de forma distinta. Al apagar se desconectan los invitados. Tras un cambio, el Deco puede tardar varios minutos en aceptar otra sesión. Comprueba el estado antes de repetir una orden.

La versión inicial no incluye temporizador, QR dinámico ni frases de Assist. Mantén la integración anterior para seguimiento de dispositivos y métricas de la malla. No se ha publicado una versión en Marketplace.

## Pruebas sin router

```sh
python -m unittest discover -s tests -v
```

Antes de distribuir, validar la instalación desde Marketplace y la recuperación tras una pérdida de conexión. Probar los cambios de red únicamente en una ventana de mantenimiento.
