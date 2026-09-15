#!/usr/bin/env bash
# Vigila el contenedor obsidian-ideas EN EL NAS (única instancia autorizada,
# ver DEPLOY.local.md) y avisa por ntfy.sh si está caído o en crash loop.
# Pensado para cron cada 5 min. Sin dependencias nuevas.
set -euo pipefail

NAS_HOST=ds220
CONTAINER=obsidian-ideas
NTFY_TOPIC="david-obsidian-ideas-sentinel-f7k2m9"
STATE_FILE="/home/david/code/obsidian-ideas/.sentinel_state"

read_remote() {
    ssh -o ConnectTimeout=5 "$NAS_HOST" \
        "sudo -n /usr/local/bin/docker inspect -f '{{.State.Status}} {{.RestartCount}}' $CONTAINER" 2>/dev/null
}

remote_out=$(read_remote || echo "unreachable 0")
status=$(awk '{print $1}' <<< "$remote_out")
restarts=$(awk '{print $2}' <<< "$remote_out")
[[ "$restarts" =~ ^[0-9]+$ ]] || restarts=0

prev_restarts=0
alerted=0
if [[ -f "$STATE_FILE" ]]; then
    read -r prev_restarts alerted < "$STATE_FILE" || true
fi

crash_looping=0
# más de 3 reinicios desde la última comprobación (5 min) = crash loop activo
if (( restarts - prev_restarts > 3 )); then
    crash_looping=1
fi

problem=0
reason=""
if [[ "$status" == "unreachable" ]]; then
    problem=1
    reason="no se pudo comprobar $CONTAINER en $NAS_HOST por SSH (NAS caído o SSH roto)"
elif [[ "$status" != "running" ]]; then
    problem=1
    reason="contenedor $CONTAINER en $NAS_HOST en estado '$status' (restarts totales: $restarts)"
elif [[ "$crash_looping" == 1 ]]; then
    problem=1
    reason="$CONTAINER en $NAS_HOST está en crash loop: +$((restarts - prev_restarts)) reinicios en 5 min (total $restarts)"
fi

if [[ "$problem" == 1 && "$alerted" != "1" ]]; then
    curl -s -H "Title: obsidian-ideas caído" -d "$reason" "ntfy.sh/$NTFY_TOPIC" >/dev/null || true
    alerted=1
elif [[ "$problem" == 0 ]]; then
    alerted=0
fi

echo "$restarts $alerted" > "$STATE_FILE"
