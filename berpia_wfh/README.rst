============
Teletrabajo
============

Organiza los días de teletrabajo de cada empleado: cuáles tiene fijos cada semana,
cuáles pide de forma puntual y quién los aprueba.

.. contents:: Contenido
   :local:

Qué hace
========

- Cada empleado tiene sus **días fijos** de teletrabajo (por ejemplo, lunes y
  miércoles) y un **máximo de días por semana**.
- Cuando la configuración se valida, esos días aparecen solos en el calendario para
  los próximos 12 meses, y se van renovando sin que nadie tenga que hacer nada.
- Si un día fijo cae en **festivo**, ese día no se pone.
- El empleado puede pedir:

  - un **día extra** de teletrabajo;
  - **cambiar un día** por otro esa semana;
  - **cambiar uno de sus días fijos** a partir de una fecha.

- Su **responsable** aprueba o deniega cada petición.
- Cada uno recibe un **aviso por correo**, en su idioma.
- En el calendario se ve el estado de cada día:

  - color liso: aprobado;
  - rayado: pendiente;
  - tachado: denegado.

Configuración
=============

Antes de empezar:

- En **Empleados**, cada persona debe tener su **usuario** y su **responsable**.
- Para que salgan los correos, Odoo necesita un **servidor de correo saliente**.

Para cada empleado:

#. Abre su ficha en **Empleados** y pulsa **Config Teletrabajo**.
#. Su responsable indica el **máximo de días por semana**.
#. Marca sus **días fijos**.
#. El responsable pulsa **Validar Configuración**. Los días aparecen en el calendario.

Si cambian los días fijos o el máximo, hay que volver a validar.

Uso
===

Si eres empleado
----------------

#. Ve a **Teletrabajo > Mis Días** y crea una solicitud.
#. Elige la fecha y el tipo de solicitud, y escribe el motivo.
#. Pulsa **Solicitar Aprobación**. Tu responsable recibe un aviso.

Si eres responsable
-------------------

#. Las solicitudes de tu equipo están en **Teletrabajo > Calendario del Equipo**.
#. Abre la solicitud y pulsa **Aceptar** o **Denegar**. Para denegar, escribe el motivo.

Preguntas frecuentes
====================

**Mi día fijo cae en festivo. ¿Lo pierdo?**
  Ese día no se pone automáticamente. Si quieres teletrabajar otro día esa semana,
  pídelo como **día extra**.

**¿Qué pasa si un empleado se va de la empresa?**
  Al archivarlo en **Empleados**, se quitan sus días de teletrabajo futuros. Los
  pasados se quedan como historial. Si vuelve, basta con validar de nuevo su
  configuración.

**Una persona no tiene responsable. ¿Quién le aprueba?**
  En su usuario, pestaña **Teletrabajo-Wavext**, asígnale el rol **Aprueba sus
  propias solicitudes**.

**¿Quién ve el teletrabajo de toda la empresa?**
  Quien tenga el grupo **Teletrabajo / Administrador (todos los empleados)**.

**¿Se pueden cambiar los textos de los correos?**
  Sí, en **Teletrabajo > Gestión de Mi Equipo > Plantillas de Correo**. Hace falta
  ser administrador o tener el grupo de edición de plantillas de correo.

Créditos
========

- Autor: Wavext
- Licencia: OPL-1
