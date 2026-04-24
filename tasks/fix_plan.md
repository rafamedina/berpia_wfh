# Plan de Corrección, Teletrabajo2

Basado en `tasks/audit.md` (26 hallazgos, 2026-04-23).

**Formato**: cada caja `- [ ]` es una acción atómica verificable. Marca `- [x]` al terminar. Los bloques de código están listos para copiar/pegar o adaptar.

**Reglas operativas**:

- ORM primero, nada de SQL directo.
- TDD: cada bug crítico exige test antes del fix.
- No usar rayas largas en código ni comentarios, usar comas, puntos, puntos y coma.
- Entre fases ejecuta la suite completa y sólo continúa si pasa.
- No saltar fases; el orden minimiza conflictos de merge.

Comando de tests (úsalo siempre que veas "ejecuta tests"):

```bash
docker compose -f scripts/docker-compose.test.yml down -v && \
docker compose -f scripts/docker-compose.test.yml run --rm odoo-test-unit 2>&1 | tail -30
```

---

## FASE 0. Preparación

- [ ] 0.1. Leer `tasks/audit.md` completo (no saltar bugs "menores").
- [ ] 0.2. Crear rama de trabajo: `git checkout -b fix/audit-2026-04-23`.
- [ ] 0.3. Verificar baseline: ejecutar la suite de tests. Anotar los 16 que pasan actualmente.
- [ ] 0.4. Confirmar que `models/calendario_teletrabajo.py:63` ya no tiene `import logging; _l = ...` residual (debería estar limpio desde la sesión anterior).

---

## FASE 1. Bug crítico 1.1, cupo semanal con días extra

Archivo: `models/empleado_config.py`. Línea actual `183`.

### 1.1. Test que reproduce el bug (TDD)

- [ ] 1.1.1. Abrir `tests/test_empleado_config.py`.
- [ ] 1.1.2. Añadir este test al final de la clase:

```python
def test_07_extra_days_consume_weekly_quota(self):
    """Los días 'extra' aprobados deben descontarse del cupo semanal al revalidar."""
    config = self.env["teletrabajo.empleado.config"].search(
        [("employee_id", "=", self.employee.id)], limit=1
    )
    # Max 1 día semanal, lunes como base
    config.with_user(self.user_manager).write({
        "max_telework_days": 1,
        "telework_mon": True,
    })
    # Un día extra aprobado el martes de la misma semana (2026-05-05)
    self.env["teletrabajo.calendario"].create({
        "employee_id": self.employee.id,
        "date": Date.to_date("2026-05-05"),
        "state": "approved",
        "request_type": "extra",
        "reason": "Extra puntual",
    })
    config.with_user(self.user_manager).action_validate_telework(
        start_date_override=Date.to_date("2026-05-04")
    )
    # No debe existir un registro 'base' para el lunes 2026-05-04
    base_mon = self.env["teletrabajo.calendario"].search([
        ("employee_id", "=", self.employee.id),
        ("date", "=", Date.to_date("2026-05-04")),
        ("request_type", "=", "base"),
    ])
    self.assertFalse(base_mon, "El cupo semanal debe contar el día extra ya aprobado")
```

- [ ] 1.1.3. Ejecutar tests. Debe fallar `test_07_extra_days_consume_weekly_quota`. Si pasa, el test está mal escrito.

### 1.2. Fix

- [ ] 1.2.1. En `models/empleado_config.py`, localizar la búsqueda de excepciones (antes línea 183):

```python
("request_type", "=", "exception"),
```

- [ ] 1.2.2. Reemplazar por:

```python
("request_type", "in", ("extra", "swap", "pattern_change")),
```

- [ ] 1.2.3. Justificar por comentario de 1 línea sobre el por qué:

```python
# Los registros 'base' nunca deben contarse como excepciones; son los que regeneramos.
```

### 1.3. Verificación

- [ ] 1.3.1. Ejecutar tests. El nuevo test debe pasar en verde.
- [ ] 1.3.2. Ejecutar la suite completa y comprobar que no rompe ningún test previo.
- [ ] 1.3.3. Commit: `fix(empleado_config): count approved extra days against weekly telework quota`.

---

