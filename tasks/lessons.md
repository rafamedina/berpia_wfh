# Lecciones

- Ocultar un botón no protege: cualquier usuario puede llamar a `create`, `write` y `unlink` por RPC. Las reglas van en servidor.
- `default_*` en el contexto también fija valores. Comprobar el registro creado, no solo `vals`, y limpiar el contexto antes de crear con `sudo()`.
- Los tests como superusuario no detectan fallos de permisos: usar `with_user` con usuarios reales.
- `subject` de `mail.template` admite `{{ }}`, no etiquetas `<t t-out>`. Con ellas el módulo no se instala.
- Odoo 18 envía a `recipient_ids`; no comprobar `email_to` en los tests.
