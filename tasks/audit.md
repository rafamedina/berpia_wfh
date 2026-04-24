# Auditoría de Código, Teletrabajo2

Fecha: 2026-04-23
Alcance: todo el módulo (`models`, `views`, `security`, `data`, `tests`, `__manifest__`).
Criterios: bad smells, código muerto, duplicación, spaghetti, inconsistencias, bugs latentes.

Leyenda de severidad:

- 🔴 **Crítico**: bug real o riesgo de producción.
- 🟠 **Alto**: deuda técnica grave, refactor necesario.
- 🟡 **Medio**: bad smell, mejora recomendable.
- 🔵 **Bajo**: cosmético o documental.

---

## 1. Bugs

### 1.1 🔴 `request_type="exception"` no existe en el selection

**Archivo**: `models/empleado_config.py:183`

```python
exceptions = self.env["teletrabajo.calendario"].search(
    [
        ("employee_id", "=", self.employee_id.id),
        ("date", ">=", start_date),
        ("date", "<=", end_date),
        ("request_type", "=", "exception"),  # <-- NO EXISTE
        ("state", "=", "approved"),
    ]
)
```

El selection declarado en `calendario_teletrabajo.py:91-102` sólo contiene `base, extra, swap, pattern_change`. El valor `"exception"` nunca matcheará, `exception_weeks` siempre queda vacío, y el cupo semanal de `max_telework_days` no descuenta los días extra ya aprobados.

**Consecuencia**: al revalidar la configuración, se generan días base incluso en semanas donde el empleado ya consumió su cupo con días `extra` aprobados, violando la regla de negocio.

**Fix sugerido**: reemplazar `"exception"` por `"extra"` (o por `("request_type", "in", ["extra", "swap", "pattern_change"])` según la semántica deseada).

### 1.2 🟠 `_compute_name` siempre devuelve el nombre del empleado

**Archivo**: `models/calendario_teletrabajo.py:25-30`

```python
rec.name = f"{employee_name}" if employee_name else type_label or "Nuevo Registro de Teletrabajo"
```

`employee_id` es `required=True`, por lo que el fallback `type_label or "Nuevo Registro..."` nunca se dispara en registros persistidos. El `type_label` se calcula en cada iteración para nada. Además `f"{employee_name}"` duplica `employee_name`.

**Simplificar a**: `rec.name = rec.employee_id.name or "Nuevo Registro de Teletrabajo"`.

### 1.3 🟡 `display_approve_buttons` sin `@api.depends`

**Archivo**: `models/calendario_teletrabajo.py:63`

El compute no declara dependencias. Odoo no lo recalculará al cambiar `employee_id` o tras escrituras; sólo se recomputa cuando se lee explícitamente. Añadir:

```python
@api.depends("employee_id", "employee_id.parent_id.user_id")
def _compute_display_approve_buttons(self):
    ...
```

El mismo problema aplica a `_compute_can_edit_telework_limit` y `_compute_can_edit_telework_days` en `empleado_config.py:74-87`.

---

## 2. Código muerto

### 2.1 🟠 Métodos `action_approve_sum` y `action_approve_sub`

**Archivo**: `models/calendario_teletrabajo.py:332-357`

Ninguno de los dos se invoca desde vistas, workflows ni otros archivos del módulo (verificado con grep). Duplican funcionalidad de `action_approve` con variantes antiguas (suma y sustitución). 26 líneas muertas.

**Acción**: eliminar.

### 2.2 🟠 Plantilla `email_template_teletrabajo_solicitud`

**Archivo**: `data/mail_template_data.xml:4-28`

La plantilla se declara pero nunca se invoca (`send_mail`, `send_and_print_action`, etc. no aparecen en el código). Además, el módulo suprime emails activamente vía `_notify_record_by_email -> return []`. La plantilla es pura basura cargada en cada arranque.

**Acción**: decidir; si se quiere notificar al manager, llamar a `template.send_mail(rec.id)` en `action_requested`; si no, borrar el XML y quitarlo del manifest.

