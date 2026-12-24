FROM python:3.13-slim

WORKDIR /app

# Copied on its own first, so changing the code doesn't reinstall everything
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py auth.py database.py cache.py schema.sql swagger_theme.css ./

# Don't run as root inside the container
RUN useradd appuser
USER appuser

# 0.0.0.0 because "localhost" inside a container can't be reached from outside it
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