## FASE 2. Visibilidad de la pestaña Teletrabajo-Wavext (hallazgo 6.1)

Archivo: `views/res_users_views.xml`.

- [ ] 2.1. Abrir el archivo.
- [ ] 2.2. Localizar línea 9: `<page string="Teletrabajo-Wavext" groups="base.group_system">`.
- [ ] 2.3. Reemplazar el atributo `groups` por:

```xml
groups="Teletrabajo2.group_teletrabajo_admin"
```

- [ ] 2.4. Actualizar el módulo en el entorno dev: `./scripts/run-dev.sh update tele2`.
- [ ] 2.5. Entrar con el usuario admin funcional y verificar que la pestaña aparece.
- [ ] 2.6. Entrar con un usuario sin rol admin y confirmar que NO aparece.
- [ ] 2.7. Ejecutar tests (no debería afectar, pero verificamos).
- [ ] 2.8. Commit: `fix(views): allow teletrabajo admins to manage telework role on res.users`.

---

## FASE 3. DRY, constante WEEKDAY_FIELDS (hallazgo 3.1)

El mapeo L-M-X-J-V-S-D está duplicado 5 veces. Lo centralizamos.

### 3.1. Crear el helper

- [ ] 3.1.1. Crear archivo nuevo `models/weekday_utils.py` con contenido:

```python
# -*- coding: utf-8 -*-
"""Helpers de mapeo de días semanales para teletrabajo.

WEEKDAY_FIELDS es la única fuente de verdad del orden y relación entre
los Boolean de `teletrabajo.empleado.config` y el código ISO (L=0 ... D=6).
"""

WEEKDAY_FIELDS = (
    ("telework_mon", "0"),
    ("telework_tue", "1"),
    ("telework_wed", "2"),
    ("telework_thu", "3"),
    ("telework_fri", "4"),
    ("telework_sat", "5"),
    ("telework_sun", "6"),
)

CODE_TO_FIELD = {code: field for field, code in WEEKDAY_FIELDS}
FIELD_TO_CODE = {field: code for field, code in WEEKDAY_FIELDS}


def get_active_weekday_codes(config):
    """Devuelve los códigos ISO activos en una config.

    :param config: recordset singleton de teletrabajo.empleado.config
    :return: lista de str (['0', '2', '4'] por ejemplo)
    """
    return [code for field, code in WEEKDAY_FIELDS if config[field]]
```

- [ ] 3.1.2. Añadirlo al `models/__init__.py`. La línea actual es:

```python
from . import calendario_teletrabajo, empleado_config, hr_employee, res_users
```

No tiene submodulo weekday_utils; se importa SOLO donde se use, no en `__init__.py`, porque es un helper, no un modelo. Confirmar que el archivo vive pero no se carga como modelo.

### 3.2. Sustituir en `empleado_config.py`

- [ ] 3.2.1. Añadir al tope del archivo:

```python
from .weekday_utils import WEEKDAY_FIELDS, get_active_weekday_codes
```

- [ ] 3.2.2. En `action_validate_telework`, reemplazar el bloque `active_days` (aprox. líneas 158-172):

```python
active_days = []
if self.telework_mon:
    active_days.append(0)
# ... (resto de ifs)
```

Por:

```python
active_days = [int(code) for code in get_active_weekday_codes(self)]
```

- [ ] 3.2.3. En `_check_telework_days_count` (aprox. líneas 248-256), reemplazar:

```python
days_selected = [
    rec.telework_mon,
    rec.telework_tue,
    ...
]
count = sum(1 for day in days_selected if day)
```

Por:

```python
count = sum(1 for field, _ in WEEKDAY_FIELDS if rec[field])
```

### 3.3. Sustituir en `calendario_teletrabajo.py`

- [ ] 3.3.1. Añadir al tope del archivo:

```python
from .weekday_utils import WEEKDAY_FIELDS, FIELD_TO_CODE, get_active_weekday_codes
```

- [ ] 3.3.2. En `_check_replacement_required` (aprox. líneas 159-174), reemplazar el bloque `if config.telework_mon: days_selected.append("0") ...` por:

```python
days_selected = get_active_weekday_codes(config) if config else []
```

