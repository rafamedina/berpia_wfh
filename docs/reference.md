# Especificación Técnica: berpia_wfh

Este documento detalla la estructura de datos, seguridad y métodos técnicos del módulo.

## Modelos de datos

### `berpia.wfh.calendar`

Registra cada jornada de teletrabajo (base, excepción o intercambio).

- `date`: Fecha de la jornada.
- `request_type`: `base` (recurrente), `extra` (puntual), `swap` (intercambio de día),
  `pattern_change` (cambio de día base).
- `state`: `draft` (borrador), `requested` (solicitado), `approved` (aprobado),
  `rejected` (rechazado).
- `reason`: Motivo obligatorio para excepciones y swaps.
- `swap_calendar_record_id`: Día aprobado del mismo empleado que se cancela en un swap.
- `day_to_replace_id`: Día base que se sustituye en un `pattern_change`.

El empleado solo cambia `state` mediante las acciones y no modifica solicitudes
resueltas. El responsable directo y el administrador conservan el control completo.

### `berpia.wfh.employee.config`

Configuración maestra por empleado.

- `max_wfh_days`: Entero que limita los días por semana.
- `wfh_mon`...`wfh_sun`: Booleanos para definir la recurrencia semanal.
- `wfh_state`: `draft` o `validated`.

### `res.users` (extensión)

- `wfh_role`: Selección `admin` (Administrador Teletrabajo-Wavext) o vacío.

## Matriz de Seguridad

### Grupos de Odoo

1. **Usuario interno (`base.group_user`)**: Ve y crea sus propios registros. Si es
   responsable directo en RRHH, también ve, aprueba y deniega los de sus subordinados.
2. **Responsable (`group_wfh_manager`)**: Además, puede elegir el empleado al crear una
   solicitud en su equipo y crear o eliminar las configuraciones de sus subordinados.
3. **Administrador (`group_wfh_admin`)**: Acceso a todos los registros y configuraciones
   de sus compañías activas.

### Reglas de Registro (Record Rules)

- `rule_wfh_calendar_hierarchy`:
  `['|', ('employee_id.user_id', '=', user.id), ('employee_id.parent_id.user_id', '=', user.id)]`
- `rule_config_user_hierarchy`: Filtra configuraciones por usuario actual o subordinados
  directos. Nadie crea ni elimina la suya, salvo el administrador.
- `rule_wfh_calendar_company` y `rule_config_company`: Limitan a todos los usuarios a
  sus compañías activas.

## Helper Methods

### `_is_wfh_admin()`

Método en `res.users` que centraliza la lógica de permisos:

```python
return self.sudo().wfh_role == "admin" or self.has_group("berpia_wfh.group_wfh_admin")
```

Este método permite que el rol funcional y el grupo técnico compartan privilegios de
aprobación. El rol no amplía los registros visibles: eso solo lo hace el grupo.

### `_can_manage_wfh(employee)`

Método en `res.users`. Devuelve `True` para administradores y para el responsable
directo del empleado, nunca para el propio empleado.
