FROM python:3.11-slim

# Установка FFmpeg и необходимых библиотек
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libass9 \
    fonts-dejavu-core \
    fonts-freefont-ttf \
    && rm -rf /var/lib/apt/lists/*

# Создание рабочей директории
WORKDIR /app

# Копирование зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копирование приложения
COPY app.py .

# Создание директории для обмена файлами
RUN mkdir -p /shared_media/output

# Запуск через gunicorn для продакшена
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "3600", "app:app"]