- [ ] 3.3.3. En `action_approve`, sub-bloque `pattern_change` (aprox. líneas 228-254), reemplazar el if/elif chain de `old_code = ...` y el dict `mapping = {...}` por:

```python
if rec.day_to_replace_id:
    old_code = rec.day_to_replace_id.code
else:
    old_code = next(iter(get_active_weekday_codes(config)), "")

new_code = str(rec.date.weekday())
vals = {}
if old_code:
    vals[CODE_TO_FIELD[old_code]] = False
vals[CODE_TO_FIELD[new_code]] = True
config.write(vals)
```

Y añade al import: `from .weekday_utils import WEEKDAY_FIELDS, FIELD_TO_CODE, CODE_TO_FIELD, get_active_weekday_codes` (actualizar el punto 3.3.1).

- [ ] 3.3.4. En `_compute_available_weekdays` (aprox. líneas 286-310), reemplazar los siete `if config.telework_mon: codes.append("0")` por:

```python
codes = get_active_weekday_codes(config) if config else []
```

### 3.4. Verificación

- [ ] 3.4.1. Ejecutar tests. Deben seguir pasando los 17 (16 originales + el nuevo de fase 1).
- [ ] 3.4.2. Revisar con `git diff` que no queda un solo `telework_mon: append` disperso.
- [ ] 3.4.3. Commit: `refactor: centralize weekday field mapping in weekday_utils`.

---

## FASE 4. Eliminar código muerto (hallazgos 2.1 a 2.4)

### 4.1. Métodos huérfanos `action_approve_sum` y `action_approve_sub`

- [ ] 4.1.1. Grep final de seguridad:

```bash

```

Usa la herramienta Grep con pattern `action_approve_sum|action_approve_sub` en todo el módulo. Confirma que sólo aparecen en `models/calendario_teletrabajo.py`.

- [ ] 4.1.2. Eliminar las funciones `action_approve_sum` y `action_approve_sub` completas (aprox. líneas 332-357).
- [ ] 4.1.3. Ejecutar tests, deben seguir pasando.

### 4.2. Plantilla de email nunca usada

- [ ] 4.2.1. Grep `send_mail|email_template_teletrabajo_solicitud` en todo el módulo. Confirma que no se invoca.
- [ ] 4.2.2. Eliminar `data/mail_template_data.xml`.
- [ ] 4.2.3. Eliminar de `__manifest__.py` la línea:

```python
"data/mail_template_data.xml",
```

- [ ] 4.2.4. Ejecutar tests.

### 4.3. Menú comentado

- [ ] 4.3.1. En `views/calendario_teletrabajo_views.xml`, eliminar el bloque de comentario XML entre líneas 146 y 151 (`<!-- <menuitem id="menu_teletrabajo_config_propia" ... /> -->`).

### 4.4. Dependencia `hr_skills` no usada

- [ ] 4.4.1. Grep `hr_skills` en `models/` y `views/`. Confirmar que no hay referencias.
- [ ] 4.4.2. En `__manifest__.py:8`, cambiar:

```python
"depends": ["base", "web", "hr", "hr_skills", "mail"],
```

por:

```python
"depends": ["base", "web", "hr", "mail"],
```

- [ ] 4.4.3. Ejecutar tests.
- [ ] 4.4.4. Commit: `chore: remove dead code and unused dependencies`.

---

## FASE 5. Reglas de registro redundantes (hallazgo 3.3)

Archivo: `security/teletrabajo_rules.xml`.

- [ ] 5.1. Confirmar que `rule_teletrabajo_calendario_manager` (aprox. líneas 19-28) tiene exactamente el mismo `domain_force` que `rule_teletrabajo_calendario_hierarchy` y los mismos `perm_*`. Si es así, eliminarla.
- [ ] 5.2. Ejecutar tests `test_02_privacy_manager_access` y `test_06_manager_scope_boundary` para confirmar que el acceso del manager sigue funcionando (la regla del grupo `base.group_user` ya cubre).
- [ ] 5.3. **NO eliminar** `rule_config_manager`: tiene `perm_unlink=True` mientras que `rule_config_user_hierarchy` tiene `perm_unlink=False`. Sí aporta.
- [ ] 5.4. Commit: `refactor(security): remove redundant manager rule for calendario`.

