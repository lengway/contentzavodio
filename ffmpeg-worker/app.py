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
            
            # Определяем тип субтитров по расширению
            is_ass = subtitles_path.lower().endswith('.ass')
            
            # Стили субтитров
            if is_ass or subtitle_style == "ass":
                # ASS субтитры - используем ass фильтр, стили уже внутри файла
                filters.append(f"ass='{subs_escaped}'")
            else:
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
            "-c:v", "libx264",
            "-preset", "medium", 
            "-crf", "23",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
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
        "orange": "0080FF",
    }
    return colors.get(color_name.lower(), "FFFFFF")


def parse_srt_time(time_str):
    """Парсинг времени SRT формата (00:00:00,000)"""
    time_str = time_str.replace(',', '.')
    parts = time_str.split(':')
    hours = int(parts[0])
    minutes = int(parts[1])
    seconds = float(parts[2])
    return hours * 3600 + minutes * 60 + seconds


def format_ass_time(seconds):
    """Форматирование времени в ASS формат (H:MM:SS.cc)"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"


def srt_to_ass_karaoke(srt_path, ass_path, style_config=None):
    """
    Конвертация SRT в ASS с караоке-эффектом
    
    style_config:
        font_name: шрифт
        font_size: размер
        primary_color: цвет текста (BGR hex)
        outline_color: цвет обводки
        outline_width: толщина обводки
        shadow: тень
        margin_v: отступ снизу
        alignment: позиция (5=центр, 2=низ-центр, 8=верх)
    """
    config = {
        "font_name": "Arial",
        "font_size": 18,
        "primary_color": "00FFFF",  # Жёлтый (BGR)
        "outline_color": "000000",  # Чёрный
        "outline_width": 3,
        "shadow": 1,
        "margin_v": 120,  # Ниже центра, но не в самом низу
        "alignment": 2,   # Низ-центр
        "bold": 1,
        "karaoke_color": "FFFFFF",  # Белый для уже прочитанного
    }
    if style_config:
        config.update(style_config)
    
    # ASS header с красивым стилем
    ass_header = f"""[Script Info]
Title: Karaoke Subtitles
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,{config['font_name']},{config['font_size']},&H00{config['primary_color']},&H00{config['karaoke_color']},&H00{config['outline_color']},&H80000000,{config['bold']},0,0,0,100,100,0,0,1,{config['outline_width']},{config['shadow']},{config['alignment']},20,20,{config['margin_v']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    
    # Парсим SRT
    with open(srt_path, 'r', encoding='utf-8') as f:
        srt_content = f.read()
    
    # Разбиваем на блоки
    blocks = srt_content.strip().split('\n\n')
    events = []
    
    for block in blocks:
        lines = block.strip().split('\n')
        if len(lines) >= 3:
            # Парсим тайминг
            time_line = lines[1]
            if ' --> ' in time_line:
                start_str, end_str = time_line.split(' --> ')
                start_time = parse_srt_time(start_str.strip())
                end_time = parse_srt_time(end_str.strip())
                
                # Текст субтитра
                text = ' '.join(lines[2:])
                
                # Создаём караоке-эффект (слово за словом)
                words = text.split()
                if words:
                    total_duration = end_time - start_time
                    time_per_word = total_duration / len(words) * 100  # в сотых секунды
                    
                    # Караоке теги: \k - длительность в сотых секунды
                    karaoke_text = ""
                    for i, word in enumerate(words):
                        # \kf для плавного заполнения
                        karaoke_text += f"{{\\kf{int(time_per_word)}}}{word} "
                    
                    karaoke_text = karaoke_text.strip()
                    
                    # Добавляем fade in/out эффект
                    fade_in = 150  # мс
                    fade_out = 150  # мс
                    karaoke_text = f"{{\\fad({fade_in},{fade_out})}}{karaoke_text}"
                    
                    events.append(
                        f"Dialogue: 0,{format_ass_time(start_time)},{format_ass_time(end_time)},Karaoke,,0,0,0,,{karaoke_text}"
                    )
    
    # Записываем ASS файл
    with open(ass_path, 'w', encoding='utf-8') as f:
        f.write(ass_header)
        f.write('\n'.join(events))
    
    return ass_path


@app.route("/srt-to-karaoke", methods=["POST"])
def convert_srt_to_karaoke():
    """
    Конвертация SRT в ASS с караоке-эффектом
    
    JSON Body:
    {
        "srt_file": "путь к SRT файлу",
        "output_name": "имя выходного ASS файла (опционально)",
        "style": {
            "font_name": "Arial",
            "font_size": 18,
            "primary_color": "00FFFF",
            "outline_color": "000000",
            "margin_v": 120
        }
    }
    """
    try:
        data = request.get_json()
        
        srt_file = data.get("srt_file")
        output_name = data.get("output_name", f"karaoke_{uuid.uuid4().hex[:8]}.ass")
        style_config = data.get("style", {})
        
        if not srt_file:
            return jsonify({"error": "srt_file is required"}), 400
        
        srt_full = SHARED_DIR / srt_file
        if not srt_full.exists():
            return jsonify({"error": f"SRT file not found: {srt_file}"}), 404
        
        ass_full = SHARED_DIR / output_name
        
        srt_to_ass_karaoke(str(srt_full), str(ass_full), style_config)
        
        return jsonify({
            "success": True,
            "ass_file": output_name,
            "full_path": str(ass_full)
        })
        
    except Exception as e:
        logger.exception("Error converting SRT to karaoke")
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
