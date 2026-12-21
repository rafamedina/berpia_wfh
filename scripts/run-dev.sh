#!/bin/bash
# Entorno de desarrollo local de berpia_wfh (docker-compose.yml de la raíz, configurado en .env).
#
#   ./scripts/run-dev.sh           Inicia Odoo con el módulo instalado
#   ./scripts/run-dev.sh update    Reinicia Odoo y actualiza el módulo
#   ./scripts/run-dev.sh logs      Muestra los logs en tiempo real
#   ./scripts/run-dev.sh stop      Para el entorno sin borrar datos
#   ./scripts/run-dev.sh reset     Para el entorno y BORRA todos los datos

set -e

cd "$(dirname "$0")/.."
[ -f .env ] || cp .env.example .env

case "${1:-start}" in
  start)
    docker compose up -d
    echo "Odoo arrancando en http://localhost:${ODOO_PORT:-8069} (admin / admin)"
    ;;
  update | restart) docker compose restart odoo ;;
  logs) docker compose logs -f odoo ;;
  stop) docker compose down ;;
  reset) docker compose down -v ;;
  *)
    echo "Uso: $0 [start|update|logs|stop|reset]"
    exit 1
    ;;
esac
