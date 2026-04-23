# Feature: Rol Administrador Teletrabajo-Wavext en usuarios

## Objetivo

Añadir un campo "Teletrabajo-Wavext" en la ficha de usuario de Odoo (Settings > Users).
Por defecto vacío: módulo funciona igual que ahora. Si se establece en "Administrador",
ese usuario puede aprobar sus propias solicitudes y validar su configuración base sin
necesitar aprobación del manager, aunque tenga gerente asignado.

---

## Paso 1 — Crear `models/res_users.py`

- [ ] Crear el archivo `models/res_users.py` con el siguiente contenido exacto:

```python
from odoo import fields, models

class ResUsers(models.Model):
    _inherit = "res.users"

    teletrabajo_role = fields.Selection(
        [("admin", "Administrador")],
        string="Teletrabajo-Wavext",
        default=False,
    )
```

## Paso 2 — Registrar el modelo en `models/__init__.py`

- [ ] Abrir `models/__init__.py`
- [ ] Añadir la línea `from . import res_users` junto al resto de imports

## Paso 3 — Crear `views/res_users_views.xml`

- [ ] Crear el archivo `views/res_users_views.xml`
- [ ] Añadir un `ir.ui.view` que herede de `base.view_users_form` con un `xpath`
      que inserte el campo `teletrabajo_role` en un nuevo `<group string="Teletrabajo-Wavext">`
      dentro del notebook de la ficha de usuario, visible solo si el usuario tiene
      el grupo `base.group_system` (administrador de Odoo)

```xml
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <record id="view_users_form_teletrabajo" model="ir.ui.view">
        <field name="name">res.users.form.teletrabajo</field>
        <field name="model">res.users</field>
        <field name="inherit_id" ref="base.view_users_form"/>
        <field name="arch" type="xml">
            <xpath expr="//notebook" position="inside">
                <page string="Teletrabajo-Wavext" groups="base.group_system">
                    <group>
                        <field name="teletrabajo_role"/>
                    </group>
                </page>
            </xpath>
        </field>
    </record>
</odoo>
```

## Paso 4 — Registrar la vista en `__manifest__.py`

- [ ] Abrir `__manifest__.py`
- [ ] En la lista `"data"`, añadir `"views/res_users_views.xml"` antes de las vistas de calendario

## Paso 5 — Añadir helper `_is_teletrabajo_admin` en `res.users`

- [ ] Abrir `models/res_users.py`
- [ ] Añadir el método siguiente en la clase `ResUsers`:

```python
def _is_teletrabajo_admin(self):
    """Devuelve True si el usuario tiene rol admin de teletrabajo o pertenece al grupo admin."""
    self.ensure_one()
    return (
        self.teletrabajo_role == "admin"
        or self.has_group("Teletrabajo2.group_teletrabajo_admin")
    )
```

## Paso 6 — Adaptar `action_approve` en `calendario_teletrabajo.py`

- [ ] Abrir `models/calendario_teletrabajo.py`
- [ ] Localizar el método `action_approve`
- [ ] Encontrar la línea que comprueba auto-aprobación:
  ```python
  if rec.employee_id.user_id == self.env.user and not is_admin:
  ```
- [ ] Reemplazarla por:
  ```python
  if rec.employee_id.user_id == self.env.user and not self.env.user._is_teletrabajo_admin():
  ```
- [ ] Eliminar la variable `is_admin` del inicio del método si ya no se usa en ningún otro sitio del mismo método (verificar antes de borrar)

## Paso 7 — Adaptar `_compute_display_approve_buttons` en `calendario_teletrabajo.py`

- [ ] Localizar el método `_compute_display_approve_buttons`
- [ ] Encontrar la condición que controla `is_admin`:
  ```python
  is_admin = self.env.user.has_group("Teletrabajo2.group_teletrabajo_admin")
  ```
- [ ] Reemplazarla por:
  ```python
  is_admin = self.env.user._is_teletrabajo_admin()
  ```
- [ ] Verificar que la lógica dentro del método sigue correcta: el admin (incluido el rol) ve los botones de aprobación incluso en sus propios registros

## Paso 8 — Adaptar `action_validate_telework` en `empleado_config.py`

- [ ] Abrir `models/empleado_config.py`
- [ ] Localizar el método `action_validate_telework`
- [ ] Encontrar la comprobación de permisos:
  ```python
  if not (is_admin or is_subordinate or self.env.su):
  ```
