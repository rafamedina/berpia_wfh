# Teletrabajo2 — Módulo de Gestión de Teletrabajo para Odoo 18

Módulo avanzado para la planificación, solicitud y control de jornadas de teletrabajo, diseñado específicamente para Odoo 18. Permite a las empresas gestionar políticas de teletrabajo flexibles basadas en cupos semanales y flujos de aprobación jerárquicos.

## 🚀 Características Principales

- **Calendario Dinámico**: Visualización y gestión de jornadas (Base, Excepción e Intercambio).
- **Cupo Semanal Inteligente**: Control automático de días máximos permitidos por empleado.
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

El sistema estará disponible en `http://localhost:8073`.

### Comandos útiles

- **Reiniciar base de datos**: `./scripts/run-dev.sh reset`
- **Actualizar módulo**: `./scripts/run-dev.sh update`
- **Ver logs**: `./scripts/run-dev.sh logs`

## 🧪 Ejecución de Pruebas

El módulo incluye una suite completa de tests unitarios y de integración.

```bash
# Ejecutar todos los tests
./scripts/run-tests.sh

# Ejecutar solo tests unitarios
./scripts/run-tests.sh unit
```

## 📂 Estructura del Proyecto

- `models/`: Lógica de negocio y extensión de objetos base (Odoo ORM).
- `views/`: Definición de interfaces XML (Forms, Trees, Calendars).
- `security/`: Definición de grupos y reglas de acceso (ACLs).
- `data/`: Datos maestros y plantillas de correo.
- `docs/`: Documentación detallada siguiendo el marco Diátaxis.
- `tests/`: Suite de pruebas automatizadas.

## 📖 Documentación Detallada

Para profundizar en el funcionamiento del módulo, consulta nuestra documentación especializada:

1.  [🚀 Tutorial: Primeros pasos](./docs/tutorial.md) — Configuración inicial para administradores.
2.  [📖 Guía de uso: Gestión diaria](./docs/how_to.md) — Instrucciones para empleados y responsables.
3.  [🛠️ Referencia Técnica](./docs/reference.md) — Diccionario de modelos, seguridad y API.
4.  [💡 Explicación: Arquitectura](./docs/explanation.md) — Conceptos teóricos y diseño del sistema.

## ⚙️ Stack Tecnológico

- **Odoo**: v18.0
- **Python**: v3.12
- **PostgreSQL**: v15
- **Docker**: v24+

## ⚖️ Licencia

Este módulo se distribuye bajo la licencia **LGPL-3**.
