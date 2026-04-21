# Plan B: Refactor de configuración de teletrabajo a modelo propio

## Contexto

El fix anterior (añadir pestaña en `hr.employee`) no funciona para usuarios base
en Odoo 18 porque `base.group_user` no tiene ACL sobre `hr.employee`, solo sobre
`hr.employee.public`. Al intentar acceder, Odoo redirige a la lista pública.

## Objetivo

Desacoplar la configuración de teletrabajo del modelo `hr.employee`. Crear un
modelo propio `teletrabajo.empleado.config` con su propia seguridad, visible
para usuarios base sin necesitar permisos sobre `hr.employee`.

La jerarquía empleado-responsable sigue apoyándose en `hr.employee.parent_id`
(estándar Odoo HR), pero los campos de configuración viven en nuestro modelo.

## Estado: PENDIENTE

---

## Paso 1: Crear modelo `teletrabajo.empleado.config`

**Archivo nuevo:** `models/empleado_config.py`

**Campos:**

- `employee_id` (Many2one hr.employee, required, unique)
- `user_id` (related `employee_id.user_id`, store=True, index=True)
- `parent_user_id` (related `employee_id.parent_id.user_id`, store=True)
- `max_telework_days` (Integer)
- `telework_mon..sun` (Boolean)
- `telework_state` (Selection draft/validated)
- `can_edit_telework_limit`, `can_edit_telework_days` (computed, no store)

**Métodos trasladados desde `hr.employee`:**

- `action_validate_telework` (genera registros base en `teletrabajo.calendario`)
- `_check_telework_days_count` (constraint)
- `write` override que reinicia `telework_state` a draft cuando cambian campos

**SQL constraint:** `unique(employee_id)`.

**Importar en `models/__init__.py`.**

---

## Paso 2: Limpiar `hr.employee`

**Archivo:** `models/hr_employee.py`

Eliminar:

- Campos `telework_state`, `max_telework_days`, `telework_mon..sun`
- Campos computed `can_edit_telework_limit`, `can_edit_telework_days`
- Métodos `_compute_can_edit_telework_*`, `action_validate_telework`
- Override de `write` con lógica de telework
- Constraint `_check_telework_days_count`

Conservar:

- `telework_count` (compute sobre `teletrabajo.calendario`) si tiene sentido dejar un contador
- `action_view_telework_calendar` (para el botón stat, si se mantiene)

---

## Paso 3: Adaptar `teletrabajo.calendario`

**Archivo:** `models/calendario_teletrabajo.py`

`_compute_available_weekdays` actualmente lee `rec.employee_id.telework_mon`, etc.
Reescribir para buscar el config:

```python
config = self.env['teletrabajo.empleado.config'].sudo().search(
    [('employee_id', '=', rec.employee_id.id)], limit=1
)
```

Mapear booleans desde el config. Usar `sudo()` para evitar bloqueos cuando el
usuario no puede leer el config del empleado objetivo (p. ej. manager creando
una solicitud para un subordinado).

---

## Paso 4: Auto-creación del config

Hook `create` en `hr.employee` que crea automáticamente un
`teletrabajo.empleado.config` con defaults al crear un empleado.

Alternativa: método `_create_missing_configs` ejecutado en post-install hook
para cubrir empleados existentes.

---

## Paso 5: Vistas del nuevo modelo

**Archivo nuevo:** `views/empleado_config_views.xml`

- Vista form: campos agrupados igual que la pestaña actual
- Vista list: nombre empleado, max días, state
- Vista kanban (opcional)
- Acciones:
  - `action_teletrabajo_config_propia`: domain `[('user_id', '=', uid)]`, para "Mi Config" (base user)
  - `action_teletrabajo_config_equipo`: sin domain, ir.rule filtra (managers/admin)
- Menús:
  - "Mi Configuración": sequence 30, grupos base, action propia
  - "Configuraciones del Equipo": solo manager, action equipo

**Retirar del form de hr.employee:**

- Eliminar la pestaña Teletrabajo (xpath sobre notebook)
- Eliminar la vista `view_employee_form_teletrabajo_only` (ya no se usa)
- Opcional: dejar el botón stat "Teletrabajo" en la ficha para HR users,
  que ahora enlace al registro `teletrabajo.empleado.config`

---

## Paso 6: Seguridad del nuevo modelo

