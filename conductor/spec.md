# Specification: Validación y Generación de Calendario Base

## Goal

Asegurar que los cambios en la configuración de teletrabajo sean supervisados por el responsable y que se reflejen automáticamente en el calendario del empleado.

## Requirements

- El modelo `hr.employee` debe rastrear si su configuración de teletrabajo ha sido validada.
- Cualquier modificación en los días base debe invalidar la configuración actual (`state = 'draft'`).
- El botón "Validar Teletrabajo" debe estar restringido a managers.
- Al validar, se deben crear automáticamente los registros de teletrabajo para el año siguiente basándose en los días marcados.

## Acceptance Criteria

- [ ] Botón "Validar Teletrabajo" visible solo para responsables.
- [ ] La configuración vuelve a estado "Pendiente" si se cambian los días.
- [ ] El calendario se puebla automáticamente con eventos "Base" para 365 días tras la validación.
- [ ] No se duplican registros si se re-valida la configuración.
