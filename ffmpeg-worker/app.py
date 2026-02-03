"""
FFmpeg Worker API
REST API для склеивания видео, аудио и субтитров
"""

from flask import Flask, request, jsonify, send_file
import subprocess
import os
import uuid
import logging
from pathlib import Path

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Директория для обмена файлами с n8n
SHARED_DIR = Path("/shared_media")
OUTPUT_DIR = SHARED_DIR / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


@app.route("/health", methods=["GET"])
def health():
    """Проверка здоровья сервиса"""
    return jsonify({"status": "ok", "service": "ffmpeg-worker"})


@app.route("/merge", methods=["POST"])
def merge_media():
    """
    Склеивание видео, аудио и субтитров
    
    JSON Body:
    {
        "video": "путь к видео файлу (относительно /shared_media)",
        "audio": "путь к аудио файлу (опционально)",
        "subtitles": "путь к файлу субтитров .srt/.ass (опционально)",
        "output_name": "имя выходного файла (опционально)",
        "subtitle_style": "стиль субтитров (опционально): default, bold, outline",
        "audio_volume": "громкость аудио 0.0-2.0 (опционально, по умолчанию 1.0)"
    }
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No JSON data provided"}), 400
        
        video_path = data.get("video")
        audio_path = data.get("audio")
        subtitles_path = data.get("subtitles")
        output_name = data.get("output_name", f"output_{uuid.uuid4().hex[:8]}.mp4")
        subtitle_style = data.get("subtitle_style", "default")
        audio_volume = float(data.get("audio_volume", 1.0))
        
        if not video_path:
            return jsonify({"error": "Video path is required"}), 400
        
        # Полные пути к файлам
        video_full = SHARED_DIR / video_path
        output_full = OUTPUT_DIR / output_name
        
        if not video_full.exists():
            return jsonify({"error": f"Video file not found: {video_path}"}), 404
        
        # Строим FFmpeg команду
        cmd = ["ffmpeg", "-y"]
        
        # Входное видео
        cmd.extend(["-i", str(video_full)])
        
        # Входное аудио (если есть)
        if audio_path:
            audio_full = SHARED_DIR / audio_path
            if not audio_full.exists():
                return jsonify({"error": f"Audio file not found: {audio_path}"}), 404
            cmd.extend(["-i", str(audio_full)])
        
        # Фильтры
        filters = []
        
        # Субтитры (если есть)
        if subtitles_path:
            subs_full = SHARED_DIR / subtitles_path
            if not subs_full.exists():
                return jsonify({"error": f"Subtitles file not found: {subtitles_path}"}), 404
            
            # Экранируем путь для FFmpeg filter
            subs_escaped = str(subs_full).replace("\\", "/").replace(":", "\\:")
            
            # Стили субтитров
            subtitle_styles = {
                "default": f"subtitles='{subs_escaped}'",
                "bold": f"subtitles='{subs_escaped}':force_style='FontSize=24,Bold=1'",
                "outline": f"subtitles='{subs_escaped}':force_style='FontSize=24,BorderStyle=1,Outline=2,Shadow=1'",
                "bottom": f"subtitles='{subs_escaped}':force_style='FontSize=22,Alignment=2,MarginV=30'",
            }
            
            filters.append(subtitle_styles.get(subtitle_style, subtitle_styles["default"]))
        
        # Настройки кодирования
        if audio_path:
            # Заменяем аудио дорожку
            cmd.extend(["-map", "0:v:0", "-map", "1:a:0"])
            if audio_volume != 1.0:
                cmd.extend(["-af", f"volume={audio_volume}"])
        else:
            cmd.extend(["-map", "0:v:0"])
            if video_has_audio(str(video_full)):
                cmd.extend(["-map", "0:a:0?"])
        
        # Применяем видео фильтры
        if filters:
            cmd.extend(["-vf", ",".join(filters)])
        
        # Кодеки
        cmd.extend([
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "23",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            str(output_full)
        ])
        
        logger.info(f"Running FFmpeg: {' '.join(cmd)}")
        
        # Запускаем FFmpeg
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=3600  # 1 час таймаут
        )
        
        if result.returncode != 0:
            logger.error(f"FFmpeg error: {result.stderr}")
            return jsonify({
                "error": "FFmpeg processing failed",
                "details": result.stderr[-2000:]  # Последние 2000 символов ошибки
            }), 500
        
        # Получаем информацию о выходном файле
        output_info = get_media_info(str(output_full))
        
        return jsonify({
            "success": True,
            "output_path": f"output/{output_name}",
            "full_path": str(output_full),
            "info": output_info
        })
        
    except subprocess.TimeoutExpired:
        return jsonify({"error": "Processing timeout exceeded"}), 504
    except Exception as e:
        logger.exception("Error processing media")
        return jsonify({"error": str(e)}), 500


@app.route("/concat", methods=["POST"])
def concat_videos():
    """
    Склеивание нескольких видео в одно
    
    JSON Body:
    {
        "videos": ["video1.mp4", "video2.mp4", ...],
        "output_name": "имя выходного файла (опционально)"
    }
    """
    try:
        data = request.get_json()
        
        videos = data.get("videos", [])
        output_name = data.get("output_name", f"concat_{uuid.uuid4().hex[:8]}.mp4")
        
        if len(videos) < 2:
            return jsonify({"error": "At least 2 videos required"}), 400
        
        # Создаем файл со списком видео
        list_file = SHARED_DIR / f"concat_list_{uuid.uuid4().hex[:8]}.txt"
        output_full = OUTPUT_DIR / output_name
        
        with open(list_file, "w") as f:
            for video in videos:
                video_full = SHARED_DIR / video
                if not video_full.exists():
                    return jsonify({"error": f"Video not found: {video}"}), 404
                f.write(f"file '{video_full}'\n")
        
        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(list_file),
            "-c", "copy",
            str(output_full)
        ]
        
        logger.info(f"Running FFmpeg concat: {' '.join(cmd)}")
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        
        # Удаляем временный файл
        list_file.unlink(missing_ok=True)
        
        if result.returncode != 0:
            return jsonify({
                "error": "FFmpeg concat failed",
                "details": result.stderr[-2000:]
            }), 500
        
        return jsonify({
            "success": True,
            "output_path": f"output/{output_name}",
            "full_path": str(output_full)
        })
        
    except Exception as e:
        logger.exception("Error concatenating videos")
        return jsonify({"error": str(e)}), 500


@app.route("/add-subtitles", methods=["POST"])
def add_subtitles_only():
    """
    Добавление субтитров к видео (быстрый метод - хардсаб)
    
    JSON Body:
    {
        "video": "путь к видео",
        "subtitles": "путь к субтитрам",
        "output_name": "имя выходного файла",
        "font_size": 24,
        "font_color": "white",
        "outline_color": "black",
        "position": "bottom" | "top" | "center"
    }
    """
    try:
        data = request.get_json()
        
        video_path = data.get("video")
        subtitles_path = data.get("subtitles")
        output_name = data.get("output_name", f"subtitled_{uuid.uuid4().hex[:8]}.mp4")
        font_size = data.get("font_size", 24)
        font_color = data.get("font_color", "white")
        outline_color = data.get("outline_color", "black")
        position = data.get("position", "bottom")
        
        if not video_path or not subtitles_path:
            return jsonify({"error": "Video and subtitles paths required"}), 400
        
        video_full = SHARED_DIR / video_path
        subs_full = SHARED_DIR / subtitles_path
        output_full = OUTPUT_DIR / output_name
        
        if not video_full.exists():
            return jsonify({"error": f"Video not found: {video_path}"}), 404
        if not subs_full.exists():
            return jsonify({"error": f"Subtitles not found: {subtitles_path}"}), 404
        
        # Позиция субтитров
        margin_v = {"bottom": 30, "center": 0, "top": 30}.get(position, 30)
        alignment = {"bottom": 2, "center": 10, "top": 6}.get(position, 2)
        
        subs_escaped = str(subs_full).replace("\\", "/").replace(":", "\\:")
        
        subtitle_filter = (
            f"subtitles='{subs_escaped}':"
            f"force_style='FontSize={font_size},"
            f"PrimaryColour=&H{color_to_ass(font_color)},"
            f"OutlineColour=&H{color_to_ass(outline_color)},"
            f"BorderStyle=1,Outline=2,"
            f"Alignment={alignment},MarginV={margin_v}'"
        )
        
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_full),
            "-vf", subtitle_filter,
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "23",
            "-c:a", "copy",
            str(output_full)
        ]
        
        logger.info(f"Adding subtitles: {' '.join(cmd)}")
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        
        if result.returncode != 0:
            return jsonify({
                "error": "Adding subtitles failed",
                "details": result.stderr[-2000:]
            }), 500
        
        return jsonify({
            "success": True,
            "output_path": f"output/{output_name}",
            "full_path": str(output_full)
        })
        
    except Exception as e:
        logger.exception("Error adding subtitles")
        return jsonify({"error": str(e)}), 500


@app.route("/probe", methods=["POST"])
def probe_media():
    """
    Получение информации о медиафайле
    
    JSON Body:
    {
        "file": "путь к файлу"
    }
    """
    try:
        data = request.get_json()
        file_path = data.get("file")
        
        if not file_path:
            return jsonify({"error": "File path required"}), 400
        
        file_full = SHARED_DIR / file_path
        
        if not file_full.exists():
            return jsonify({"error": f"File not found: {file_path}"}), 404
        
        info = get_media_info(str(file_full))
        
        return jsonify({
            "success": True,
            "info": info
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/download/<path:filename>", methods=["GET"])
def download_file(filename):
    """Скачать файл из output директории"""
    file_path = OUTPUT_DIR / filename
    
    if not file_path.exists():
        return jsonify({"error": "File not found"}), 404
    
    return send_file(str(file_path), as_attachment=True)


@app.route("/list", methods=["GET"])
def list_files():
    """Список файлов в shared директории"""
    try:
        files = []
        for f in SHARED_DIR.rglob("*"):
            if f.is_file():
                files.append({
                    "path": str(f.relative_to(SHARED_DIR)),
                    "size": f.stat().st_size,
                    "type": f.suffix
                })
        
        return jsonify({
            "success": True,
            "files": files
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/cleanup", methods=["POST"])
def cleanup():
    """Очистка output директории"""
    try:
        data = request.get_json() or {}
        keep_hours = data.get("keep_hours", 24)
        
        import time
        now = time.time()
        deleted = []
        
        for f in OUTPUT_DIR.iterdir():
            if f.is_file():
                age_hours = (now - f.stat().st_mtime) / 3600
                if age_hours > keep_hours:
                    f.unlink()
                    deleted.append(str(f.name))
        
        return jsonify({
            "success": True,
            "deleted": deleted
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


def video_has_audio(video_path):
    """Проверка наличия аудио дорожки"""
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "a",
            "-show_entries", "stream=codec_type",
            "-of", "csv=p=0",
            video_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return bool(result.stdout.strip())
    except:
        return False


def get_media_info(file_path):
    """Получение информации о медиафайле через ffprobe"""
    try:
        cmd = [
            "ffprobe", "-v", "quiet",
            "-print_format", "json",
            "-show_format", "-show_streams",
            file_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            import json
            return json.loads(result.stdout)
        return None
    except:
        return None


def color_to_ass(color_name):
    """Конвертация цвета в ASS формат (BGR)"""
    colors = {
        "white": "FFFFFF",
        "black": "000000",
        "red": "0000FF",
        "green": "00FF00",
        "blue": "FF0000",
        "yellow": "00FFFF",
        "cyan": "FFFF00",
        "magenta": "FF00FF",
    }
    return colors.get(color_name.lower(), "FFFFFF")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
