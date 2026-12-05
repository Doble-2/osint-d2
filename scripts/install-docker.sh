#!/bin/sh
# Installs the OSINT-D2 dashboard with Docker, without cloning the repository.
# Creates ./osint-d2 with the Compose file, a .env, and a reports folder.
set -eu

BASE_URL="https://raw.githubusercontent.com/Doble-2/osint-d2/main"
DIR="${1:-osint-d2}"

command -v docker >/dev/null 2>&1 || { echo "Docker is required: https://docs.docker.com/get-docker/" >&2; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Docker Compose v2 is required." >&2; exit 1; }
command -v curl >/dev/null 2>&1 || { echo "curl is required." >&2; exit 1; }

mkdir -p "$DIR/reports"
cd "$DIR"

if [ ! -f docker-compose.yml ]; then
  curl -fsSL "$BASE_URL/docker-compose.yml" -o docker-compose.yml
fi
# An existing .env holds your keys: never replace it.
if [ ! -f .env ]; then
  curl -fsSL "$BASE_URL/.env.example" -o .env
  chmod 600 .env
fi

if ! docker compose run --rm --no-deps -T --entrypoint python osint-d2 -c \
  'from tempfile import TemporaryFile; TemporaryFile(dir="/app/reports").close()'; then
  echo "Could not verify report storage. Check the Docker output above." >&2
  echo "On Linux, if the report folder is not writable, grant access to the container user (UID 1000):" >&2
  printf '  sudo chown 1000:1000 "%s/reports"\n' "$(pwd)" >&2
  exit 1
fi

docker compose up -d --wait

echo
echo "OSINT-D2 is running at http://localhost:8000"
echo "To use the AI agent, add your provider and key to $(pwd)/.env, then run:"
printf '  cd "%s" && docker compose up -d --force-recreate --wait\n' "$(pwd)"