### 2.3 🟡 Menú `menu_teletrabajo_config_propia` comentado

**Archivo**: `views/calendario_teletrabajo_views.xml:146-151`

Bloque comentado con `<!-- -->`. Borrar; está en git si hace falta.

### 2.4 🟡 Dependencia `hr_skills` en manifest

**Archivo**: `__manifest__.py:8`

`hr_skills` está en `depends` pero no se usa en ningún modelo, vista ni regla. Dependencia muerta que alarga el tiempo de instalación.

**Acción**: eliminar de `depends` salvo que exista un requisito externo (ningún archivo del módulo la justifica).

---

## 3. Duplicación (violaciones DRY)

### 3.1 🔴 Mapeo de días de la semana duplicado 5 veces

El patrón `telework_mon -> "0"`, `telework_tue -> "1"`, etc., aparece repetido en:

1. `models/calendario_teletrabajo.py:159-174` (en `_check_replacement_required`).
2. `models/calendario_teletrabajo.py:229-254` (en `action_approve`).
3. `models/calendario_teletrabajo.py:296-309` (en `_compute_available_weekdays`).
4. `models/empleado_config.py:159-172` (en `action_validate_telework`).
5. `models/empleado_config.py:248-256` (en `_check_telework_days_count`).

**Fix**: constante de módulo y helper:

```python
WEEKDAY_FIELDS = (
    ("telework_mon", "0"),
    ("telework_tue", "1"),
    ("telework_wed", "2"),
    ("telework_thu", "3"),
    ("telework_fri", "4"),
    ("telework_sat", "5"),
    ("telework_sun", "6"),
)

def _get_active_weekdays(config):
    return [code for field, code in WEEKDAY_FIELDS if config[field]]
```

Esto elimina unas 60 líneas de duplicación.

### 3.2 🟠 `HrEmployee` y `HrEmployeePublic` son clones literales

**Archivo**: `models/hr_employee.py:5-86`

Los tres métodos (`_compute_telework_count`, `action_view_telework_calendar`, `action_view_telework_config`) están duplicados byte a byte en las dos clases. 35 líneas replicadas.

**Fix**: extraer a un `models.AbstractModel` (mixin) y que ambos hereden, o al menos a funciones privadas del módulo.

### 3.3 🟠 Reglas de registro redundantes

**Archivo**: `security/teletrabajo_rules.xml`

- `rule_teletrabajo_calendario_hierarchy` (base.group_user) y `rule_teletrabajo_calendario_manager` (group_teletrabajo_manager) tienen **dominio idéntico**. Son redundantes porque todo manager es también `base.group_user` (y, además, la regla del grupo user ya le da acceso).
- Mismo caso con `rule_config_user_hierarchy` y `rule_config_manager`.

**Fix**: eliminar las reglas `_manager` duplicadas (la del grupo user ya cubre a managers). Sólo tendría sentido mantenerlas si existiera un caso donde manager necesita más (p. ej. `perm_unlink=True` donde user tiene `False`, que sí ocurre en `config`, por lo tanto la de `config_manager` es la que aporta algo; la de `calendario_manager` es 100% redundante).

### 3.4 🟡 `_sql_constraints` + `@api.constrains` validan lo mismo

**Archivo**: `models/calendario_teletrabajo.py:188-204` vs `312-318`

`_check_unique_date_friendly` y `unique_employee_date` validan unicidad de `(employee_id, date)`. Ambos se disparan en cada write. La constraint SQL es atómica y suficiente; el Python-level sólo existe para dar mensaje "amigable".

**Fix**: mantener sólo el `@api.constrains` (con su mensaje) y eliminar el `_sql_constraints`, o al revés. El `@api.constrains` **también** protege en escrituras multi-row y race-conditions de forma más débil que el sql unique, por lo que la recomendación es: dejar el `unique` SQL e interceptar la `IntegrityError` en `create/write` para convertirla al mensaje amigable.

### 3.5 🟡 `_inverse_manual_request_type` + `@api.onchange` son redundantes

