# Arquitectura y Flujos de Aprobación

Este documento explica los conceptos fundamentales detrás del diseño de Teletrabajo2.

## El Concepto de "Cupo Semanal"

A diferencia de otros sistemas de gestión de ausencias, Teletrabajo2 se basa en un límite dinámico de días por semana (`max_telework_days`).

Cuando se valida la configuración base de un empleado, el sistema ocupa parte de ese cupo con jornadas recurrentes. Sin embargo, el sistema es flexible:

- Si un empleado solicita una **Excepción** para un martes (que no es su día base), el sistema comprueba si el total de días aprobados para esa semana específica es inferior al límite.
- Si el cupo está lleno, la aprobación será bloqueada automáticamente para evitar incumplir la política de empresa.

## Flujo de Validación Jerárquica

El módulo utiliza la estructura organizativa de Odoo (`hr.employee > parent_id`) en lugar de depender únicamente de grupos de seguridad.

- **Seguridad por Registro**: Las reglas `ir.rule` aseguran que un empleado nunca vea los motivos de teletrabajo de su responsable, manteniendo la privacidad.
- **Aprobación de Proximidad**: Solo el jefe directo puede aprobar un cambio, ya que es quien conoce la carga de trabajo presencial necesaria del equipo.

## El Rol Administrador Teletrabajo-Wavext

Se ha diseñado un rol híbrido entre "Usuario" y "Administrador" para perfiles de alto nivel o gerencia.

- **Problema**: Los directivos a menudo no tienen un responsable que les apruebe sus propios cambios técnicos en el día a día.
- **Solución**: El campo `teletrabajo_role` en el usuario permite que este grupo de personas actúe como administradores funcionales sobre sus propios registros, permitiendo la auto-aprobación sin necesidad de otorgarles permisos totales de Administrador de Sistema en Odoo.

## Estados del Calendario

1. **Draft/Borrador**: Solicitud editable por el empleado.
2. **Requested**: Contenido bloqueado; solo el responsable puede resolverla. El empleado puede retirarla eliminándola.
3. **Approved/Rejected**: Estado final. Un registro aprobado consume 1 unidad del cupo semanal y solo el responsable puede cancelarlo.

Los días base se crean ya aprobados. Para volver a pedir una fecha rechazada, elimina antes la solicitud rechazada.

## Límites conocidos

- Los días base cubren un año desde la validación. No se renuevan solos: hay que cambiar o volver a validar la configuración.
- Al volver a validar se recalculan los días base desde el patrón semanal, por lo que un día cedido en un intercambio puede reaparecer si queda cupo esa semana.
