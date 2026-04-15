# Specification: Configuración y Días Base

## Goal

Permitir a RRHH y a los managers configurar la cantidad máxima de días de teletrabajo permitidos por empleado y cuáles son los días fijados por defecto (Días Base).

## Requirements

- Extender el modelo `hr.employee`.
- Añadir campo entero: `max_telework_days` (Máximo de días permitidos a la semana).
- Añadir campo de selección o relación para definir los Días Base (ej: Lunes, Miércoles).
- Añadir validación para asegurar que el número de Días Base no excede el `max_telework_days`.

## Acceptance Criteria

- [ ] Casilla para elegir el número de días de teletrabajo por empleado en su ficha.
- [ ] Poder decir, en base a los días de teletrabajo, qué días de la semana tener de base.
- [ ] Validaciones en el ORM para evitar configuraciones inconsistentes.le de la solicitud.
- [ ] Mánager puede Denegar, Aceptar (sumar a días de teletrabajo esa semana) o Aceptar (sustituir esa semana).
