import os
import re
import json
import tempfile
import urllib.request
import urllib.parse
import urllib.error
from flask import Flask, Response, render_template_string, request, jsonify, send_file

try:
    import yt_dlp
    from yt_dlp.networking.impersonate import ImpersonateTarget
    HAS_YTDLP = True
except Exception:
    HAS_YTDLP = False

app = Flask(__name__)

# Render build.sh installs Deno here. yt-dlp uses it to solve YouTube's
# JavaScript player challenges; yt-dlp[default] supplies matching EJS scripts.
DENO_PATH = os.environ.get(
    "DENO_PATH",
    os.path.join(os.path.dirname(__file__), ".deno", "bin", "deno"),
)
YTDLP_JS_OPTS = (
    {"js_runtimes": {"deno": {"path": DENO_PATH}}}
    if os.path.isfile(DENO_PATH)
    else {}
)

YOUTUBE_CLIENTS = ("ios", "android", "mweb", "web_safari", "web")

def extract_with_youtube_fallback(url, ydl_opts):
    """Try alternate YouTube player clients before returning an extraction error."""
    last_error = None
    for client in YOUTUBE_CLIENTS:
        fallback_opts = {
            **YTDLP_JS_OPTS,
            **ydl_opts,
            "extractor_args": {
                "youtube": {
                    "player_client": [client],
                }
            },
            "retries": 3,
            "fragment_retries": 3,
            "impersonate": ImpersonateTarget(client="chrome"),
        }
        try:
            with yt_dlp.YoutubeDL(fallback_opts) as ydl:
                info = ydl.extract_info(url, download=ydl_opts.get("download", False))
                if info:
                    return info
        except Exception as e:
            last_error = e
            app.logger.warning(
                "YouTube extraction failed for player client %s (%s): %s",
                client,
                type(e).__name__,
                str(e) or "no error message",
            )
    if last_error:
        raise last_error
    return None

