# Auditoría 2 — Teletrabajo2

Fecha: 2026-04-24
Alcance: todos los ficheros Python, XML y CSV del módulo.

---

## CRÍTICO

### C1. `FIELD_TO_CODE` definido pero nunca importado ni usado

**Fichero:** `models/weekday_utils.py:18`

```python
FIELD_TO_CODE = {field: code for field, code in WEEKDAY_FIELDS}
```

Ningún módulo importa este símbolo. Código muerto puro. Confunde sobre si hay algún uso planeado o si se olvidó limpiar.

**Acción:** eliminar la línea.

---

### C2. `@api.depends` con campos fantasma en `_compute_name`

**Fichero:** `models/calendario_teletrabajo.py:27-32`

```python
@api.depends("employee_id", "date", "request_type")
def _compute_name(self):
    for rec in self:
        type_label = dict(self._fields["request_type"].selection).get(rec.request_type, "")
        employee_name = rec.employee_id.name or ""
        rec.name = f"{employee_name}" if employee_name else type_label or "Nuevo Registro de Teletrabajo"
```

`date` y `request_type` aparecen como dependencias pero el cuerpo nunca los usa: `type_label` se calcula pero solo se usa como fallback cuando `employee_name` está vacío, y `date` no aparece en ningún sitio. Odoo recomputa el campo innecesariamente en cada cambio de fecha o tipo, y el nombre resultante no distingue dos solicitudes del mismo empleado.

**Acción:** eliminar `"date"` y `"request_type"` del decorador, o incluirlos en el output del nombre (p.ej. `f"{employee_name} - {rec.date}"`).

---

### C3. `_compute_display_name` sin `@api.depends_context("show_date")`

**Fichero:** `models/calendario_teletrabajo.py:34-39`

```python
def _compute_display_name(self):
    if self.env.context.get("show_date"):
        for rec in self:
            rec.display_name = rec.date.strftime("%d/%m/%Y") if rec.date else rec.name
    else:
        super()._compute_display_name()
```

Accede a `self.env.context.get("show_date")` sin declarar `@api.depends_context("show_date")`. Odoo no invalida el cache del campo cuando el contexto cambia. El resultado: en la vista del formulario de `swap_calendar_record_id` con `context="{'show_date': True}"` los registros del Many2one pueden mostrar el nombre del empleado en vez de la fecha, porque el valor cacheado sin contexto se reutiliza.

**Acción:** añadir `@api.depends_context("show_date")` encima del método.

---

### C4. Assets en manifest apuntan a directorio inexistente

**Fichero:** `__manifest__.py:19-21`

```python
"assets": {
    "web.assets_backend": [
        "Teletrabajo2/static/src/**/*",
    ],
},
```

No existe ningún fichero estático en el módulo. Odoo emite una advertencia en cada upgrade (`Warning: no file found matching Teletrabajo2/static/src/**/*`) y ensucian los logs de producción.

**Acción:** eliminar el bloque `assets` del manifest.

---

## MEDIO

### M1. `write()` duplica la lista de `WEEKDAY_FIELDS` — violación DRY

**Fichero:** `models/empleado_config.py:93-101`

```python
weekday_fields = [
    "telework_mon", "telework_tue", "telework_wed",
    "telework_thu", "telework_fri", "telework_sat", "telework_sun",
]
```

Esta lista ya existe en `weekday_utils.WEEKDAY_FIELDS`. Si se añade un día nuevo en la fuente de verdad, este `write()` no lo capturaría silenciosamente.

**Acción:** sustituir por `weekday_fields = [f for f, _ in WEEKDAY_FIELDS]` (el import de `WEEKDAY_FIELDS` ya existe en este fichero).

---

### M2. `self.env.su` como bypass de autorización

**Fichero:** `models/empleado_config.py:131`

```python
if not (is_admin or is_subordinate or self.env.su):
```

Permite que cualquier código que invoque `action_validate_telework` con `sudo()` eluda la comprobación de que el llamante sea responsable directo del empleado. Automatizaciones, cron jobs o llamadas internas con `sudo()` pasan sin control. Esto convierte el bypass en implícito e invisible.

**Acción:** eliminar `or self.env.su`. Si se necesita llamar desde código interno (p.ej. `_process_pattern_change_approval`), el propio ORM ya llama con el contexto correcto; la comprobación debe mantenerse.

---

### M3. `search_default_employee_id: True` sin filtro de búsqueda definido

**Fichero:** `views/calendario_teletrabajo_views.xml:107`

```xml
<field name="context">{'search_default_employee_id': True}</field>
```

`search_default_<key>` activa un filtro de búsqueda de la vista search con `name="<key>"`. No existe ninguna vista search para `teletrabajo.calendario` en el módulo; Odoo genera una por defecto pero sin ese filtro nombrado. El contexto es silenciosamente inefectivo. El dominio `[('employee_id.user_id', '=', uid)]` ya filtra los datos a nivel de acción.

**Acción:** eliminar ese contexto.

---

### M4. `rule_config_manager` duplica el dominio de `rule_config_user_hierarchy`

**Fichero:** `security/teletrabajo_rules.xml:44-53`

Ambas reglas tienen exactamente el mismo `domain_force`:

