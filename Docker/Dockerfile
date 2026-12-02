# Streamlit app + seed script. Python 3.11 / Streamlit 1.31 is the combination this app was tested with.
FROM python:3.11-slim

WORKDIR /app

COPY Docker/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
