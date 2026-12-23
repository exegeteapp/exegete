#!/bin/bash

# don't start on an out of date schema: Docker restarts us to try again
set -e

alembic upgrade head
exec uvicorn exegete.api.app:app --host 0.0.0.0 --port 8000
