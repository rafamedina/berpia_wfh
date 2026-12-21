# berpia_wfh

Módulo de Odoo 18 para gestionar el teletrabajo de los empleados.

## Qué hace

- Cada empleado tiene sus días fijos de teletrabajo y un máximo por semana.
- El empleado puede pedir un día extra, cambiar un día por otro o cambiar uno de sus
  días fijos.
- Su responsable aprueba o deniega la solicitud.
- Los dos reciben un aviso por correo. Los textos se pueden editar desde Odoo.
- El calendario muestra el estado de cada día: aprobado (color liso), pendiente (rayado)
  o denegado (tachado).

## Probarlo en tu ordenador

Necesitas Docker. Los puertos 8069, 5433 y 8025 deben estar libres.

```bash
./scripts/run-dev.sh
```

Abre http://localhost:8069 y entra con usuario `admin` y contraseña `admin`. El módulo
ya viene instalado. Los correos que envía Odoo no salen a internet: se ven en
http://localhost:8025 (Mailpit).

| Comando                       | Para qué sirve                     |
| ----------------------------- | ---------------------------------- |
| `./scripts/run-dev.sh update` | Aplicar los cambios del código     |
| `./scripts/run-dev.sh logs`   | Ver qué está pasando               |
| `./scripts/run-dev.sh stop`   | Parar sin perder datos             |
| `./scripts/run-dev.sh reset`  | Parar y **borrar todos los datos** |
| `./scripts/run-tests.sh`      | Comprobar que todo funciona        |

## Primeros pasos

1. En la app **Empleados**, asigna a cada empleado un usuario y un responsable.
2. En la ficha del empleado, pulsa **Config teletrabajo**.
3. Indica el máximo de días por semana y marca sus días fijos.
4. Pulsa **Validar configuración**. Se crean los días de los próximos 12 meses, salvo
   los que caen en festivo, y se amplían solos cada 6 meses.

En producción, para que salgan los correos, configura un servidor de correo saliente en
Odoo.

## Instalarlo en producción

Copia la carpeta `berpia_wfh/` en la carpeta de addons de tu Odoo e instala el módulo
desde **Aplicaciones**. El resto del repositorio no hace falta.

## Qué hay en cada carpeta

- `berpia_wfh/`: el módulo.
- `scripts/`: Docker y los comandos de arriba.
- `docs/`: documentación.

## Más información

- [Configurar el primer empleado](docs/tutorial.md)
- [Guía de uso para empleados y responsables](docs/how_to.md)
- [Cómo funciona por dentro](docs/explanation.md)
- [Referencia técnica](docs/reference.md)

## Licencia

LGPL-3
