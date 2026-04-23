import os
import threading
import uuid
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_file, send_from_directory
from flask_cors import CORS

load_dotenv()

from downloader import download_clip
from hook_generator import generate_hook
from kick_api import get_clips
from transcriber import transcribe_video
from video_processor import process_clip

BASE_DIR = Path(__file__).parent
DOWNLOADS_DIR = BASE_DIR / 'downloads'
PROCESSED_DIR = BASE_DIR / 'processed'
DOWNLOADS_DIR.mkdir(exist_ok=True)
PROCESSED_DIR.mkdir(exist_ok=True)

app = Flask(__name__, static_folder='frontend', static_url_path='')
CORS(app)

# In-memory job store  {job_id: {...}}
JOBS: dict = {}
_jobs_lock = threading.Lock()


# ── Static frontend ──────────────────────────────────────────────────────────

@app.route('/')
def index():
    return send_from_directory('frontend', 'index.html')


# ── Clips ────────────────────────────────────────────────────────────────────

@app.route('/api/clips/<streamer>')
def api_get_clips(streamer: str):
    sort = request.args.get('sort', 'view')
    time_filter = request.args.get('time', 'month')
    page = max(1, int(request.args.get('page', 1)))
    try:
        clips = get_clips(streamer, sort=sort, time_filter=time_filter, page=page)
        return jsonify({'success': True, 'clips': clips})
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ── Processing jobs ──────────────────────────────────────────────────────────

@app.route('/api/process', methods=['POST'])
def api_process():
    data = request.get_json(force=True)
    clips = data.get('clips', [])
    if not clips:
        return jsonify({'error': 'Aucun clip sélectionné.'}), 400

    job_id = str(uuid.uuid4())
    with _jobs_lock:
        JOBS[job_id] = {
            'status': 'pending',
            'total': len(clips),
            'completed': 0,
            'clips': [],      # finished clips
            'errors': [],
            'steps': {},      # clip_id → current step label
        }

    t = threading.Thread(target=_run_job, args=(job_id, clips), daemon=True)
    t.start()
    return jsonify({'job_id': job_id})


@app.route('/api/job/<job_id>')
def api_job_status(job_id: str):
    with _jobs_lock:
        job = JOBS.get(job_id)
    if job is None:
        return jsonify({'error': 'Job introuvable.'}), 404
    return jsonify(job)


# ── Media serving ────────────────────────────────────────────────────────────

@app.route('/api/preview/<filename>')
def api_preview(filename: str):
    safe = Path(filename).name   # strip any directory traversal
    return send_file(
        PROCESSED_DIR / safe,
        mimetype='video/mp4',
        conditional=True,   # supports HTTP Range for video seeking
    )


@app.route('/api/download/<filename>')
def api_download(filename: str):
    safe = Path(filename).name
    return send_file(
        PROCESSED_DIR / safe,
        as_attachment=True,
        download_name=safe,
    )


# ── Job worker ───────────────────────────────────────────────────────────────

def _set_step(job_id: str, clip_id: str, step: str):
    with _jobs_lock:
        JOBS[job_id]['steps'][clip_id] = step


def _run_job(job_id: str, clips: list):
    with _jobs_lock:
        JOBS[job_id]['status'] = 'processing'

    for i, clip in enumerate(clips):
        clip_id = str(clip.get('id', uuid.uuid4()))
        try:
            _set_step(job_id, clip_id, 'Téléchargement...')
            raw_path = str(DOWNLOADS_DIR / f'{clip_id}.mp4')
            download_clip(clip['clip_url'], raw_path)

            _set_step(job_id, clip_id, 'Transcription audio...')
            words = transcribe_video(raw_path)

            _set_step(job_id, clip_id, 'Génération du hook IA...')
            transcript = ' '.join(w['word'] for w in words)
            hook = generate_hook(transcript, clip.get('title', ''))

            _set_step(job_id, clip_id, 'Montage vidéo...')
            out_filename = f'{clip_id}_final.mp4'
            out_path = str(PROCESSED_DIR / out_filename)
            process_clip(raw_path, out_path, words, hook)

            with _jobs_lock:
                JOBS[job_id]['clips'].append({
                    'id': clip_id,
                    'title': clip.get('title', 'Clip'),
                    'filename': out_filename,
                    'hook': hook,
                    'thumbnail_url': clip.get('thumbnail_url', ''),
                })
            _set_step(job_id, clip_id, 'Terminé ✓')

        except Exception as exc:
            with _jobs_lock:
                JOBS[job_id]['errors'].append({
                    'clip_id': clip_id,
                    'title': clip.get('title', clip_id),
                    'error': str(exc),
                })
            _set_step(job_id, clip_id, f'Erreur : {exc}')

        with _jobs_lock:
            JOBS[job_id]['completed'] = i + 1

    with _jobs_lock:
        JOBS[job_id]['status'] = 'done'


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f'  → http://localhost:{port}')
    app.run(host='0.0.0.0', port=port, debug=False, threaded=True)
