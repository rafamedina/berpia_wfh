# Guía de uso: Gestión de jornadas de teletrabajo

Esta guía explica cómo gestionar tus días de teletrabajo, realizar cambios y entender el
flujo de aprobaciones.

## Cómo solicitar una excepción

Una excepción es un día de teletrabajo puntual que no coincide con tus días base.

1. Ve a **Teletrabajo > Mis Días**.
2. Crea un nuevo registro.
3. Selecciona la fecha deseada. El tipo por defecto es **Día Extra de Teletrabajo**.
4. Escribe el **Motivo de la solicitud** (es obligatorio).
5. Haz clic en **Solicitar Aprobación**. Tu responsable recibirá una notificación.

## Cómo realizar un intercambio (Swap)

Si necesitas teletrabajar un día que te corresponde ir a la oficina, a cambio de ir
presencialmente un día que te tocaba teletrabajo:

1. Crea un nuevo registro en el calendario.
2. Selecciona la fecha en la que **quieres teletrabajar**.
3. Cambia el **Tipo de Solicitud** a **Cambio de Día de Teletrabajo**.
4. Selecciona en el campo **Día que quieres cancelar** la fecha (ya aprobada) en la que
   irás a la oficina.
5. Haz clic en **Solicitar Aprobación**.

## Cómo aprobar solicitudes (Responsables)

Si eres responsable de un equipo:

1. Recibirás un correo por cada solicitud. Las pendientes están en **Teletrabajo >
   Calendario del Equipo**.
2. Al abrir una solicitud, revisa la fecha y el motivo.
3. Haz clic en **Aceptar** o **Denegar**. Para denegar, escribe antes el motivo.
   - Nota: Puedes aprobar días que superen el máximo semanal del empleado. El máximo
     solo limita los días base.

## Cómo usar el rol "Aprueba sus propias solicitudes"

Si tienes asignado el rol **Aprueba sus propias solicitudes** en tu ficha de usuario
(pestaña Teletrabajo-Wavext en Ajustes > Usuarios), tienes privilegios especiales:

1. **Auto-aprobación**: Puedes hacer clic en **Aceptar** en tus propias solicitudes de
   calendario.
2. **Auto-validación**: Puedes validar tu propia configuración base sin esperar a un
   gerente.
3. **Alcance**: El rol solo afecta a tus registros y a los de tu equipo. Para gestionar
   toda la empresa hace falta el grupo **Teletrabajo / Administrador (todos los
   empleados)**.

## Días base en festivos

Los días base que caen en un festivo no se generan, y tampoco se cambian por otro día de
esa semana. Si quieres teletrabajar otro día esa semana, pídelo como **Día Extra**.

Los festivos se leen de las ausencias generales de la compañía (las de **Ausencias >
Configuración > Días festivos**, o la pestaña de ausencias globales del horario de
trabajo): las de toda la compañía y las del horario del empleado. Un festivo que se
añade después de generar los días no quita los ya generados; para aplicarlo, vuelve a
validar la configuración del empleado.

## Qué pasa al archivar a un empleado

Al archivar a un empleado (por ejemplo, al registrar su baja), sus días de teletrabajo
futuros se quitan del calendario: días base, días extra, intercambios y solicitudes
pendientes. Los días pasados se conservan como historial. Si ya tenía puesta una fecha
de salida futura, se conservan también los días hasta esa fecha.

Su configuración vuelve a **Pendiente de Validación** y queda una nota en ella con
cuántos días se han quitado. Si el empleado vuelve, reactívalo y valida de nuevo su
configuración para regenerar sus días.

## Cómo editar los correos

Hay tres plantillas: solicitud enviada, aprobada y rechazada. Se puede cambiar el
asunto, el texto, el remitente y el destinatario.

1. Ve a **Teletrabajo > Gestión de Mi Equipo > Plantillas de Correo**.
2. Abre la plantilla, haz los cambios y guarda.

- **Quién puede hacerlo**: los administradores de Odoo y los usuarios del grupo **Mail
  Template Editor**. Ese grupo permite editar todas las plantillas de Odoo, no solo las
  de teletrabajo.
- **Actualizaciones**: al actualizar el módulo se conservan tus cambios.
- **Volver al original**: usa el botón de restaurar de la propia plantilla.
- **Idioma**: cada aviso sale en el idioma de quien lo recibe (el del usuario o, si no
  tiene, el de su contacto), no en el de quien hace la acción. Si editas el texto en un
  idioma, edítalo también en los demás desde el icono de traducción del campo.
- **Si una plantilla tiene un error**: al enviar el aviso se restaura la original, el
  correo sale igualmente y se avisa a los administradores de teletrabajo y a quien la
  editó. El texto editado se pierde.

La cabecera y la firma son comunes a los tres correos y están en
`data/mail_layout_data.xml`. Para que los correos salgan hace falta un servidor de
correo saliente configurado en Odoo.
