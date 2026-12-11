FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot.py equipo.py ia.py logic.py vista.py ./
CMD ["python", "bot.py"]
