# berpia-wfh: Módulo de Gestión de Teletrabajo para Odoo 18

Módulo avanzado para la planificación, solicitud y control de jornadas de teletrabajo, diseñado específicamente para Odoo 18. Permite a las empresas gestionar políticas de teletrabajo flexibles basadas en cupos semanales y flujos de aprobación jerárquicos.

## 🚀 Características Principales

- **Calendario Dinámico**: Visualización y gestión de jornadas (Base, Excepción e Intercambio).
- **Cupo Semanal**: Máximo de días base por empleado. Los días extra aprobados pueden superarlo.
- **Aprobaciones Jerárquicas**: Integración nativa con la jerarquía de empleados de Odoo (HR).
- **Rol Administrador-Wavext**: Funcionalidad especial para auto-aprobación y validación de directivos.
- **Automatización**: Generación automática de jornadas recurrentes tras la validación de configuración.

## 🛠️ Inicio Rápido (Entorno de Desarrollo)

Este proyecto incluye un entorno pre-configurado con Docker.

### Requisitos

- Docker y Docker Compose.
- Git Bash (recomendado para Windows).

### Levantar el entorno

```bash
./scripts/run-dev.sh start
```

El sistema estará disponible en `http://localhost:8069`.

### Comandos útiles

- **Reiniciar base de datos**: `./scripts/run-dev.sh reset`
- **Actualizar módulo**: `./scripts/run-dev.sh update`
- **Ver logs**: `./scripts/run-dev.sh logs`

## 🧪 Ejecución de Pruebas

```bash
./scripts/run-tests.sh
```

Instala el módulo en contenedores temporales, ejecuta todos los tests y los elimina al terminar.

## 📂 Estructura del Proyecto

El módulo de Odoo es la carpeta `berpia-wfh/`, lo único que se despliega en producción:

- `models/wfh_calendar.py`: campos, cálculos y validaciones de cada día de teletrabajo.
- `models/wfh_calendar_access.py`: qué puede hacer cada usuario.
- `models/wfh_calendar_flow.py`: enviar, aprobar y denegar.
- `models/wfh_calendar_mail.py`: avisos por correo y restauración de plantillas rotas.
- `models/wfh_employee_config.py`: máximo semanal y días base de cada empleado.
- `models/wfh_weekday.py`: días de la semana.
- `models/hr_employee.py`, `models/res_users.py`: extensiones de Odoo.
- `views/`, `security/`, `data/`, `tests/`: vistas, permisos, datos y pruebas.

El resto del repositorio es apoyo al desarrollo: `scripts/` (Docker) y `docs/` (documentación).

## 📖 Documentación Detallada

Para profundizar en el funcionamiento del módulo, consulta nuestra documentación especializada:

1.  [🚀 Tutorial: Primeros pasos](./docs/tutorial.md): Configuración inicial para administradores.
2.  [📖 Guía de uso: Gestión diaria](./docs/how_to.md): Instrucciones para empleados y responsables.
3.  [🛠️ Referencia Técnica](./docs/reference.md): Diccionario de modelos, seguridad y API.
4.  [💡 Explicación: Arquitectura](./docs/explanation.md): Conceptos teóricos y diseño del sistema.

## ⚙️ Stack Tecnológico

- **Odoo**: v18.0
- **Python**: v3.12
- **PostgreSQL**: v16
- **Docker**: v24+

## ⚖️ Licencia

Este módulo se distribuye bajo la licencia **LGPL-3**.
