# Tutorial: Primeros pasos con berpia_wfh

Este tutorial te guiará a través de la configuración inicial del sistema de teletrabajo
para un nuevo empleado. Al finalizar, el empleado tendrá su calendario de teletrabajo
generado para los próximos 12 meses.

## Audiencia

- Administradores de RRHH.
- Administradores de Odoo.

## Requisitos previos

- El módulo `berpia_wfh` debe estar instalado.
- Los empleados deben tener un usuario de Odoo vinculado y un responsable asignado en su
  ficha de empleado.

## Paso 1: Establecer los límites semanales

El sistema controla que nadie teletrabaje más días de los permitidos por política de
empresa.

1. Abre la app **Empleados** y entra en la ficha del empleado.
2. Pulsa el botón **Config teletrabajo**. Si el empleado no tiene configuración, se crea
   en ese momento.
3. En el campo **Días Máximos de Teletrabajo**, introduce el número (ej. `2`).
4. Guarda el registro.

## Paso 2: Definir los días base

Los días base son aquellos en los que el empleado teletrabaja de forma recurrente.

1. En la misma ficha de configuración del empleado, verás una lista de días de la semana
   (Lunes a Domingo).
2. Marca los checks de los días correspondientes (ej. **Lunes** y **Miércoles**).
3. Asegúrate de que el número de días marcados no sea superior al límite establecido en
   el Paso 1.

## Paso 3: Validar y Generar Calendario

Para que los días sean efectivos, la configuración debe ser validada por un responsable
o administrador.

1. Haz clic en el botón **Validar configuración**.
2. El sistema cambiará el estado a **Validado** y generará automáticamente registros de
   tipo "Base" en el calendario para los próximos 12 meses. Los días que caen en festivo
   no se generan.

## Conclusión

¡Listo! Si vas a **Teletrabajo > Calendario del equipo**, verás que el empleado ya tiene
sus jornadas asignadas. A partir de ahora, el empleado podrá gestionar sus días o
solicitar cambios sobre esta base.