def download_with_youtube_fallback(url, ydl_opts):
    last_error = None
    for client in YOUTUBE_CLIENTS:
        fallback_opts = {
            **YTDLP_JS_OPTS,
            **ydl_opts,
            "extractor_args": {
                "youtube": {
                    "player_client": [client],
                }
            },
            "retries": 3,
            "fragment_retries": 3,
            "impersonate": ImpersonateTarget(client="chrome"),
        }
        try:
            with yt_dlp.YoutubeDL(fallback_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                if info:
                    return ydl.prepare_filename(info)
        except Exception as e:
            last_error = e
            app.logger.warning(
                "YouTube download failed for player client %s (%s): %s",
                client,
                type(e).__name__,
                str(e) or "no error message",
            )
    if last_error:
        raise last_error
    return None

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
  <meta name="apple-mobile-web-app-title" content="WePlayer" />
  <title>WePlayer — Luxury Edition</title>
  <style>
    :root {
      --bg-dark: #09090B;
      --bg-card: #121216;
      --bg-elevated: #19191F;
      --red: #E50914;
      --red-hover: #FF1E29;
      --gold: #D4AF37;
      --gold-light: #F3D97E;
      --text-main: #F5F5F7;
      --text-muted: #9A9AA2;
      --border: #26221A;
    }
    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    body {
      margin: 0;
      padding: 0;
      background-color: var(--bg-dark);
      color: var(--text-main);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      padding-bottom: 110px;
    }
    header {
      position: sticky;
      top: 0;
      z-index: 50;
      background: rgba(9, 9, 11, 0.94);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
      padding: 14px 16px 10px;
    }
    .brand-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 12px;
    }
    .brand-title {
      font-size: 20px;
      font-weight: 800;
      letter-spacing: 0.4px;
    }
    .brand-sub {
      font-size: 9px;
      font-weight: 700;
      color: var(--gold);
      letter-spacing: 2px;
    }
    .nav-pills {
      display: flex;
      gap: 8px;
      margin-bottom: 10px;
      overflow-x: auto;
    }
    .pill {
      background: var(--bg-elevated);
      color: var(--text-muted);
      border: 1px solid #2A2A32;
      border-radius: 20px;
      padding: 6px 14px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
    }
    .pill.active {
      background: #241214;
      color: #FFFFFF;
      border-color: var(--red);
    }
    .search-box {
      display: flex;
      gap: 8px;
    }
    .search-box input {
      flex: 1;
      background: var(--bg-elevated);
      border: 1px solid #303038;
      border-radius: 10px;
      padding: 11px 14px;
      color: #FFF;
      font-size: 15px;
      outline: none;
    }
    .search-box input:focus {
      border-color: var(--gold);
    }
    .btn-red {
      background: var(--red);
      color: #FFF;
      border: none;
      border-radius: 10px;
      padding: 0 16px;
      font-weight: 700;
      font-size: 14px;
      cursor: pointer;
    }
    .container {
      padding: 14px 16px;
      max-width: 720px;
      margin: 0 auto;
    }
    .preview-card {
      background: var(--bg-card);
      border: 1px solid #332A18;
      border-radius: 14px;
      padding: 12px;
      margin-bottom: 16px;
    }
    .preview-tag {
      font-size: 10px;
      font-weight: 800;
      color: var(--gold);
      letter-spacing: 1.5px;
      margin-bottom: 8px;
    }
    video {
      width: 100%;
      max-height: 220px;
      background: #000;
      border-radius: 10px;
      border: 1px solid #2C2518;
    }
    .now-title {
      font-size: 14px;
      font-weight: 700;
      margin: 8px 0 4px;
    }
    .status-text {
      font-size: 12px;
      color: #B8A56A;
      margin-bottom: 10px;
    }
    .track-list {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .track-item {
      display: flex;
      align-items: center;
      gap: 12px;
      background: var(--bg-card);
      border: 1px solid #222228;
      border-radius: 12px;
      padding: 10px;
    }
    .track-thumb {
      width: 72px;
      height: 48px;
      border-radius: 7px;
      object-fit: cover;
      background: #1B1B20;
      flex-shrink: 0;
    }
    .track-info {
      flex: 1;
      min-width: 0;
    }
    .track-title {
      font-size: 14px;
      font-weight: 600;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .track-meta {
      font-size: 12px;
      color: var(--text-muted);
      margin-top: 3px;
    }
    .track-actions {
      display: flex;
      gap: 6px;
      flex-shrink: 0;
    }
    .btn-sm-play {
      background: var(--red);
      color: #FFF;
      border: none;
      border-radius: 7px;
      padding: 7px 11px;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-sm-gold {
      background: #1C1810;
      color: var(--gold-light);
      border: 1px solid #6E561B;
      border-radius: 7px;
      padding: 7px 9px;
      font-size: 11px;
      font-weight: 700;
      text-decoration: none;
    }
    .sig {
      text-align: center;
      font-size: 11px;
      color: #7D6B3B;
      font-style: italic;
      margin-top: 24px;
    }
  </style>
</head>
<body>
  <header>
    <div class="brand-row">
      <div>
        <div class="brand-title">WePlayer</div>
        <div class="brand-sub">PLATINUM AUDIO • IOS EDITION</div>
      </div>
    </div>
    <div class="nav-pills">
      <button class="pill active" id="tab-search" onclick="switchTab('search')">Search</button>
      <button class="pill" id="tab-trending" onclick="loadTrending()">Trending</button>
      <button class="pill" id="tab-library" onclick="showSaved('library')">Library</button>
      <button class="pill" id="tab-recent" onclick="showSaved('recent')">Recent</button>
    </div>
    <div class="search-box">
      <input type="text" id="queryInput" placeholder="Search songs, artists, or paste YouTube link..." onkeypress="if(event.key==='Enter') doSearch()" />
      <button class="btn-red" onclick="doSearch()">Search</button>
    </div>
  </header>

  <div class="container">
    <div class="preview-card">
      <div class="preview-tag">NOW PREVIEWING</div>
      <video id="player" controls playsinline webkit-playsinline preload="metadata" x-webkit-airplay="allow"></video>
      <div class="now-title" id="nowTitle">Ready to play music</div>
      <div class="status-text" id="statusLabel">Search a track or tap Trending to begin</div>
    </div>

    <div class="track-list" id="trackList"></div>
    <div class="sig">made by amY</div>
  </div>

  <script>
    let currentTracks = [];
    let libraryTracks = JSON.parse(localStorage.getItem('weplayer_lib') || '[]');
    let recentTracks = JSON.parse(localStorage.getItem('weplayer_recent') || '[]');

    function setActiveTab(id) {
      document.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
      const el = document.getElementById(id);
      if (el) el.classList.add('active');
    }

    function switchTab(tab) {
      setActiveTab('tab-' + tab);
      if (tab === 'search') {
        document.getElementById('queryInput').focus();
      }
    }

    async function loadTrending() {
      setActiveTab('tab-trending');
      await fetchTracks('/api/search?trending=1');
    }

    async function doSearch() {
      const q = document.getElementById('queryInput').value.trim();
      if (!q) return;
      setActiveTab('tab-search');
      await fetchTracks('/api/search?q=' + encodeURIComponent(q));
    }

    async function fetchTracks(endpoint) {
      const status = document.getElementById('statusLabel');
      status.textContent = 'Searching...';
      try {
        const res = await fetch(endpoint);
        const data = await res.json();
        if (data.error) {
          status.textContent = 'Error: ' + data.error;
          return;
        }
        currentTracks = data.results || [];
        renderTracks(currentTracks);
        status.textContent = currentTracks.length + ' tracks found';
      } catch (e) {
        status.textContent = 'Network error: ' + e.message;
      }
    }

    function showSaved(type) {
      setActiveTab('tab-' + type);
      const list = type === 'library' ? libraryTracks : recentTracks;
      currentTracks = list;
      renderTracks(list);
      document.getElementById('statusLabel').textContent =
        (type === 'library' ? 'Saved Library: ' : 'Recently Played: ') + list.length + ' tracks';
    }

    function toggleSave(idx) {
      const track = currentTracks[idx];
      if (!track) return;
      const exists = libraryTracks.findIndex(t => t.id === track.id);
      if (exists >= 0) {
        libraryTracks.splice(exists, 1);
      } else {
        libraryTracks.unshift(track);
      }
      localStorage.setItem('weplayer_lib', JSON.stringify(libraryTracks));
      renderTracks(currentTracks);
    }

    function renderTracks(tracks) {
      const container = document.getElementById('trackList');
      container.innerHTML = '';
      tracks.forEach((t, idx) => {
        const isSaved = libraryTracks.some(item => item.id === t.id);
        const div = document.createElement('div');
        div.className = 'track-item';
        div.innerHTML = `
          <img class="track-thumb" src="${t.thumb}" alt="" />
          <div class="track-info">
            <div class="track-title">${escapeHtml(t.title)}</div>
            <div class="track-meta">${escapeHtml(t.channel)} • ${t.duration}</div>
          </div>
          <div class="track-actions">
            <button class="btn-sm-play" onclick="playTrack(${idx})">▶</button>
            <button class="btn-sm-gold" onclick="toggleSave(${idx})">${isSaved ? '♥' : '♡'}</button>
            <a class="btn-sm-gold" href="/api/download?url=${encodeURIComponent(t.url)}&title=${encodeURIComponent(t.title)}">Save</a>
          </div>
        `;
        container.appendChild(div);
      });
    }

    async function playTrack(idx) {
      const track = currentTracks[idx];
      if (!track) return;
      const status = document.getElementById('statusLabel');
      const nowTitle = document.getElementById('nowTitle');
      const player = document.getElementById('player');

      nowTitle.textContent = track.title;
      status.textContent = 'Preparing video for iPhone...';

      // Reset the previous media pipeline before assigning a new source.
      player.pause();
      player.removeAttribute('src');
      player.load();

      // Safari may reject play() after an awaited network request because the
      // original tap is no longer an active user gesture. Load first and let
      // the user start playback with the native video controls.
      player.onerror = () => {
        const mediaError = player.error;
        const messages = {
          1: 'Playback was cancelled.',
          2: 'Network error while loading the video.',
          3: 'This video codec is not supported by this iPhone.',
          4: 'Safari cannot open this video stream.'
        };
        status.textContent = 'Playback error: ' +
          (mediaError ? (messages[mediaError.code] || 'Unknown media error.') : 'Video could not be loaded.');
      };
      player.onloadedmetadata = () => {
        status.textContent = 'Video ready. Tap Play in the video controls.';
      };
      player.onplaying = () => {
        status.textContent = 'Now playing: ' + track.title;
      };
      player.onwaiting = () => {
        status.textContent = 'Buffering video...';
      };

      recentTracks = [track, ...recentTracks.filter(t => t.id !== track.id)].slice(0, 30);
      localStorage.setItem('weplayer_recent', JSON.stringify(recentTracks));

      try {
        const res = await fetch('/api/stream?url=' + encodeURIComponent(track.url));
        const data = await res.json();
        if (!res.ok || data.error || !data.stream_url) {
          status.textContent = 'Playback error: ' + (data.error || 'No playable stream returned.');
          return;
        }

        player.src = data.proxy_url || data.stream_url;
        player.load();
        status.textContent = 'Stream loaded. Tap Play in the video controls.';
      } catch (e) {
        status.textContent = 'Stream error: ' + e.message;
      }
    }

    function escapeHtml(str) {
      return (str || '').replace(/[&<>"']/g, m => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
      }[m]));
    }
  </script>
</body>
</html>
"""

def format_duration(seconds):
    if not seconds:
        return "--:--"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"

@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route("/api/search")
def api_search():
    if not HAS_YTDLP:
        return jsonify({"error": "yt-dlp is not installed on the server."}), 500
    is_trending = request.args.get("trending") == "1"
    query = request.args.get("q", "").strip()
    if not is_trending and not query:
        return jsonify({"results": []})

    target = "ytsearch15:trending music Malaysia" if is_trending else f"ytsearch15:{query}"
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
    }
    try:
        try:
            with yt_dlp.YoutubeDL({**YTDLP_JS_OPTS, **ydl_opts}) as ydl:
                info = ydl.extract_info(target, download=False)
        except Exception:
            info = extract_with_youtube_fallback(target, ydl_opts)
        entries = info.get("entries", []) if info else []
        results = []
        for entry in entries:
            if not entry:
                continue
            vid_id = entry.get("id", "")
            url = entry.get("url") or f"https://www.youtube.com/watch?v={vid_id}"
            if not url.startswith("http"):
                url = f"https://www.youtube.com/watch?v={vid_id}"
            results.append({
                "id": vid_id,
                "title": entry.get("title", "Untitled"),
                "channel": entry.get("uploader") or entry.get("channel") or "YouTube",
                "duration": format_duration(entry.get("duration")),
                "url": url,
                "thumb": f"https://i.ytimg.com/vi/{vid_id}/mqdefault.jpg" if vid_id else "",
            })
        return jsonify({"results": results})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/stream")
def api_stream():
    if not HAS_YTDLP:
        return jsonify({"error": "yt-dlp is not installed on the server."}), 500
    video_url = request.args.get("url", "").strip()
    if not video_url:
        return jsonify({"error": "Missing URL"}), 400

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        # Prefer a progressive MP4 stream with iPhone-friendly H.264 video
        # and AAC audio. Progressive streams avoid separate DASH tracks.
        "format": (
            "best[ext=mp4][vcodec^=avc1][acodec^=mp4a][height<=720]/"
            "best[ext=mp4][vcodec^=avc1][acodec^=mp4a]/"
            "best[ext=mp4][vcodec!=none][acodec!=none]"
        ),
        "format_sort": ["res:720", "vcodec:avc", "acodec:m4a", "ext:mp4"],
    }
    try:
        info = extract_with_youtube_fallback(video_url, ydl_opts)
        if (
            info and info.get("url")
            and info.get("vcodec") not in (None, "none")
            and info.get("acodec") not in (None, "none")
            and info.get("ext") == "mp4"
        ):
            return jsonify({
                "stream_url": info["url"],
                "proxy_url": "/api/stream_proxy?url=" + urllib.parse.quote(info["url"], safe=""),
                "ext": info.get("ext"),
                "vcodec": info.get("vcodec"),
                "acodec": info.get("acodec"),
            })

        formats = (info or {}).get("formats") or []
        muxed = [
            f for f in formats
            if f.get("url")
            and f.get("vcodec") not in (None, "none")
            and f.get("acodec") not in (None, "none")
            and f.get("ext") == "mp4"
        ]
        if muxed:
            # Prefer H.264/AAC, then the highest available resolution.
            muxed.sort(
                key=lambda f: (
                    str(f.get("vcodec", "")).startswith("avc1"),
                    str(f.get("acodec", "")).startswith("mp4a"),
                    f.get("height") or 0,
                ),
                reverse=True,
            )
            chosen = muxed[0]
            return jsonify({
                "stream_url": chosen["url"],
                "proxy_url": "/api/stream_proxy?url=" + urllib.parse.quote(chosen["url"], safe=""),
                "ext": chosen.get("ext"),
                "vcodec": chosen.get("vcodec"),
                "acodec": chosen.get("acodec"),
            })
        return jsonify({"error": "No MP4 video with audio is available for iPhone playback."}), 404
    except Exception as e:
        app.logger.exception("Failed to prepare YouTube stream")
        message = str(e).strip() or (
            f"{type(e).__name__} without an error message; see server logs."
        )
        return jsonify({"error": message}), 500

@app.route("/api/stream_proxy")
def api_stream_proxy():
    stream_url = request.args.get("url", "").strip()
    if not stream_url:
        return jsonify({"error": "Missing stream URL"}), 400

    try:
        parsed = urllib.parse.urlparse(stream_url)
        allowed_host = parsed.scheme == "https" and (
            parsed.hostname == "googlevideo.com"
            or (parsed.hostname or "").endswith(".googlevideo.com")
        )
        if not allowed_host:
            return jsonify({"error": "Unsupported stream host"}), 400
    except ValueError:
        return jsonify({"error": "Invalid stream URL"}), 400

    upstream_headers = {
        "User-Agent": request.headers.get(
            "User-Agent",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)",
        ),
        "Accept": "*/*",
    }
    for header in ("Range", "If-Range"):
        value = request.headers.get(header)
        if value:
            upstream_headers[header] = value

    upstream_request = urllib.request.Request(stream_url, headers=upstream_headers)
    try:
        upstream = urllib.request.urlopen(upstream_request, timeout=30)
    except urllib.error.HTTPError as e:
        return Response(status=e.code)
    except urllib.error.URLError:
        return jsonify({"error": "The upstream video server could not be reached."}), 502

    upstream_headers = dict(upstream.headers.items())

    def generate():
        try:
            while True:
                chunk = upstream.read(64 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            upstream.close()

    response_headers = {
        "Accept-Ranges": upstream_headers.get("Accept-Ranges", "bytes"),
        "Cache-Control": "private, max-age=300",
    }
    for header in ("Content-Type", "Content-Length", "Content-Range", "Last-Modified", "ETag"):
        value = upstream_headers.get(header)
        if value:
            response_headers[header] = value

    status = upstream.getcode() or 200
    return Response(generate(), status=status, headers=response_headers)

@app.route("/api/download")
def api_download():
    if not HAS_YTDLP:
        return "yt-dlp not installed", 500
    video_url = request.args.get("url", "").strip()
    raw_title = request.args.get("title", "WePlayer_Track")
    safe_title = re.sub(r'[\\/*?:"<>|]', "", raw_title)[:60] or "WePlayer_Track"

    tmp_dir = tempfile.mkdtemp()
    out_tmpl = os.path.join(tmp_dir, f"{safe_title}.%(ext)s")
    ydl_opts = {
        "format": "best[ext=mp4]/best",
        "outtmpl": out_tmpl,
        "quiet": True,
    }
    try:
        downloaded_path = download_with_youtube_fallback(video_url, ydl_opts)
        if not downloaded_path or not os.path.exists(downloaded_path):
            return "Download error: No downloaded file was produced.", 500
        return send_file(downloaded_path, as_attachment=True)
    except Exception as e:
        return f"Download error: {e}", 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