---

## FASE 6. Spaghetti en `action_approve` (hallazgo 4.1)

Archivo: `models/calendario_teletrabajo.py`.

- [ ] 6.1. Dividir la función actual de 56 líneas en 3 métodos privados.

Reemplazar el bloque completo por:

```python
def action_approve(self):
    for rec in self:
        rec._check_self_approval()
        if rec.request_type == "swap":
            rec._process_swap_approval()
        elif rec.request_type == "pattern_change":
            rec._process_pattern_change_approval()
        rec.state = "approved"
        rec._feedback_activities()

def _check_self_approval(self):
    self.ensure_one()
    if self.employee_id.user_id == self.env.user and not self.env.user._is_teletrabajo_admin():
        raise ValidationError(
            _("No puedes aprobar tu propia solicitud de teletrabajo. Debe hacerlo tu responsable directo.")
        )

def _process_swap_approval(self):
    self.ensure_one()
    if not self.swap_calendar_record_id:
        raise ValidationError(_("Debes seleccionar qué día aprobado quieres sustituir."))
    self.swap_calendar_record_id.unlink()

def _process_pattern_change_approval(self):
    self.ensure_one()
    config = (
        self.env["teletrabajo.empleado.config"]
        .sudo()
        .search([("employee_id", "=", self.employee_id.id)], limit=1)
    )
    if not config:
        return

    if self.day_to_replace_id:
        old_code = self.day_to_replace_id.code
    else:
        old_code = next(iter(get_active_weekday_codes(config)), "")

    new_code = str(self.date.weekday())
    vals = {}
    if old_code:
        vals[CODE_TO_FIELD[old_code]] = False
    vals[CODE_TO_FIELD[new_code]] = True
    config.write(vals)
    config.action_validate_telework(start_date_override=self.date)
```

- [ ] 6.2. Ejecutar tests. Validar especialmente `test_03_create_restriction`, `test_09_teletrabajo_role_admin_self_approve` y `test_10_sin_rol_no_self_approve`.
- [ ] 6.3. Commit: `refactor(calendario): split action_approve into single-responsibility helpers`.

---

## FASE 7. Spaghetti en `action_validate_telework` (hallazgo 4.2)

Archivo: `models/empleado_config.py`.

- [ ] 7.1. Extraer tres helpers privados en el mismo modelo.

Insertar después de `action_validate_telework` (no reemplazar aún):

```python
def _clear_future_base_records(self, start_date):
    self.ensure_one()
    self.env["teletrabajo.calendario"].search([
        ("employee_id", "=", self.employee_id.id),
        ("date", ">=", start_date),
        ("request_type", "=", "base"),
        ("state", "not in", ["rejected"]),
    ]).unlink()

def _load_exception_counts(self, start_date, end_date):
    self.ensure_one()
    exceptions = self.env["teletrabajo.calendario"].search([
        ("employee_id", "=", self.employee_id.id),
        ("date", ">=", start_date),
        ("date", "<=", end_date),
        # Los registros 'base' nunca deben contarse como excepciones.
        ("request_type", "in", ("extra", "swap", "pattern_change")),
        ("state", "=", "approved"),
    ])
    counts = {}
    for ex in exceptions:
        isoweek = ex.date.isocalendar()[:2]
        counts[isoweek] = counts.get(isoweek, 0) + 1
    return counts

def _generate_base_records(self, start_date, end_date, active_days, exception_counts):
    self.ensure_one()
    existing_dates = set(self.env["teletrabajo.calendario"].search([
        ("employee_id", "=", self.employee_id.id),
        ("date", ">=", start_date),
        ("date", "<=", end_date),
    ]).mapped("date"))

    vals_list = []
    current = start_date
    while current <= end_date:
        if current.weekday() in active_days:
            isoweek = current.isocalendar()[:2]
            if exception_counts.get(isoweek, 0) < self.max_telework_days:
                if current not in existing_dates:
                    vals_list.append({
                        "employee_id": self.employee_id.id,
                        "date": current,
                        "state": "approved",
                        "request_type": "base",
                    })
                    exception_counts[isoweek] = exception_counts.get(isoweek, 0) + 1
        current += timedelta(days=1)

    if vals_list:
        self.env["teletrabajo.calendario"].with_context(
            mail_notify_force_send=False,
            mail_auto_subscribe_notify=False,
            mail_create_nosubscribe=True,
        ).create(vals_list)
```