**Archivo:** `security/ir.model.access.csv`

Añadir:

```
access_teletrabajo_config_user,teletrabajo_config_user,model_teletrabajo_empleado_config,base.group_user,1,1,0,0
access_teletrabajo_config_manager,teletrabajo_config_manager,model_teletrabajo_empleado_config,Teletrabajo2.group_teletrabajo_manager,1,1,1,1
access_teletrabajo_config_admin,teletrabajo_config_admin,model_teletrabajo_empleado_config,Teletrabajo2.group_teletrabajo_admin,1,1,1,1
```

**Archivo:** `security/teletrabajo_rules.xml`

Añadir tres reglas sobre `teletrabajo.empleado.config`:

- `rule_config_user`: `[('user_id', '=', user.id)]`, grupo base, read+write
- `rule_config_manager`: `['|', ('user_id', '=', user.id), ('parent_user_id', '=', user.id)]`, grupo manager, full
- `rule_config_admin`: `[(1, '=', 1)]`, grupo admin, full

---

## Paso 7: Tests

**Archivo:** `tests/test_calendario.py`

Adaptar `test_04_max_telework_days_constraint` para crear un config y escribir
sobre él, no sobre `hr.employee`.

**Archivo nuevo:** `tests/test_empleado_config.py`

- `test_user_sees_own_config_only`: base user no ve config de otro empleado
- `test_manager_sees_subordinates_config`: manager ve configs de subordinados
- `test_admin_sees_all_configs`: admin ve todo
- `test_validate_creates_base_calendar_records`: action_validate_telework genera los registros base

---

## Paso 8: Cleanup

- Eliminar `action_teletrabajo_mi_perfil` (server action sobre hr.employee)
- Eliminar el menú "Mi Perfil" actual (reemplazado por "Mi Configuración")
- Eliminar vista `view_employee_form_teletrabajo_only`
- Eliminar vista inherit `view_employee_form_inherit_teletrabajo`
  (o reducirla solo al botón stat si se decide conservar)

---

## Archivos afectados (resumen)

**Nuevos:**

- `models/empleado_config.py`
- `views/empleado_config_views.xml`
- `tests/test_empleado_config.py`

**Modificados:**

- `models/__init__.py`
- `models/hr_employee.py`
- `models/calendario_teletrabajo.py`
- `views/hr_employee_views.xml`
- `views/calendario_teletrabajo_views.xml`
- `security/ir.model.access.csv`
- `security/teletrabajo_rules.xml`
- `tests/test_calendario.py`
- `__manifest__.py` (registrar nuevo XML)

---

## Orden de ejecución

1. **Paso 1** (modelo) + **Paso 6** (seguridad) en paralelo
2. **Paso 3** (adaptar calendario) — depende de 1
3. **Paso 4** (hook auto-creación) — depende de 1
4. **Paso 5** (vistas nuevas) — depende de 1, 6
5. **Paso 2** (limpiar hr.employee) — hacer al final para no romper intermedio
6. **Paso 8** (cleanup de código obsoleto)
7. **Paso 7** (tests) — al final, validar todo

---

## Riesgos y mitigaciones

| Riesgo                                                   | Mitigación                                                                                                         |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Datos existentes en `hr.employee.telework_*` se pierden  | Hook post-install que crea `teletrabajo.empleado.config` leyendo los valores antiguos antes de eliminar los campos |
| Los tests existentes rompen                              | Adaptarlos en paso 7 antes de mergear                                                                              |
| La pestaña en ficha de empleado desaparece para HR users | Opcional: botón stat que enlaza al config del empleado                                                             |
| `_compute_available_weekdays` falla si no hay config     | Inicializar valores a False si config no existe todavía                                                            |

---

## Validación final

```bash
odoo -u Teletrabajo2 -d <db> --test-tags=Teletrabajo2
```

**Criterios de aceptación:**

- [ ] Usuario demo puede abrir "Mi Configuración" en el menú Teletrabajo y ver sus días base
- [ ] Usuario demo NO accede a configs de otros empleados
- [ ] Manager ve configs de sus subordinados directos y la suya
- [ ] Admin ve todas las configs
- [ ] Flujo de solicitar/aprobar/rechazar en `teletrabajo.calendario` sigue funcionando sin regresiones
- [ ] Todos los tests de `test_calendario.py` y `test_empleado_config.py` pasan verdes
