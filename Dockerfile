FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

COPY requirements-service.txt .
RUN pip install --no-cache-dir -r requirements-service.txt

COPY src ./src
COPY simulator ./simulator
COPY app ./app
COPY models/vitals_model.joblib models/vitals_model.json ./models/

RUN useradd --create-home --uid 10001 smartvitals \
    && mkdir -p /srv/data \
    && chown smartvitals /srv/data

USER smartvitals
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
