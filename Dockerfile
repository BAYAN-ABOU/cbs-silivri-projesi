FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV GRID_CELL_M=30 PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
