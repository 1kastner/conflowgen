#!/bin/sh
set -e

SCRIPT_DIR=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
WEB_ROOT_DIRECTORY="https://media.tuhh.de/mls/software/conflowgen/docs/data/prepared_dbs/"
LOCAL_PREPARED_DB_ROOT_DIRECTORY="$SCRIPT_DIR/notebooks/data/prepared_dbs"

mkdir -p "$LOCAL_PREPARED_DB_ROOT_DIRECTORY"

for db in demo_continental_gateway demo_deham_cta demo_poc; do
    source_url="${WEB_ROOT_DIRECTORY}${db}.sqlite"
    target_path="${LOCAL_PREPARED_DB_ROOT_DIRECTORY}/${db}.sqlite"
    printf 'Download %s and save it at %s\n' "$source_url" "$target_path"
    curl --fail --location --silent --show-error "$source_url" --output "$target_path"
done
