# Slanke, expliciete base-image (geen 'latest' -> reproduceerbare builds).
FROM python:3.12-slim

# Niet als root draaien is een Zero Trust / least-privilege principe.
# We maken een aparte gebruiker aan.
RUN useradd --create-home --uid 1000 appuser

WORKDIR /app

# Eerst alleen requirements kopiëren -> betere Docker layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY collector.py provider.py ./

USER appuser

CMD ["python", "collector.py"]