```
['|', ('user_id', '=', user.id), ('parent_user_id', '=', user.id)]
```

La única diferencia es `perm_unlink`. Si el dominio cambia en el futuro, hay que actualizarlo en dos sitios. Añadir un comentario explícito que indique que el dominio es intencionalmente idéntico y la regla existe solo para el permiso de unlink.

**Acción:** añadir comentario, o consolidar en una sola regla con la lógica de permisos correcta.

---

### M5. `HrEmployee.create` crea config sin `sudo()`

**Fichero:** `models/hr_employee.py:49-54`

```python
@api.model_create_multi
def create(self, vals_list):
    employees = super().create(vals_list)
    for employee in employees:
        self.env["teletrabajo.empleado.config"].create({"employee_id": employee.id})
    return employees
```

`self.env["teletrabajo.empleado.config"].create(...)` opera con el usuario en curso. Si un manager con permisos de crear empleados no tiene el grupo de administrador de la config, fallará con `AccessError`. Contrastar con `action_view_telework_config` (misma clase) que sí usa `.sudo()`.

**Acción:** usar `self.env["teletrabajo.empleado.config"].sudo().create({"employee_id": employee.id})`.

---

### M6. Captura de `UniqueViolation` sin savepoint explícito

**Fichero:** `models/calendario_teletrabajo.py:169-182`

```python
from psycopg2.errors import UniqueViolation

@api.model_create_multi
def create(self, vals_list):
    try:
        return super().create(vals_list)
    except UniqueViolation as e:
        ...
```

Capturar `psycopg2.errors.UniqueViolation` directamente acopla el código al comportamiento interno del ORM. PostgreSQL pone la transacción en estado de error al lanzar la excepción; Odoo 18 usa savepoints internos en `create()` que permiten recuperarse, pero esto no está garantizado por la API pública. Si el ORM cambia la gestión de savepoints, la excepción puede no capturarse y propagar un error de cursor inválido.

**Acción:** envolver con `self.env.cr.savepoint()` explícito, o capturar en una validación previa vía `@api.constrains` comprobando duplicados antes de insertar.

---

## BAJO

### B1. `test_05` ausente en `test_empleado_config.py`

**Fichero:** `tests/test_empleado_config.py`

Los tests saltan de `test_04_validate_creates_records` a `test_06_hr_hierarchy_access`. Un test fue eliminado sin renumerar. No falla la suite pero indica código eliminado sin documentar.

**Acción:** renumerar o añadir un comentario `# test_05 eliminado: [motivo]`.

---

### B2. Menús de gestión visibles a todos los usuarios internos

**Fichero:** `views/calendario_teletrabajo_views.xml:140-159`

`menu_teletrabajo_equipo` ("Calendario del Equipo") y `menu_teletrabajo_config_root` ("Gestión de Mi Equipo") tienen `groups="base.group_user"`. Un empleado sin subordinados ve ambos menús con contenido vacío (las ir.rules filtran los datos). La UX mejora restringiendo los menús a `group_teletrabajo_manager`.

**Acción:** cambiar `groups` a `Teletrabajo2.group_teletrabajo_manager` en ambos menús.

---

### B3. `_generate_base_records` itera cada día del año con `timedelta(days=1)`

**Fichero:** `models/empleado_config.py:196-210`

365 iteraciones para calcular los días activos no es un problema de rendimiento a esta escala, pero la lógica podría generarse con aritmética directa sobre los días de la semana activos. Anotado para futuras optimizaciones si el horizonte de generación se extiende.

---

## RESUMEN

| ID  | Severidad | Fichero                              | Descripción breve                                  |
| --- | --------- | ------------------------------------ | -------------------------------------------------- |
| C1  | Crítico   | weekday_utils.py:18                  | `FIELD_TO_CODE` nunca importado, código muerto     |
| C2  | Crítico   | calendario_teletrabajo.py:27         | `@api.depends` con `date`/`request_type` fantasma  |
| C3  | Crítico   | calendario_teletrabajo.py:34         | `_compute_display_name` sin `@api.depends_context` |
| C4  | Crítico   | **manifest**.py:19                   | Assets apuntan a directorio inexistente            |
| M1  | Medio     | empleado_config.py:93                | Lista weekday_fields duplicada, viola DRY          |
| M2  | Medio     | empleado_config.py:131               | `self.env.su` como bypass de autorización          |
| M3  | Medio     | calendario_teletrabajo_views.xml:107 | `search_default_employee_id` sin filtro definido   |
| M4  | Medio     | teletrabajo_rules.xml:44             | Dominio idéntico en dos reglas, sin comentario     |
| M5  | Medio     | hr_employee.py:53                    | `create` config sin `sudo()`, riesgo AccessError   |
| M6  | Medio     | calendario_teletrabajo.py:169        | `UniqueViolation` capturada sin savepoint          |
| B1  | Bajo      | test_empleado_config.py              | `test_05` ausente, numeración rota                 |
| B2  | Bajo      | calendario_teletrabajo_views.xml:141 | Menús de gestión visibles a usuarios base          |
| B3  | Bajo      | empleado_config.py:196               | Loop diario O(365), candidato a optimizar          |