- [ ] Reemplazar las líneas de `is_admin` e `is_subordinate` por:
  ```python
  is_teletrabajo_admin = self.env.user._is_teletrabajo_admin()
  is_subordinate = self.employee_id.parent_id.user_id == self.env.user
  is_own = self.employee_id.user_id == self.env.user
  ```
- [ ] Reemplazar la condición de guardia por:
  ```python
  if not (is_teletrabajo_admin or is_subordinate or self.env.su):
  ```
  Nota: `is_own` está incluido porque el teletrabajo-admin puede validar su propio config

## Paso 9 — Adaptar el `write` de permisos en `empleado_config.py`

- [ ] Localizar el método `write` en `TeletrabajoEmpleadoConfig`
- [ ] Encontrar la comprobación de `max_telework_days`:
  ```python
  if not (is_admin or is_subordinate):
  ```
- [ ] Reemplazar al inicio del bucle `for rec in self`:
  ```python
  is_teletrabajo_admin = self.env.user._is_teletrabajo_admin()
  is_own = rec.user_id == self.env.user
  is_subordinate = rec.employee_id.parent_id.user_id == self.env.user
  ```
- [ ] Reemplazar la condición de `max_telework_days`:
  ```python
  if not (is_teletrabajo_admin or is_subordinate):
  ```
- [ ] Reemplazar la condición de días base:
  ```python
  if not (is_teletrabajo_admin or is_own or is_subordinate):
  ```

## Paso 10 — Revisar `security/teletrabajo_rules.xml`

- [ ] Abrir `security/teletrabajo_rules.xml`
- [ ] Localizar la regla de `teletrabajo.empleado.config` para usuarios base
      (la que filtra por `user_id = uid`)
- [ ] Verificar que un usuario con `teletrabajo_role = 'admin'` puede leer y escribir
      su propio config. Si la regla ya usa `user_id = uid`, el acceso está cubierto sin cambios
- [ ] Si existe una regla que bloquea escritura sobre campos admin para el propio usuario,
      ajustarla para que el teletrabajo-admin quede exento

## Paso 11 — Tests en `tests/test_calendario.py`

- [ ] Añadir test `test_teletrabajo_role_admin_self_approve`:

  - Crear un empleado con usuario
  - Asignar `teletrabajo_role = 'admin'` al usuario
  - Crear una solicitud de teletrabajo para ese empleado
  - Llamar `action_approve()` con ese usuario como `self.env.user`
  - Verificar que el estado pasa a `'approved'` sin lanzar `ValidationError`

- [ ] Añadir test `test_sin_rol_no_self_approve`:

  - Crear un empleado con usuario sin rol especial
  - Crear una solicitud para ese empleado
  - Llamar `action_approve()` con ese mismo usuario
  - Verificar que lanza `ValidationError` (sin regresión)

- [ ] Añadir test `test_teletrabajo_role_admin_self_validate`:
  - Crear empleado con usuario y `teletrabajo_role = 'admin'`
  - Llamar `action_validate_telework()` con ese usuario
  - Verificar que no lanza error y `telework_state` pasa a `'validated'`

## Paso 12 — Verificación final

- [ ] Actualizar el módulo en Odoo: `docker compose exec odoo odoo -u Teletrabajo2 -d <db> --stop-after-init`
- [ ] Ir a Settings > Users > [usuario de prueba] y confirmar que aparece la pestaña "Teletrabajo-Wavext"
- [ ] Asignar rol "Administrador" al usuario
- [ ] Crear una solicitud de teletrabajo como ese usuario y comprobar que puede aprobarla él mismo
- [ ] Comprobar que un usuario sin rol sigue sin poder auto-aprobarse
- [ ] Ejecutar la suite de tests: `--test-tags=/Teletrabajo2`

---

## Archivos afectados

| Archivo                            | Acción                           |
| ---------------------------------- | -------------------------------- |
| `models/res_users.py`              | Nuevo                            |
| `views/res_users_views.xml`        | Nuevo                            |
| `models/__init__.py`               | Añadir import                    |
| `__manifest__.py`                  | Añadir vista                     |
| `models/calendario_teletrabajo.py` | Pasos 6 y 7                      |
| `models/empleado_config.py`        | Pasos 8 y 9                      |
| `security/teletrabajo_rules.xml`   | Paso 10 (revisar, posible no-op) |
| `tests/test_calendario.py`         | Paso 11                          |
