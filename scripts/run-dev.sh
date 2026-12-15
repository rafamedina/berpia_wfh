#!/bin/bash
# Entorno de desarrollo local de Teletrabajo2.
#
#   ./scripts/run-dev.sh           Inicia Odoo con el módulo instalado
#   ./scripts/run-dev.sh update    Reinicia Odoo y actualiza el módulo
#   ./scripts/run-dev.sh logs      Muestra los logs en tiempo real
#   ./scripts/run-dev.sh stop      Para el entorno sin borrar datos
#   ./scripts/run-dev.sh reset     Para el entorno y BORRA todos los datos

set -e

compose() {
  docker compose -f "$(dirname "$0")/docker-compose.yml" "$@"
}

case "${1:-start}" in
  start)
    compose up -d
    echo "Odoo arrancando en http://localhost:8069 (admin / admin)"
    ;;
  update | restart) compose restart odoo ;;
  logs) compose logs -f odoo ;;
  stop) compose down ;;
  reset) compose down -v ;;
  *)
    echo "Uso: $0 [start|update|logs|stop|reset]"
    exit 1
    ;;
esac