- [ ] 7.2. Sustituir el cuerpo actual de `action_validate_telework` por:

```python
def action_validate_telework(self, start_date_override=False):
    self.ensure_one()
    is_admin = self.env.user._is_teletrabajo_admin()
    is_subordinate = self.employee_id.parent_id.user_id == self.env.user
    if not (is_admin or is_subordinate or self.env.su):
        raise ValidationError(
            _("Solo el responsable directo puede validar la configuración de teletrabajo de %s.")
            % self.employee_id.name
        )

    self.telework_state = "validated"
    start_date = start_date_override or fields.Date.today()
    end_date = start_date + timedelta(days=365)

    self._clear_future_base_records(start_date)

    active_days = [int(code) for code in get_active_weekday_codes(self)]
    if not active_days:
        return True

    exception_counts = self._load_exception_counts(start_date, end_date)
    self._generate_base_records(start_date, end_date, active_days, exception_counts)
    return True
```

- [ ] 7.3. Ejecutar tests. Atención especial a `test_04_validate_creates_records` y al nuevo `test_07_extra_days_consume_weekly_quota`.
- [ ] 7.4. Commit: `refactor(empleado_config): split action_validate_telework into helpers`.

---

## FASE 8. Mixin para `hr.employee` y `hr.employee.public` (hallazgo 3.2)

Archivo: `models/hr_employee.py`.

- [ ] 8.1. Crear el AbstractModel al principio del archivo, antes de `class HrEmployee`:

```python
class TeletrabajoEmployeeMixin(models.AbstractModel):
    _name = "teletrabajo.employee.mixin"
    _description = "Acciones y campos comunes de teletrabajo para hr.employee y hr.employee.public"

    telework_count = fields.Integer(
        compute="_compute_telework_count",
        string="Registros Teletrabajo",
    )

    def _compute_telework_count(self):
        for rec in self:
            rec.telework_count = self.env["teletrabajo.calendario"].search_count(
                [("employee_id", "=", rec.id)]
            )

    def action_view_telework_calendar(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Calendario de Teletrabajo"),
            "res_model": "teletrabajo.calendario",
            "view_mode": "calendar,list,form",
            "domain": [("employee_id", "=", self.id)],
            "context": {"default_employee_id": self.id},
            "target": "current",
        }

    def action_view_telework_config(self):
        self.ensure_one()
        Config = self.env["teletrabajo.empleado.config"].sudo()
        config = Config.search([("employee_id", "=", self.id)], limit=1)
        if not config:
            config = Config.create({"employee_id": self.id})
        return {
            "type": "ir.actions.act_window",
            "name": _("Configuración de Teletrabajo"),
            "res_model": "teletrabajo.empleado.config",
            "view_mode": "form",
            "res_id": config.id,
            "target": "current",
        }
```

- [ ] 8.2. Reemplazar `HrEmployee` y `HrEmployeePublic` por:

```python
class HrEmployee(models.Model):
    _name = "hr.employee"
    _inherit = ["hr.employee", "teletrabajo.employee.mixin"]

    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        for employee in employees:
            self.env["teletrabajo.empleado.config"].create({"employee_id": employee.id})
        return employees


class HrEmployeePublic(models.Model):
    _name = "hr.employee.public"
    _inherit = ["hr.employee.public", "teletrabajo.employee.mixin"]
```

- [ ] 8.3. Actualizar `ir.model.access.csv` para dar permisos al nuevo modelo abstracto: **NO hace falta**, los AbstractModel no necesitan reglas de acceso propias.
- [ ] 8.4. Ejecutar tests.
- [ ] 8.5. Arrancar dev y comprobar que los botones statinfo de `Config Teletrabajo` y `Teletrabajo` siguen apareciendo en la ficha de empleado.
- [ ] 8.6. Commit: `refactor(hr_employee): extract telework methods into AbstractModel mixin`.

---

## FASE 9. Redundancias (hallazgos 3.4 y 3.5)

