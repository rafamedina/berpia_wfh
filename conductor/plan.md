# Plan: Validación y Generación de Calendario Base

## Objective

Implementar el ciclo de vida de la configuración del empleado y la lógica de generación masiva de registros.

## Key Files & Context

- `models/hr_employee.py`: Lógica de validación y bucle de fechas.
- `views/hr_employee_views.xml`: Interfaz de usuario para el botón de validación.

## Implementation Steps

1. **Campos y Estados en `hr.employee`**:
   - Añadir `telework_state`.
   - Sobrescribir `write()` para detectar cambios en campos de teletrabajo y resetear el estado.
2. **Método de Generación**:
   - Crear `action_validate_telework()`.
   - Usar `datetime.timedelta` y `rrule` o un simple bucle `range(365)` para calcular fechas.
   - Insertar en `teletrabajo.calendario` usando `create()` masivo o individual con control de errores.
3. **Interfaz**:
   - Botón en el header de la pestaña Teletrabajo.
   - Banner de advertencia si `telework_state == 'draft'`.

## Verification & Testing

- Test TDD: Modificar días -> Verificar estado 'draft' -> Validar como manager -> Verificar creación de ~104 registros (si son 2 días/semana).
