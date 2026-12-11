import os
import json
import urllib.request
import urllib.parse
from flask import Flask, render_template_string, request, jsonify

app = Flask(__name__)

HTML_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
    <meta name="apple-mobile-web-app-title" content="WePlayer">
    <title>WePlayer — Luxury Edition</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }
        body {
            background-color: #09090B;
            color: #F2F2F5;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            padding-bottom: 40px;
        }
        .header {
            background: linear-gradient(180deg, #141210 0%, #09090B 100%);
            border-bottom: 1px solid #2C2518;
            padding: 16px;
            position: sticky;
            top: 0;
            z-index: 100;
        }
        .brand {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 12px;
        }
        .brand-title { font-size: 20px; font-weight: 800; color: #FFFFFF; }
        .brand-sub { font-size: 10px; font-weight: 700; color: #D4AF37; letter-spacing: 2px; }
        .search-box { display: flex; gap: 8px; }
        .search-input {
            flex: 1;
            background-color: #18181C;
            border: 1px solid #2E2E35;
            border-radius: 10px;
            padding: 11px 14px;
            color: #FFFFFF;
            font-size: 15px;
            outline: none;
        }
        .search-input:focus { border-color: #D4AF37; }
        .btn-red {
            background-color: #E50914;
            color: #FFFFFF;
            border: 1px solid #FF2E38;
            border-radius: 10px;
            padding: 0 16px;
            font-weight: 700;
            font-size: 14px;
            cursor: pointer;
        }
        .btn-gold {
            background-color: #181510;
            color: #E8C766;
            border: 1px solid #8C6D1F;
            border-radius: 8px;
            padding: 6px 12px;
            font-size: 12px;
            font-weight: 700;
            cursor: pointer;
        }
        .player-card {
            margin: 14px 16px;
            background-color: #121215;
            border: 1px solid #2C2518;
            border-radius: 14px;
            overflow: hidden;
        }
        .player-header {
            padding: 8px 14px;
            font-size: 10px;
            font-weight: 800;
            color: #D4AF37;
            letter-spacing: 1.5px;
            border-bottom: 1px solid #221D14;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .video-wrapper {
            position: relative;
            width: 100%;
            padding-top: 56.25%;
            background-color: #000000;
        }
        .video-wrapper iframe {
            position: absolute;
            top: 0; left: 0;
            width: 100%; height: 100%;
            border: none;
        }
        .now-playing-info { padding: 12px 14px; }
        .now-title { font-size: 14px; font-weight: 700; color: #FFFFFF; margin-bottom: 4px; }
        .now-sub { font-size: 12px; color: #9E9EA6; }
        .status-bar {
            margin: 0 16px 10px;
            font-size: 12px;
            color: #B8A56A;
        }
        .results-list { padding: 0 16px; display: flex; flex-direction: column; gap: 10px; }
        .track-item {
            display: flex;
            align-items: center;
            background-color: #131317;
            border: 1px solid #222228;
            border-radius: 12px;
            padding: 10px;
            gap: 12px;
        }
        .track-item.active { border-color: #D4AF37; background-color: #211517; }
        .track-thumb {
            width: 72px;
            height: 54px;
            border-radius: 8px;
            object-fit: cover;
            background-color: #1A1A1D;
            flex-shrink: 0;
        }
        .track-meta { flex: 1; min-width: 0; }
        .track-title {
            font-size: 13px;
            font-weight: 700;
            color: #F5F5F7;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            margin-bottom: 3px;
        }
        .track-channel { font-size: 11px; color: #9E9EA6; }
        .track-actions { display: flex; gap: 6px; flex-shrink: 0; }
        .btn-play-sm {
            background-color: #E50914;
            color: #FFF;
            border: none;
            border-radius: 8px;
            padding: 8px 12px;
            font-size: 12px;
            font-weight: 700;
            cursor: pointer;
        }
        .sig {
            text-align: center;
            color: #8C7740;
            font-style: italic;
            font-size: 11px;
            margin-top: 24px;
        }
    </style>
</head>
<body>
    <div class="header">
        <div class="brand">
            <div>
                <div class="brand-title">WePlayer</div>
                <div class="brand-sub">PLATINUM AUDIO • iOS</div>
            </div>
            <button class="btn-gold" onclick="loadTrending()">🔥 Trending</button>
        </div>
        <div class="search-box">
            <input type="text" id="searchInput" class="search-input" placeholder="Search songs, artists, or YouTube link..." onkeypress="if(event.key==='Enter') searchTracks()">
            <button class="btn-red" onclick="searchTracks()">Search</button>
        </div>
    </div>

    <div class="player-card">
        <div class="player-header">
            <span>NOW PLAYING</span>
            <span id="playerBadge">READY</span>
        </div>
        <div class="video-wrapper">
            <iframe id="ytPlayer" src="" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
        </div>
        <div class="now-playing-info">
            <div class="now-title" id="nowTitle">Select a song to play</div>
            <div class="now-sub" id="nowChannel">WePlayer Luxury Edition</div>
        </div>
    </div>

    <div class="status-bar" id="statusText">Search for a track or tap Trending</div>
    <div class="results-list" id="resultsList"></div>
    <div class="sig">made by amY</div>

    <script>
        let currentTracks = [];

        function extractVideoId(input) {
            const regExp = /(?:youtube\.com\/(?:[^\/]+\/.+\/|(?:v|e(?:mbed)?)\/|.*[?&]v=)|youtu\.be\/)([^"&?\/\s]{11})/;
            const match = input.match(regExp);
            return match ? match[1] : null;
        }

        async function searchTracks() {
            const q = document.getElementById('searchInput').value.trim();
            if (!q) return;

            const directId = extractVideoId(q);
            if (directId) {
                playVideo(directId, "Direct YouTube Video", "YouTube", -1);
                return;
            }

            document.getElementById('statusText').innerText = "Searching...";
            try {
                const res = await fetch('/api/search?q=' + encodeURIComponent(q));
                const data = await res.json();
                if (data.error) {
                    document.getElementById('statusText').innerText = "Error: " + data.error;
                    return;
                }
                renderResults(data.results || []);
            } catch (err) {
                document.getElementById('statusText').innerText = "Network error while searching.";
            }
        }

        async function loadTrending() {
            document.getElementById('statusText').innerText = "Loading trending music...";
            try {
                const res = await fetch('/api/search?trending=1');
                const data = await res.json();
                renderResults(data.results || []);
            } catch (err) {
                document.getElementById('statusText').innerText = "Failed to load trending.";
            }
        }

        function renderResults(tracks) {
            currentTracks = tracks;
            const list = document.getElementById('resultsList');
            list.innerHTML = "";
            document.getElementById('statusText').innerText = tracks.length + " tracks found";

            tracks.forEach((t, idx) => {
                const item = document.createElement('div');
                item.className = 'track-item';
                item.id = 'track-' + idx;
                item.innerHTML = `
                    <img class="track-thumb" src="${t.thumb}" alt="cover">
                    <div class="track-meta" onclick="playVideo('${t.id}', ${JSON.stringify(t.title)}, ${JSON.stringify(t.channel)}, ${idx})">
                        <div class="track-title">${t.title}</div>
                        <div class="track-channel">${t.channel} • ${t.duration}</div>
                    </div>
                    <div class="track-actions">
                        <button class="btn-play-sm" onclick="playVideo('${t.id}', ${JSON.stringify(t.title)}, ${JSON.stringify(t.channel)}, ${idx})">▶ Play</button>
                    </div>
                `;
                list.appendChild(item);
            });
        }

        function playVideo(vidId, title, channel, idx) {
            document.querySelectorAll('.track-item').forEach(el => el.classList.remove('active'));
            if (idx >= 0 && document.getElementById('track-' + idx)) {
                document.getElementById('track-' + idx).classList.add('active');
            }
            const iframe = document.getElementById('ytPlayer');
            iframe.src = "https://www.youtube.com/embed/" + vidId + "?autoplay=1&playsinline=1&rel=0";
            document.getElementById('nowTitle').innerText = title;
            document.getElementById('nowChannel').innerText = channel;
            document.getElementById('playerBadge').innerText = "PLAYING";
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }

        window.onload = loadTrending;
    </script>
</body>
</html>
"""

def search_youtube_scrape(query):
    encoded = urllib.parse.quote(query)
    url = f"https://www.youtube.com/results?search_query={encoded}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    marker = "var ytInitialData = "
    start = html.find(marker)
    if start == -1:
        return []
    start += len(marker)
    end = html.find(";</script>", start)
    if end == -1:
        return []

    data = json.loads(html[start:end])
    results = []
    try:
        sections = data["contents"]["twoColumnSearchResultsRenderer"]["primaryContents"]["sectionListRenderer"]["contents"]
        for sec in sections:
            items = sec.get("itemSectionRenderer", {}).get("contents", [])
            for item in items:
                vr = item.get("videoRenderer")
                if not vr:
                    continue
                vid_id = vr.get("videoId", "")
                if not vid_id:
                    continue
                title_runs = vr.get("title", {}).get("runs", [])
                title = title_runs[0]["text"] if title_runs else "Untitled"
                owner_runs = vr.get("ownerText", {}).get("runs", [])
                channel = owner_runs[0]["text"] if owner_runs else "YouTube"
                dur = vr.get("lengthText", {}).get("simpleText", "--:--")
                results.append({
                    "id": vid_id,
                    "title": title,
                    "channel": channel,
                    "duration": dur,
                    "thumb": f"https://i.ytimg.com/vi/{vid_id}/mqdefault.jpg",
                })
                if len(results) >= 15:
                    return results
    except Exception:
        pass
    return results

@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route("/api/search")
def api_search():
    is_trending = request.args.get("trending") == "1"
    query = "trending music Malaysia" if is_trending else request.args.get("q", "").strip()
    if not query:
        return jsonify({"results": []})
    try:
        tracks = search_youtube_scrape(query)
        return jsonify({"results": tracks})
    except Exception as e:
        return jsonify({"error": str(e), "results": []})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