### 9.1. Unificar la validación unique (3.4)

Archivo: `models/calendario_teletrabajo.py`.

- [ ] 9.1.1. En el modelo, importar `IntegrityError`:

```python
from psycopg2.errors import UniqueViolation
```

- [ ] 9.1.2. Mantener el `_sql_constraints` (es atómico y necesario para race conditions).
- [ ] 9.1.3. Eliminar el método `_check_unique_date_friendly` (aprox. líneas 188-204).
- [ ] 9.1.4. Sobreescribir `create` para convertir `UniqueViolation` en `ValidationError` amigable. Añadir:

```python
@api.model_create_multi
def create(self, vals_list):
    try:
        return super().create(vals_list)
    except UniqueViolation as e:
        # Extraer fecha del primer vals que tenga date para el mensaje
        sample_date = next((v.get("date") for v in vals_list if v.get("date")), None)
        raise ValidationError(
            _(
                "Ya tienes un registro de teletrabajo para el %s.\n\n"
                "CONSEJO: si quieres CAMBIAR un día por otro, usa 'Nueva Fecha' con el día libre "
                "y elige el día actual de teletrabajo en 'Día que quieres cancelar'."
            )
            % (sample_date.strftime("%d/%m/%Y") if sample_date else "")
        ) from e
```

- [ ] 9.1.5. Ejecutar tests. `test_07_admin_sees_all` crea dos registros con misma fecha para distintos empleados, debe seguir funcionando.

### 9.2. Eliminar onchange redundante (3.5)

- [ ] 9.2.1. En `models/calendario_teletrabajo.py`, eliminar `_onchange_manual_request_type` (aprox. líneas 129-132). El `inverse` + `@api.depends` del compute son suficientes en formulario.
- [ ] 9.2.2. Ejecutar tests.
- [ ] 9.2.3. Arrancar dev, crear una solicitud en UI y cambiar el `manual_request_type`, comprobar que `request_type` se propaga al guardar.
- [ ] 9.2.4. Commit: `refactor(calendario): unify unique validation and drop redundant onchange`.

---

## FASE 10. Computes que dependen del usuario (hallazgo 1.3)

Context7 confirma que `env.user` no puede ir en `@api.depends`; el patrón correcto para recalcular al cambiar usuario es `@api.depends_context('uid')`.

### 10.1. `calendario_teletrabajo.py`

- [ ] 10.1.1. En `_compute_can_edit_employee_id` (aprox. líneas 52-56), cambiar:

```python
@api.depends("employee_id")
def _compute_can_edit_employee_id(self):
```

por:

```python
@api.depends_context("uid")
def _compute_can_edit_employee_id(self):
```

(el campo no depende de `employee_id`, depende únicamente del usuario activo).

- [ ] 10.1.2. En `_compute_display_approve_buttons`, añadir el decorador:

```python
@api.depends_context("uid")
@api.depends("employee_id", "employee_id.parent_id.user_id")
def _compute_display_approve_buttons(self):
```

### 10.2. `empleado_config.py`

- [ ] 10.2.1. `_compute_can_edit_telework_limit` y `_compute_can_edit_telework_days`: añadir a ambos:

```python
@api.depends_context("uid")
@api.depends("employee_id", "employee_id.parent_id.user_id", "user_id")
def _compute_can_edit_telework_limit(self):
```

y análogo para `_compute_can_edit_telework_days`.

### 10.3. Verificación

- [ ] 10.3.1. Ejecutar tests. `test_08_display_approve_buttons` sigue necesitando `invalidate_recordset` porque el cambio de usuario dentro del mismo cursor no dispara recómputo automático. Confirmar que el test sigue pasando.
- [ ] 10.3.2. Commit: `fix(computes): declare uid context dependency on user-aware fields`.

---

## FASE 11. Eliminar el hack `_notify_record_by_email` (hallazgo 4.3)

### 11.1. `calendario_teletrabajo.py`

