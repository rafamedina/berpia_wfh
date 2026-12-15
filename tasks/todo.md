# Corrección de seguridad y estabilidad

Rama: `fix/seguridad-estabilidad`. Alcance: corregir, sin funcionalidades nuevas.

## Plan

- [x] Tests de regresión con usuarios reales, en rojo contra el código original.
- [x] Instalación: asuntos de correo con sintaxis `{{ }}`.
- [x] Alta de empleados por RRHH.
- [x] Estados y datos aprobados protegidos en servidor (create, write, unlink).
- [x] Configuración: sin creación ni validación por el propio empleado.
- [x] Intercambio: solo días aprobados del mismo empleado.
- [x] Cupo semanal al aprobar y al revalidar.
- [x] Revalidación sin recrear los días que no cambian.
- [x] Aislamiento por compañía.
- [x] Correo sin remitente o sin destinatario.
- [x] Código muerto, scripts y documentación.
- [x] Suite completa en verde y cobertura del 100 % en `models/`.

## Fuera de alcance (sería funcionalidad nueva)

- Renovación automática de los días base al cumplirse el año.
- Reapertura de solicitudes rechazadas: se borra la rechazada y se crea otra.

## Verificación

- 89 tests en verde, con cobertura del 100 % de líneas y ramas en `models/`.
- 59 de esos 89 tests no pasan con el código original (una vez corregido el asunto de los correos para poder instalarlo).
- Actualización desde `b676cc0` con datos: sin errores ni pérdida de registros.
- Protecciones comprobadas también mediante llamadas HTTP con sesión de empleado.
