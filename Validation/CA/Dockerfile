FROM python:3.8

WORKDIR /app

COPY CA_Component.py .
COPY CA_Extractor.py .
COPY requirements.txt .

# Upgrade pip
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

ENV DATA_PATH="/app/config.json"
CMD ["python3", "-u", "CA_Component.py"]