- [ ] 11.1.1. Eliminar el método `_notify_record_by_email` (aprox. líneas 320-321).
- [ ] 11.1.2. En `action_requested` (aprox. líneas 323-330), ya se usa `mail_notify_force_send=False`; confirmar que no dispara errores sin el override.
- [ ] 11.1.3. Si aparece el error "configure la dirección de correo electrónico del remitente" en UI durante pruebas, añadir en cada `create` de registros base y en `message_post` el context `{"mail_create_nosubscribe": True}` y `{"mail_notify_force_send": False}` donde proceda, no vía override global.

### 11.2. `empleado_config.py`

- [ ] 11.2.1. Eliminar el método `_notify_record_by_email` (aprox. líneas 124-125).
- [ ] 11.2.2. El `create` masivo en `_generate_base_records` ya usa `with_context(mail_create_nosubscribe=True, mail_notify_force_send=False, mail_auto_subscribe_notify=False)`. Correcto.

### 11.3. Verificación

- [ ] 11.3.1. Ejecutar tests.
- [ ] 11.3.2. Desde dev, iniciar sesión con un usuario sin email, crear una solicitud y aprobarla. Si Odoo se queja por el remitente, el hack era necesario; en ese caso documentar y revertir ESTA fase solamente.
- [ ] 11.3.3. Commit (si la verificación manual pasó): `refactor: drop blanket email-notification override; use scoped context instead`.

---

## FASE 12. Tests (hallazgos 5.1 a 5.4)

### 12.1. Orden y numeración

- [ ] 12.1.1. En `tests/test_calendario.py`, mover `test_04_max_telework_days_constraint` físicamente entre `test_03_create_restriction` y `test_05_user_cannot_write_other`. No altera ejecución pero mejora la lectura.

### 12.2. Imports

- [ ] 12.2.1. Subir `from odoo.exceptions import ValidationError, AccessError` al tope de `tests/test_calendario.py`.
- [ ] 12.2.2. Eliminar los `from odoo.exceptions import ValidationError` dentro de `test_04` y `test_10`.

### 12.3. Cobertura nueva

- [ ] 12.3.1. Añadir test para `telework_count` y `action_view_telework_calendar`. En `tests/test_calendario.py`, al final:

```python
def test_12_telework_count_and_action(self):
    """Compute telework_count y acción abren el calendario del empleado."""
    self.env["teletrabajo.calendario"].create({
        "employee_id": self.employee_2.id,
        "date": Date.to_date("2026-09-01"),
        "reason": "count test",
    })
    self.assertEqual(self.employee_2.telework_count, 1)
    action = self.employee_2.action_view_telework_calendar()
    self.assertEqual(action["res_model"], "teletrabajo.calendario")
    self.assertIn(("employee_id", "=", self.employee_2.id), action["domain"])
```

- [ ] 12.3.2. Añadir test para `action_view_telework_config` que confirme auto-creación si no existe:

```python
def test_13_action_view_telework_config_autocreates(self):
    """Si no hay config, action_view_telework_config la crea."""
    emp = self.env["hr.employee"].create({"name": "SinConfig"})
    self.env["teletrabajo.empleado.config"].search(
        [("employee_id", "=", emp.id)]
    ).unlink()
    action = emp.action_view_telework_config()
    self.assertTrue(action["res_id"])
    self.assertTrue(
        self.env["teletrabajo.empleado.config"].browse(action["res_id"]).exists()
    )
```

- [ ] 12.3.3. Añadir test para el flujo `pattern_change`:

```python
def test_14_pattern_change_swaps_base_day(self):
    """Aprobar un pattern_change intercambia el día base activo."""
    config = self.env["teletrabajo.empleado.config"].search(
        [("employee_id", "=", self.employee_2.id)], limit=1
    )
    config.write({"max_telework_days": 1, "telework_mon": True})
    # Solicitud para pasar de lunes a miércoles a partir de 2026-10-07 (mie)
    rec = self.env["teletrabajo.calendario"].create({
        "employee_id": self.employee_2.id,
        "date": Date.to_date("2026-10-07"),
        "state": "requested",
        "request_type": "pattern_change",
        "reason": "Move to Wednesday",
    })
    rec.with_user(self.user_manager).action_approve()
    self.assertFalse(config.telework_mon, "Lunes debe desactivarse")
    self.assertTrue(config.telework_wed, "Miércoles debe activarse")
```

