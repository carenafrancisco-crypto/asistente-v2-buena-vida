#!/usr/bin/env bash
# Baja a esta compu las copias diarias de pedidos y pendientes que arma el servidor a las 5:00.
# Uso (Git Bash): bash scripts/bajar_copias.sh
# Para volver a una copia: parar el contenedor, poner el pedidos.sqlite de la copia en /opt/data/pedidos
# (borrando pedidos.sqlite-wal y pedidos.sqlite-shm), y levantarlo de nuevo.
set -euo pipefail
destino="$(dirname "$0")/../copias_servidor"
mkdir -p "$destino"
scp -q -r -i ~/.ssh/id_ed25519 deploy@165.22.11.66:/opt/data/pedidos/copias_bases/. "$destino/"
echo "Copias en $destino:"
ls "$destino" | tail -5
