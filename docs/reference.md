# Especificación Técnica: Teletrabajo2

Este documento detalla la estructura de datos, seguridad y métodos técnicos del módulo.

## Modelos de datos

### `teletrabajo.calendario`

Registra cada jornada de teletrabajo (base, excepción o intercambio).

- `date`: Fecha de la jornada.
- `request_type`: `base` (recurrente), `extra` (puntual), `swap` (intercambio de día), `pattern_change` (cambio de día base).
- `state`: `draft` (borrador), `requested` (solicitado), `approved` (aprobado), `rejected` (rechazado).
- `reason`: Motivo obligatorio para excepciones y swaps.
- `swap_date_id`: Relación al día base que se compensa en un swap.

### `teletrabajo.empleado.config`

Configuración maestra por empleado.

- `max_telework_days`: Entero que limita los días por semana.
- `telework_mon`...`telework_sun`: Booleanos para definir la recurrencia semanal.
- `telework_state`: `draft` o `validated`.

### `res.users` (extensión)

- `teletrabajo_role`: Selección `admin` (Administrador Teletrabajo-Wavext) o vacío.

## Matriz de Seguridad

### Grupos de Odoo

1. **Usuario (`group_teletrabajo_user`)**: Puede ver y crear sus propios registros.
2. **Responsable (`group_teletrabajo_manager`)**: Puede ver y aprobar registros de sus subordinados (HR Hierarchy).
3. **Administrador (`group_teletrabajo_admin`)**: Acceso total a todos los registros y configuraciones.

### Reglas de Registro (Record Rules)

- `calendario_user_rule`: `['|', ('employee_id.user_id', '=', user.id), ('employee_id.parent_id.user_id', '=', user.id)]`
- `config_user_rule`: Filtra configuraciones por usuario actual o subordinados directos.

## Helper Methods

### `_is_teletrabajo_admin()`

Método en `res.users` que centraliza la lógica de permisos:

```python
return self.teletrabajo_role == "admin" or self.has_group("Teletrabajo2.group_teletrabajo_admin")
```

Este método permite que el rol funcional y el grupo técnico compartan privilegios de aprobación.