**Archivo**: `models/calendario_teletrabajo.py:124-132`

El `inverse` ya propaga `manual_request_type -> request_type` al guardar, y el compute ya lo lee al revés. El `onchange` duplica el inverse para el caso de edición en formulario. En Odoo 18 con inverse funcional el onchange sobra.

**Fix**: borrar el onchange.

---

## 4. Código spaghetti (métodos largos, múltiples responsabilidades)

### 4.1 🟠 `action_approve` hace cinco cosas distintas

**Archivo**: `models/calendario_teletrabajo.py:206-261` (56 líneas)

Responsabilidades mezcladas:

1. Valida auto-aprobación.
2. Procesa tipo `swap` (unlink del registro previo).
3. Procesa tipo `pattern_change` (remapeo de días, llamada a `action_validate_telework`).
4. Cambia estado.
5. Cierra actividades de mail.

**Fix**: descomponer en `_process_swap_approval`, `_process_pattern_change_approval`, `_check_self_approval`. El método público queda en ~15 líneas legibles.

### 4.2 🟠 `action_validate_telework` hace cuatro cosas en 104 líneas

**Archivo**: `models/empleado_config.py:127-231`

1. Valida permisos.
2. Borra registros base futuros.
3. Calcula excepciones por semana (además con el bug 1.1).
4. Genera los nuevos registros base respetando el cupo.

**Fix**: partir en `_clear_future_base`, `_load_exception_counts`, `_generate_base_records`. Reduce acoplamiento y facilita testing unitario.

### 4.3 🟡 Hack de supresión de emails

**Archivo**: `models/calendario_teletrabajo.py:320-321` y `models/empleado_config.py:124-125`

```python
def _notify_record_by_email(self, message, recipients_data, msg_vals=False, **kwargs):
    return []
```

Override con `return []` silencia TODAS las notificaciones (seguidores incluidos). Si luego se quiere enviar un email puntual (p. ej. la plantilla 2.2), esto lo bloqueará silenciosamente.

**Fix**: eliminar el override y usar `with_context(mail_notify_force_send=False, mail_create_nosubscribe=True)` sólo en los `create/write` que no deben generar correo, o configurar suscripciones apropiadas.

---

## 5. Tests

### 5.1 🟡 Orden y organización

**Archivo**: `tests/test_calendario.py`

- `test_04_max_telework_days_constraint` aparece en el archivo **después** de `test_08`, violando el orden numérico. No rompe nada (Odoo los ejecuta alfabéticamente por nombre de método), pero confunde al leer.
- No hay `test_05_` numérico: saltó de 3 a 5 en la numeración de métodos (hueco).

**Fix**: renumerar y reordenar para que coincida archivo y alfabético.

### 5.2 🟡 Imports dentro de métodos

**Archivo**: `tests/test_calendario.py:156,234`

```python
def test_04_...(self):
    from odoo.exceptions import ValidationError
```

Bad smell; el import ya está disponible al tope del archivo (`AccessError` sí lo está). Mover `ValidationError` al top-level.

### 5.3 🟡 Comentario implementativo en test_08

**Archivo**: `tests/test_calendario.py:186`

```python
# En Odoo 17+ el cache es global por cursor: invalidar antes de cambiar de usuario
rec_emp2.invalidate_recordset(["display_approve_buttons"])
```

CLAUDE.md prohíbe comentarios que expliquen el QUÉ. Este comentario explica una decisión de workaround de Odoo que no es evidente. Aceptable como nota de **por qué**; si se quita, el `invalidate_recordset` solo queda enigmático. Decidir:

- dejarlo (válido, es un WHY sutil), o
- extraer a helper `_refresh_user_dependent_fields(rec, fields)` con nombre auto-explicativo.

### 5.4 🟡 Cobertura ausente

Sin tests para:

- `action_view_telework_calendar` y `action_view_telework_config` (ambos modelos `hr.employee` y `hr.employee.public`).
- `telework_count` compute.
- El flujo completo `pattern_change` (sólo se prueba `swap` y `extra` implícitamente).
- Caso bug 1.1: cupo semanal con días extra aprobados previos.

