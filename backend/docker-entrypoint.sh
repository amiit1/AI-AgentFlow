#!/bin/sh
set -eu

if [ "${AUTO_SEED_DOCTORS:-true}" = "true" ]; then
  python scripts/populate_doctors.py
fi

if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
  python scripts/seed_demo_data.py
fi

exec "$@"
