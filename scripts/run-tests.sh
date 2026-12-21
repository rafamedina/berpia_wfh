#!/bin/bash
# Ejecuta todos los tests de berpia_wfh (docker-compose.test.yml de la raíz) en contenedores
# que se eliminan al terminar. Devuelve un código distinto de 0 si algún test falla.

cd "$(dirname "$0")/.."
[ -f .env ] || cp .env.example .env

compose() {
  docker compose -f docker-compose.test.yml "$@"
}

trap 'compose down -v >/dev/null 2>&1' EXIT

compose run --rm odoo-test
