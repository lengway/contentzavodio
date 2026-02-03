# FFmpeg Worker - Туториал

## 📁 Структура проекта

```
n8n/
├── docker-compose.yml          # Конфигурация контейнеров
├── shared_media/               # Общая папка для файлов (n8n ↔ ffmpeg)
│   └── output/                 # Готовые файлы после обработки
├── ffmpeg-worker/
│   ├── Dockerfile
│   ├── app.py                  # REST API
│   └── requirements.txt
└── n8n_data/                   # Данные n8n
```

## 🚀 Запуск

```bash
cd n8n
docker-compose down
docker-compose up -d --build
```

## 🔗 Эндпоинты FFmpeg Worker

| Эндпоинт | Метод | Описание |
|----------|-------|----------|
| `/health` | GET | Проверка работоспособности |
| `/merge` | POST | Склеивание видео + аудио + субтитры |
| `/concat` | POST | Склеивание нескольких видео |
| `/add-subtitles` | POST | Добавление субтитров к видео |
| `/probe` | POST | Информация о медиафайле |
| `/list` | GET | Список файлов в shared_media |
| `/download/<filename>` | GET | Скачать файл из output |
| `/cleanup` | POST | Очистка старых файлов |

---

## 📝 Примеры использования в n8n

### 1. Сохранение файла из n8n в shared_media

В n8n используй **Write Binary File** ноду:
- **File Path**: `/shared_media/video.mp4`
- **Property Name**: `data` (или твоё имя binary поля)

### 2. Склеивание видео + аудио + субтитры

**HTTP Request** нода в n8n:

```
URL: http://ffmpeg-worker:5000/merge
Method: POST
Body Type: JSON
Body:
{
  "video": "video.mp4",
  "audio": "voiceover.mp3",
  "subtitles": "captions.srt",
  "output_name": "final_video.mp4",
  "subtitle_style": "outline"
}
```

**Доступные стили субтитров:**
- `default` — стандартные
- `bold` — жирные
- `outline` — с обводкой
- `bottom` — внизу экрана

### 3. Добавление только субтитров

```json
POST http://ffmpeg-worker:5000/add-subtitles

{
  "video": "video.mp4",
  "subtitles": "captions.srt",
  "output_name": "subtitled.mp4",
  "font_size": 28,
  "font_color": "white",
  "outline_color": "black",
  "position": "bottom"
}
```

### 4. Склеивание нескольких видео

```json
POST http://ffmpeg-worker:5000/concat

{
  "videos": ["clip1.mp4", "clip2.mp4", "clip3.mp4"],
  "output_name": "merged.mp4"
}
```

### 5. Получение информации о файле

```json
POST http://ffmpeg-worker:5000/probe

{
  "file": "video.mp4"
}
```

---

## 🔄 Полный пайплайн в n8n

### Шаг 1: Записать бинарные файлы

Используй **Write Binary File** для каждого файла:
- Видео → `/shared_media/video.mp4`
- Аудио → `/shared_media/audio.mp3`
- Субтитры → `/shared_media/subs.srt`

### Шаг 2: Вызвать FFmpeg Worker

**HTTP Request** нода:
```
URL: http://ffmpeg-worker:5000/merge
Method: POST
Headers:
  Content-Type: application/json
Body:
{
  "video": "video.mp4",
  "audio": "audio.mp3", 
  "subtitles": "subs.srt",
  "output_name": "{{ $now.format('yyyyMMdd_HHmmss') }}_final.mp4"
}
```

### Шаг 3: Прочитать готовый файл

**Read Binary File** нода:
- **File Path**: `/shared_media/output/{{ $json.output_path.split('/').pop() }}`

---

## 🛠 Отладка

### Проверка работы сервиса

```bash
# С хост-машины
curl http://localhost:5001/health

# Из n8n контейнера
curl http://ffmpeg-worker:5000/health
```

### Просмотр логов

```bash
docker logs ffmpeg-worker -f
```

### Список файлов

```bash
curl http://localhost:5001/list
```

---

## ⚙️ Настройка в n8n (пошагово)

### HTTP Request для merge

1. Добавь ноду **HTTP Request**
2. Настрой:
   - **Method**: POST
   - **URL**: `http://ffmpeg-worker:5000/merge`
   - **Authentication**: None
   - **Body Content Type**: JSON
   - **Body**:
   ```json
   {
     "video": "{{ $json.videoFileName }}",
     "audio": "{{ $json.audioFileName }}",
     "subtitles": "{{ $json.subsFileName }}",
     "output_name": "result_{{ $now.toMillis() }}.mp4"
   }
   ```

### Write Binary File

1. Добавь ноду **Write Binary File**
2. Настрой:
   - **File Name**: `/shared_media/video.mp4`
   - **Property Name**: `data`

---

## 📌 Важные заметки

1. **URL внутри Docker сети**: `http://ffmpeg-worker:5000`
2. **URL с хост-машины**: `http://localhost:5001`
3. **Общая папка**: `/shared_media` (внутри контейнеров)
4. **Результаты**: `/shared_media/output/`
5. **Таймаут обработки**: 1 час

## 🧹 Автоочистка

Для очистки файлов старше 24 часов:

```json
POST http://ffmpeg-worker:5000/cleanup

{
  "keep_hours": 24
}
```

---

## 🔧 Перезапуск после изменений

```bash
docker-compose down
docker-compose up -d --build
```
