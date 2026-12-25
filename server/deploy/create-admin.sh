#!/usr/bin/env bash
# Creates the admin login. The password stays hidden while you type.
cd "$(dirname "$(readlink -f "$0")")" && exec docker compose exec web python manage.py createsuperuser
