# Arquitectura y Flujos de Aprobación

Este documento explica los conceptos fundamentales detrás del diseño de berpia_wfh.

## El Concepto de "Cupo Semanal"

A diferencia de otros sistemas de gestión de ausencias, berpia_wfh se basa en un límite
dinámico de días por semana (`max_wfh_days`).

Cuando se valida la configuración base de un empleado, el sistema ocupa parte de ese
cupo con jornadas recurrentes. Sin embargo, el sistema es flexible:

- Un **día extra** es una excepción: si el responsable lo aprueba, puede superar el
  máximo de esa semana y no desplaza los días base.
- El máximo limita los días base. Los **intercambios** los decide el responsable al
  aprobarlos y cuentan para el cupo cuando se vuelve a validar la configuración.

## Flujo de Validación Jerárquica

El módulo utiliza la estructura organizativa de Odoo (`hr.employee > parent_id`) en
lugar de depender únicamente de grupos de seguridad.

- **Seguridad por Registro**: Las reglas `ir.rule` aseguran que un empleado nunca vea
  los motivos de teletrabajo de su responsable, manteniendo la privacidad.
- **Aprobación de Proximidad**: Solo el jefe directo puede aprobar un cambio, ya que es
  quien conoce la carga de trabajo presencial necesaria del equipo.

## El rol "Aprueba sus propias solicitudes"

Se ha diseñado un rol híbrido entre "Usuario" y "Administrador" para perfiles de alto
nivel o gerencia.

- **Problema**: Los directivos a menudo no tienen un responsable que les apruebe sus
  propios cambios técnicos en el día a día.
- **Solución**: El campo `wfh_role` en el usuario permite que este grupo de personas
  actúe como administradores funcionales sobre sus propios registros, permitiendo la
  auto-aprobación sin necesidad de otorgarles permisos totales de Administrador de
  Sistema en Odoo.

## Estados del Calendario

1. **Draft/Borrador**: Solicitud editable por el empleado.
2. **Requested**: Solo el responsable puede resolverla. El empleado puede retirarla
   eliminándola.
3. **Approved/Rejected**: Estado final. Un registro aprobado consume 1 unidad del cupo
   semanal, salvo los días extra, y solo el responsable puede modificarlo o cancelarlo.

Los días base se crean ya aprobados. Para volver a pedir una fecha rechazada, elimina
antes la solicitud rechazada.

## Límites conocidos

- Los días base se generan para 12 meses al validar. Una tarea programada los amplía
  cada 6 meses hasta 12 meses desde ese día, así que siempre quedan al menos 6 meses
  generados. La ampliación solo añade fechas nuevas: no recrea los días que el
  responsable haya cancelado.
- Los festivos solo se tienen en cuenta al generar. Uno añadido después no quita los
  días ya generados hasta que se vuelva a validar la configuración.
- Al volver a validar se recalculan los días base desde el patrón semanal, por lo que un
  día cedido en un intercambio puede reaparecer si queda cupo esa semana.
