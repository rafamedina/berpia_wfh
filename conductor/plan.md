# Plan: Flujo y Aprobación

## Objective

Implementar la máquina de estados, el envío de notificaciones internas (chatter/actividades) y las lógicas complejas de "Sustitución vs Suma".

## Key Files & Context

- `models/calendario_teletrabajo.py`.
- `views/calendario_teletrabajo_views.xml`.

## Implementation Steps

1. **Chatter y Actividades:**
   - Asegurar que `teletrabajo.calendario` herede de `mail.thread` y `mail.activity.mixin`.
2. **Nuevos Estados y Lógica:**
   - Actualizar el campo `state` (borrador, solicitado, denegado, aprobado_suma, aprobado_sustitucion).
   - Crear método `action_solicitar()` que crea un `mail.activity` asignado al `employee_id.parent_id.user_id`.
3. **Botones de Decisión (Manager):**
   - Método `action_denegar()`: Cambia estado, cierra actividad y notifica al empleado.
   - Método `action_aceptar_suma()`: Cambia estado y permite que la semana tenga `días_base + 1`.
   - Método `action_aceptar_sustitucion()`: Validar qué día base anula el empleado, o abrir un `wizard` (formulario emergente) para que el manager o el empleado elijan qué día base de esa semana se cancela.
4. **Validación TDD:**
   - Simular el flujo completo: solicitud -> notificación al manager -> manager acepta por sustitución -> verificación de contadores.

## Verification & Testing

- Login como empleado: Crear petición excepcional.
- Login como manager: Ver notificación en la bandeja de entrada, usar los botones de acción del formulario.