- [ ] 12.3.4. Ejecutar tests, todos deben pasar.
- [ ] 12.3.5. Commit: `test: broaden coverage for telework actions and pattern_change flow`.

---

## FASE 13. Vistas y manifest (hallazgos 6.2, 6.3)

### 13.1. Metadata

- [ ] 13.1.1. En `__manifest__.py`, sustituir los campos placeholder:

```python
"name": "Teletrabajo2",
"version": "18.0.1.0.0",
"summary": "Gestión de días de teletrabajo por empleado",
"author": "Wavext",
"website": "https://wavext.com",
"category": "Human Resources/Remote Work",
```

(Ajusta autor y sitio web a lo que corresponda; si no se conoce, deja cadenas vacías pero no placeholder como "Teletrabajo2 Summary").

### 13.2. Chatter en calendario

- [ ] 13.2.1. Decisión: ¿queremos chatter visible en la ficha de `teletrabajo.calendario`? Si sí, en `views/calendario_teletrabajo_views.xml`, después de `</sheet>` y antes de `</form>`, añadir:

```xml
<chatter/>
```

Si no, dejarlo. Como el modelo hereda `mail.thread`, los mensajes se registran; sólo el widget es lo opcional. Recomendado: añadirlo por consistencia con `empleado_config`.

- [ ] 13.2.2. Ejecutar tests.
- [ ] 13.2.3. Commit: `chore(manifest): fill module metadata; add chatter to calendario form`.

---

## FASE 14. Cosméticos (hallazgos 7.1 a 7.4)

- [ ] 14.1. Encabezados: decidir si mantener o eliminar `# -*- coding: utf-8 -*-` en todos los `.py`. Python 3 no lo necesita. Recomendado: eliminar de todos los archivos del módulo.
- [ ] 14.2. Docstrings de tests: añadir docstring de una línea en los tests que no lo tengan (`test_07_admin_sees_all` sí, pero revisa los `test_09_`, `test_10_`, `test_11_`).
- [ ] 14.3. `ondelete` explícito en Many2one de `calendario_teletrabajo.py`:
  - `employee_id`: añadir `ondelete="cascade"`.
  - `day_to_replace_id`: añadir `ondelete="restrict"`.
  - `swap_calendar_record_id`: añadir `ondelete="set null"`.
- [ ] 14.4. `docs/reference.md`: corregir la línea sobre `request_type`. Reemplazar:

```
* `request_type`: `base` (recurrente), `exception` (puntual), `swap` (intercambio).
```

por:

```
* `request_type`: `base` (recurrente), `extra` (puntual), `swap` (intercambio de día), `pattern_change` (cambio de día base).
```

- [ ] 14.5. Ejecutar tests.
- [ ] 14.6. Commit: `chore: align metadata, docstrings, ondelete and reference docs`.

---

## FASE 15. Verificación final

- [ ] 15.1. `git status` limpio salvo los commits planificados.
- [ ] 15.2. Ejecutar la suite completa una última vez. Todos los tests (los 16 iniciales + 4 nuevos = 20) deben pasar.
- [ ] 15.3. Actualizar el módulo en dev: `./scripts/run-dev.sh update tele2`. Comprobar en UI:
  - [ ] Crear una solicitud `extra`, aprobar con el manager.
  - [ ] Crear una solicitud `pattern_change`, aprobar, verificar que la config cambió.
  - [ ] Crear una solicitud `swap`, aprobar, verificar que el día antiguo desapareció.
  - [ ] Como admin, entrar al formulario de `res.users` y confirmar que aparece la pestaña `Teletrabajo-Wavext`.
  - [ ] Como usuario con `teletrabajo_role = "admin"`, aprobar su propia solicitud.
- [ ] 15.4. Actualizar `tasks/audit.md`: marcar cada hallazgo como `✅ RESUELTO` o dejar justificación de por qué se pospuso.
- [ ] 15.5. Crear PR con descripción que enumere las 14 fases. Título sugerido: `refactor: audit fixes, DRY, bug 1.1 y saneamiento del módulo`.

---

## Registro de problemas encontrados durante la ejecución

(Usa esta sección para apuntar cualquier desviación del plan. Un item por línea con formato `FASE X.Y: descripción`.)

- [ ]
- [ ]
- [ ]
