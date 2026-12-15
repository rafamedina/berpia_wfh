#!/bin/bash
# Ejecuta todos los tests de berpia-wfh en contenedores que se eliminan al terminar.
# Devuelve un código distinto de 0 si algún test falla.

compose() {
  docker compose -f "$(dirname "$0")/docker-compose.test.yml" "$@"
}

trap 'compose down -v >/dev/null 2>&1' EXIT

compose run --rm odoo
