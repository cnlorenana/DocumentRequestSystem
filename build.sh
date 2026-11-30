#!/usr/bin/env bashecho set -o errexitecho pip install -r requirements.txtecho python manage.py collectstatic --no-inputecho python manage.py migrate
