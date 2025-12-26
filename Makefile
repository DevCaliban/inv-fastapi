.PHONY: run migrate seed deploy backup check status


install:
	pip install -r requirements.txt

# Start development server
run:
	python manage.py runserver

# Create / apply database migrations
migrate:
	python manage.py migrate

# Seed database with initial data
seed:
	python manage.py seed

# Prepare application for hosting
deploy:
	python manage.py deploy

# Backup database
backup:
	python manage.py backup

# Verify configuration and system checks
check:
	python manage.py check

# View application statistics or status
status:
	python manage.py status