---

## 6. Vistas y manifiesto

### 6.1 🟡 `teletrabajo_role` oculto salvo admin de sistema

**Archivo**: `views/res_users_views.xml:9`

```xml
<page string="Teletrabajo-Wavext" groups="base.group_system">
```

`base.group_system` = "Administración / Configuración", sólo lo tiene el admin técnico de Odoo. Si el objetivo del rol es que el `group_teletrabajo_admin` lo gestione, cambiar a:

```xml
groups="Teletrabajo2.group_teletrabajo_admin"
```

Esto también explica que el usuario reporte "no veo la pestaña": si su login no está en `base.group_system`, no la ve.

### 6.2 🟡 Metadata de manifest incompleta

**Archivo**: `__manifest__.py:1-8`

```python
"summary": "Teletrabajo2 Summary",
"author": "",
"website": "",
"category": "",
```

Placeholder text en `summary`, campos vacíos. Cosmético pero se refleja en Apps y en informes.

### 6.3 🔵 Falta `<chatter/>` en `calendario_teletrabajo_views.xml`

La vista form de `teletrabajo.calendario` no incluye el widget `<chatter/>` a pesar de que el modelo hereda de `mail.thread` y `mail.activity.mixin`. Si el propósito de la herencia es sólo tracking interno, correcto; si se espera conversación visible en pantalla, falta añadirlo. `empleado_config_views.xml:67` sí lo incluye.

---

## 7. Otros detalles

### 7.1 🔵 Encabezados inconsistentes

`hr_employee.py`, `calendario_teletrabajo.py` y `empleado_config.py` llevan `# -*- coding: utf-8 -*-`. `res_users.py` no. En Python 3 es irrelevante; decidir uno y aplicar uniformemente o eliminarlo de todos.

### 7.2 🔵 Docstrings inconsistentes

Algunos tests tienen docstring (`test_01_privacy_user_access` sí), otros no (`test_07_admin_sees_all` sí, `test_09_*` tampoco). Unificar.

### 7.3 🔵 `ondelete` ausente en varios Many2one

`calendario_teletrabajo.py`:

- `employee_id` sin `ondelete` (default `"set null"`, que dejaría huérfanos los registros si se borra el empleado; probablemente se querría `"cascade"` o `"restrict"`).
- `day_to_replace_id`, `swap_calendar_record_id`: ídem.
- `manager_id` (computed store): menos crítico.

### 7.4 🔵 `docs/reference.md` obsoleto

**Archivo**: `docs/reference.md:10`

```
* `request_type`: `base` (recurrente), `exception` (puntual), `swap` (intercambio).
```

Menciona `exception` (que no existe en el código) y omite `extra` y `pattern_change` (que sí existen). Documentación divergente del código.

---

## Resumen ejecutivo

| Categoría         | Nº hallazgos | Prioridad máxima             |
| ----------------- | ------------ | ---------------------------- |
| Bugs              | 3            | 🔴 1.1 (cupo semanal roto)   |
| Código muerto     | 4            | 🟠 2.1, 2.2                  |
| Duplicación (DRY) | 5            | 🔴 3.1 (mapeo ×5)            |
| Spaghetti         | 3            | 🟠 4.1, 4.2                  |
| Tests             | 4            | 🟡 5.4 (cobertura)           |
| Vistas/manifest   | 3            | 🟡 6.1 (visibilidad pestaña) |
| Cosméticos        | 4            | 🔵                           |

**Total**: 26 hallazgos.

**Recomendación de orden de trabajo**:

1. Arreglar 1.1 (bug del cupo semanal).
2. Arreglar 6.1 (el usuario ya lo está reportando).
3. Extraer 3.1 (constante de weekdays) y de paso simplificar 4.1 y 4.2.
4. Limpieza: 2.1, 2.2, 2.3, 2.4, 3.3.
5. Cobertura: tests del bug 1.1 y de `pattern_change`.
6. Resto, cuando haya tiempo.
