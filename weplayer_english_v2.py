import sys
import os
import json
import math
import urllib.request
import urllib.parse

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QSlider, QFrame, QListWidget, QListWidgetItem,
    QAbstractItemView
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, QSize, QPointF, QEvent
)
from PyQt6.QtGui import (
    QIcon, QPixmap, QPainter, QColor, QLinearGradient, QBrush,
    QPolygonF, QKeySequence, QShortcut
)

try:
    import vlc
    HAS_VLC = True
except Exception:
    HAS_VLC = False

try:
    import yt_dlp
    HAS_YTDLP = True
except Exception:
    HAS_YTDLP = False


def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


class AnimatedFlameWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(22, 22)
        self.phase = 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(45)

    def _tick(self):
        self.phase += 0.28
        if self.phase > math.pi * 20:
            self.phase = 0.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        sway = math.sin(self.phase) * 1.6
        flicker = math.cos(self.phase * 1.7) * 1.2

        outer_path = QPolygonF([
            QPointF(w * 0.50, h * 0.94),
            QPointF(w * 0.18, h * 0.72),
            QPointF(w * 0.22, h * 0.44),
            QPointF(w * 0.36 + sway * 0.5, h * 0.28),
            QPointF(w * 0.50 + sway, h * 0.08 + flicker),
            QPointF(w * 0.66 + sway * 0.6, h * 0.26),
            QPointF(w * 0.80, h * 0.46),
            QPointF(w * 0.82, h * 0.72),
        ])
        grad_outer = QLinearGradient(0, h, 0, 0)
        grad_outer.setColorAt(0.0, QColor("#99000D"))
        grad_outer.setColorAt(0.55, QColor("#E50914"))
        grad_outer.setColorAt(1.0, QColor("#FF4D4D"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(grad_outer))
        painter.drawPolygon(outer_path)

        inner_path = QPolygonF([
            QPointF(w * 0.50, h * 0.90),
            QPointF(w * 0.32, h * 0.72),
            QPointF(w * 0.38, h * 0.48),
            QPointF(w * 0.50 - sway * 0.7, h * 0.28 - flicker * 0.6),
            QPointF(w * 0.63, h * 0.48),
            QPointF(w * 0.68, h * 0.72),
        ])
        grad_inner = QLinearGradient(0, h, 0, h * 0.25)
        grad_inner.setColorAt(0.0, QColor("#D4AF37"))
        grad_inner.setColorAt(1.0, QColor("#FFF0A6"))
        painter.setBrush(QBrush(grad_inner))
        painter.drawPolygon(inner_path)

        spark_y = h * (0.18 - ((self.phase * 0.04) % 0.14))
        spark_x = w * 0.50 + math.sin(self.phase * 2.1) * 3.0
        painter.setBrush(QColor(255, 215, 90, 210))
        painter.drawEllipse(QPointF(spark_x, spark_y), 1.3, 1.3)


class SuggestionWorker(QThread):
    suggestions_ready = pyqtSignal(str, list)

    def __init__(self, query):
        super().__init__()
        self.query = query

    def run(self):
        q = self.query.strip()
        if not q:
            self.suggestions_ready.emit(q, [])
            return
        try:
            encoded = urllib.parse.quote(q)
            url = f"https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&q={encoded}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                items = data[1][:8] if isinstance(data, list) and len(data) > 1 else []
                self.suggestions_ready.emit(q, items)
        except Exception:
            self.suggestions_ready.emit(q, [])


class SearchWorker(QThread):
    results_ready = pyqtSignal(list)
    error_occurred = pyqtSignal(str)

    def __init__(self, query, is_trending=False):
        super().__init__()
        self.query = query
        self.is_trending = is_trending

    def run(self):
        if not HAS_YTDLP:
            self.error_occurred.emit("yt-dlp is not installed. Run: pip install yt-dlp")
            return
        try:
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "extract_flat": True,
                "skip_download": True,
            }
            search_target = "ytsearch15:trending music Malaysia" if self.is_trending else f"ytsearch15:{self.query}"
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(search_target, download=False)
                entries = info.get("entries", []) if info else []
                results = []
                for entry in entries:
                    if not entry:
                        continue
                    vid_id = entry.get("id", "")
                    title = entry.get("title", "Untitled")
                    channel = entry.get("uploader") or entry.get("channel") or "YouTube"
                    dur = entry.get("duration")
                    dur_str = self._format_duration(dur)
                    url = entry.get("url") or f"https://www.youtube.com/watch?v={vid_id}"
                    if not url.startswith("http"):
                        url = f"https://www.youtube.com/watch?v={vid_id}"
                    thumb = f"https://i.ytimg.com/vi/{vid_id}/mqdefault.jpg" if vid_id else ""
                    results.append({
                        "id": vid_id,
                        "title": title,
                        "channel": channel,
                        "duration": dur_str,
                        "url": url,
                        "thumb": thumb,
                    })
                self.results_ready.emit(results)
        except Exception as e:
            self.error_occurred.emit(str(e))

    @staticmethod
    def _format_duration(seconds):
        if not seconds:
            return "--:--"
        seconds = int(seconds)
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        if h > 0:
            return f"{h}:{m:02d}:{s:02d}"
        return f"{m}:{s:02d}"


class StreamResolverWorker(QThread):
    # Emits: track_info, video_url, audio_url (audio_url empty if video_url is muxed)
    stream_ready = pyqtSignal(dict, str, str)
    error_occurred = pyqtSignal(str)

    def __init__(self, track_info):
        super().__init__()
        self.track_info = track_info

    def run(self):
        if not HAS_YTDLP:
            self.error_occurred.emit("yt-dlp not found.")
            return
        try:
            # Flexible format fallback so YouTube SABR/HLS formats never fail
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "format": "best[height<=480][ext=mp4]/best[height<=720]/bestvideo[height<=480]+bestaudio/best/bestaudio",
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.track_info["url"], download=False)
                if not info:
                    self.error_occurred.emit("Failed to retrieve stream information.")
                    return

                # Case 1: Single muxed URL (contains both video & audio, or audio-only fallback)
                if info.get("url"):
                    self.stream_ready.emit(self.track_info, info["url"], "")
                    return

                # Case 2: Separate video + audio streams (requested_formats)
                req_formats = info.get("requested_formats") or []
                if len(req_formats) >= 2:
                    v_url = req_formats[0].get("url", "")
                    a_url = req_formats[1].get("url", "")
                    if v_url:
                        self.stream_ready.emit(self.track_info, v_url, a_url)
                        return

                # Case 3: Manual scan of available formats list
                formats = info.get("formats") or []
                muxed = [
                    f for f in formats
                    if f.get("url") and f.get("vcodec") != "none" and f.get("acodec") != "none"
                ]
                if muxed:
                    # Prefer <= 480p for smooth preview, else lowest available
                    under_480 = [f for f in muxed if (f.get("height") or 9999) <= 480]
                    chosen = under_480[-1] if under_480 else muxed[0]
                    self.stream_ready.emit(self.track_info, chosen["url"], "")
                    return

                audio_only = [f for f in formats if f.get("url") and f.get("acodec") != "none"]
                if audio_only:
                    self.stream_ready.emit(self.track_info, audio_only[-1]["url"], "")
                    return

                self.error_occurred.emit("No supported stream format found.")
        except Exception as e:
            self.error_occurred.emit(str(e))


class ThumbnailLoader(QThread):
    loaded = pyqtSignal(int, QPixmap)

    def __init__(self, row, url):
        super().__init__()
        self.row = row
        self.url = url

    def run(self):
        if not self.url:
            return
        try:
            req = urllib.request.Request(self.url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                data = resp.read()
                pix = QPixmap()
                pix.loadFromData(data)
                if not pix.isNull():
                    self.loaded.emit(self.row, pix)
        except Exception:
            pass


class DownloadWorker(QThread):
    finished_msg = pyqtSignal(str)

    def __init__(self, url, title, mode, folder):
        super().__init__()
        self.url = url
        self.title = title
        self.mode = mode
        self.folder = folder

    def run(self):
        if not HAS_YTDLP:
            self.finished_msg.emit("yt-dlp is not installed.")
            return
        try:
            out_tmpl = os.path.join(self.folder, "%(title)s.%(ext)s")
            if self.mode == "mp3":
                ydl_opts = {
                    "format": "bestaudio/best",
                    "outtmpl": out_tmpl,
                    "quiet": True,
                    "postprocessors": [{
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "192",
                    }],
                }
            else:
                ydl_opts = {
                    "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                    "outtmpl": out_tmpl,
                    "quiet": True,
                }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])
            self.finished_msg.emit(f"Download complete ({self.mode.upper()}): {self.title}")
        except Exception as e:
            self.finished_msg.emit(f"Download error: {e}")


class SearchInputLineEdit(QLineEdit):
    arrow_down_pressed = pyqtSignal()
    arrow_up_pressed = pyqtSignal()
    escape_pressed = pyqtSignal()

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Down:
            self.arrow_down_pressed.emit()
            event.accept()
            return
        elif key == Qt.Key.Key_Up:
            self.arrow_up_pressed.emit()
            event.accept()
            return
        elif key == Qt.Key.Key_Escape:
            self.escape_pressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class WePlayerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("WePlayer — Luxury Edition")
        self.resize(1240, 760)
        self.setMinimumSize(1020, 650)

        icon_path = resource_path("weplayer.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.results = []
        self.recent_tracks = []
        self.library_tracks = []
        self.current_index = -1
        self.current_track = None
        self.is_seeking = False
        self.repeat_mode = False
        self.shuffle_mode = False
        self._thumb_workers = []
        self._dl_workers = []
        self._suppress_suggest = False

        # VLC setup WITH video enabled for NOW PREVIEWING box
        self.vlc_instance = None
        self.player = None
        if HAS_VLC:
            try:
                self.vlc_instance = vlc.Instance("--quiet", "--no-video-title-show")
                self.player = self.vlc_instance.media_player_new()
            except Exception:
                self.player = None

        self._init_ui()
        self._apply_luxury_netflix_theme()
        self._setup_keyboard_navigation()

        self.suggest_debounce = QTimer(self)
        self.suggest_debounce.setSingleShot(True)
        self.suggest_debounce.timeout.connect(self._fetch_suggestions)

        self.playback_timer = QTimer(self)
        self.playback_timer.setInterval(300)
        self.playback_timer.timeout.connect(self._update_playback_ui)
        self.playback_timer.start()

        QApplication.instance().installEventFilter(self)

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        body_layout = QHBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # ================= LEFT SIDEBAR =================
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(260)
        sb_layout = QVBoxLayout(self.sidebar)
        sb_layout.setContentsMargins(16, 20, 16, 16)
        sb_layout.setSpacing(10)

        # Luxury Logo Header
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo_lbl = QLabel()
        logo_path = resource_path("weplayer_logo.png")
        if os.path.exists(logo_path):
            pix = QPixmap(logo_path).scaled(38, 38, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            logo_lbl.setPixmap(pix)
        brand_row.addWidget(logo_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        brand_title = QLabel("WePlayer")
        brand_title.setObjectName("BrandTitle")
        brand_sub = QLabel("PLATINUM AUDIO")
        brand_sub.setObjectName("BrandSub")
        title_col.addWidget(brand_title)
        title_col.addWidget(brand_sub)
        brand_row.addLayout(title_col)
        brand_row.addStretch()
        sb_layout.addLayout(brand_row)

        sb_layout.addSpacing(10)

        # Navigation Buttons
        self.btn_nav_search = QPushButton("  Search")
        self.btn_nav_search.setObjectName("NavBtnActive")
        self.btn_nav_search.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_nav_search.clicked.connect(lambda: self._switch_nav("search"))
        sb_layout.addWidget(self.btn_nav_search)

        self.btn_nav_library = QPushButton("  Library")
        self.btn_nav_library.setObjectName("NavBtn")
        self.btn_nav_library.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_nav_library.clicked.connect(lambda: self._switch_nav("library"))
        sb_layout.addWidget(self.btn_nav_library)

        self.btn_nav_recent = QPushButton("  Recent")
        self.btn_nav_recent.setObjectName("NavBtn")
        self.btn_nav_recent.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_nav_recent.clicked.connect(lambda: self._switch_nav("recent"))
        sb_layout.addWidget(self.btn_nav_recent)

        # Trending Button with Animated Flame
        self.trending_container = QFrame()
        self.trending_container.setObjectName("NavContainer")
        self.trending_container.setCursor(Qt.CursorShape.PointingHandCursor)
        tr_layout = QHBoxLayout(self.trending_container)
        tr_layout.setContentsMargins(12, 6, 12, 6)
        tr_layout.setSpacing(8)
        self.flame_widget = AnimatedFlameWidget()
        self.lbl_trending = QLabel("Trending")
        self.lbl_trending.setObjectName("NavLabel")
        tr_layout.addWidget(self.flame_widget)
        tr_layout.addWidget(self.lbl_trending)
        tr_layout.addStretch()
        self.trending_container.mousePressEvent = lambda e: self._load_trending()
        sb_layout.addWidget(self.trending_container)

        sb_layout.addStretch()

        # Watch / Track Preview Card (Live Video Canvas)
        self.preview_card = QFrame()
        self.preview_card.setObjectName("PreviewCard")
        pv_layout = QVBoxLayout(self.preview_card)
        pv_layout.setContentsMargins(12, 12, 12, 12)
        pv_layout.setSpacing(8)

        pv_header = QLabel("NOW PREVIEWING")
        pv_header.setObjectName("PreviewHeader")
        pv_layout.addWidget(pv_header)

        # Native QFrame video canvas for VLC
        self.preview_video_frame = QFrame()
        self.preview_video_frame.setObjectName("PreviewVideoFrame")
        self.preview_video_frame.setFixedHeight(130)
        self.preview_video_frame.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
        pv_layout.addWidget(self.preview_video_frame)

        self.preview_title = QLabel("Ready to play music")
        self.preview_title.setObjectName("PreviewTitle")
        self.preview_title.setWordWrap(True)
        pv_layout.addWidget(self.preview_title)

        pv_btn_row = QHBoxLayout()
        pv_btn_row.setSpacing(6)

        self.btn_preview_play = QPushButton("▶ Preview")
        self.btn_preview_play.setObjectName("PrimaryRedBtnSmall")
        self.btn_preview_play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_preview_play.clicked.connect(self._play_or_toggle_preview)
        pv_btn_row.addWidget(self.btn_preview_play)

        self.btn_copy_link = QPushButton("Copy Link")
        self.btn_copy_link.setObjectName("GoldOutlineBtn")
        self.btn_copy_link.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy_link.clicked.connect(self._copy_current_link)
        pv_btn_row.addWidget(self.btn_copy_link)

        pv_layout.addLayout(pv_btn_row)

        sb_layout.addWidget(self.preview_card)
        body_layout.addWidget(self.sidebar)

        # ================= MAIN CONTENT AREA =================
        self.main_area = QFrame()
        self.main_area.setObjectName("MainArea")
        main_layout = QVBoxLayout(self.main_area)
        main_layout.setContentsMargins(26, 20, 26, 16)
        main_layout.setSpacing(14)

        # Search Bar Row
        search_row = QHBoxLayout()
        search_row.setSpacing(10)

        self.search_input = SearchInputLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText("Search songs, artists, or paste a YouTube link... (Press '/' to search)")
        self.search_input.textEdited.connect(self._on_search_text_edited)
        self.search_input.returnPressed.connect(self._trigger_search_from_input)
        self.search_input.arrow_down_pressed.connect(self._focus_suggestions_or_table)
        self.search_input.arrow_up_pressed.connect(self._move_table_up)
        self.search_input.escape_pressed.connect(self._hide_suggestions)
        search_row.addWidget(self.search_input)

        self.btn_search = QPushButton("Search")
        self.btn_search.setObjectName("PrimaryRedBtn")
        self.btn_search.setFixedWidth(100)
        self.btn_search.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_search.clicked.connect(self._trigger_search_from_input)
        search_row.addWidget(self.btn_search)

        main_layout.addLayout(search_row)

        # Section Title + Status
        header_row = QHBoxLayout()
        self.section_title = QLabel("Search Results")
        self.section_title.setObjectName("SectionTitle")
        header_row.addWidget(self.section_title)
        header_row.addStretch()

        self.status_label = QLabel("Use ↑ ↓ arrow keys to select a song & Enter to play")
        self.status_label.setObjectName("StatusLabel")
        header_row.addWidget(self.status_label)
        main_layout.addLayout(header_row)

        # Results Table
        self.table = QTableWidget(0, 5)
        self.table.setObjectName("ResultsTable")
        self.table.setHorizontalHeaderLabels(["#", "Cover", "Title", "Duration", "Actions"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)

        self.table.setColumnWidth(0, 42)
        self.table.setColumnWidth(1, 74)
        self.table.setColumnWidth(3, 85)
        self.table.setColumnWidth(4, 215)

        self.table.cellDoubleClicked.connect(lambda r, c: self._play_row(r))
        self.table.currentCellChanged.connect(self._on_table_row_changed)
        main_layout.addWidget(self.table)

        body_layout.addWidget(self.main_area)
        root_layout.addLayout(body_layout)

        # ================= FLOATING AUTOCOMPLETE DROPDOWN =================
        self.suggestion_list = QListWidget(self.main_area)
        self.suggestion_list.setObjectName("SuggestionPopup")
        self.suggestion_list.hide()
        self.suggestion_list.itemClicked.connect(self._on_suggestion_clicked)
        self.suggestion_list.itemActivated.connect(self._on_suggestion_clicked)

        # ================= BOTTOM PLAYER BAR =================
        self.player_bar = QFrame()
        self.player_bar.setObjectName("PlayerBar")
        self.player_bar.setFixedHeight(88)
        pb_layout = QHBoxLayout(self.player_bar)
        pb_layout.setContentsMargins(20, 10, 20, 10)
        pb_layout.setSpacing(18)

        # Left: Current Track Info
        now_box = QHBoxLayout()
        now_box.setSpacing(12)
        self.bar_thumb = QLabel()
        self.bar_thumb.setObjectName("BarThumb")
        self.bar_thumb.setFixedSize(54, 54)
        self.bar_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        now_box.addWidget(self.bar_thumb)

        meta_col = QVBoxLayout()
        meta_col.setSpacing(2)
        self.bar_title = QLabel("No Track Playing")
        self.bar_title.setObjectName("BarTitle")
        self.bar_title.setMaximumWidth(250)
        self.bar_artist = QLabel("WePlayer Luxury Audio")
        self.bar_artist.setObjectName("BarArtist")
        meta_col.addWidget(self.bar_title)
        meta_col.addWidget(self.bar_artist)
        now_box.addLayout(meta_col)

        self.btn_fav = QPushButton("♡")
        self.btn_fav.setObjectName("IconFlatBtn")
        self.btn_fav.setFixedSize(32, 32)
        self.btn_fav.setToolTip("Save to Library")
        self.btn_fav.clicked.connect(self._toggle_favorite)
        now_box.addWidget(self.btn_fav)
        pb_layout.addLayout(now_box)

        # Center: Controls + Seek Slider
        center_col = QVBoxLayout()
        center_col.setSpacing(6)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(16)
        ctrl_row.addStretch()

        self.btn_shuffle = QPushButton("🔀")
        self.btn_shuffle.setObjectName("IconFlatBtn")
        self.btn_shuffle.clicked.connect(self._toggle_shuffle)
        ctrl_row.addWidget(self.btn_shuffle)

        self.btn_prev = QPushButton("⏮")
        self.btn_prev.setObjectName("IconFlatBtn")
        self.btn_prev.clicked.connect(self._play_prev)
        ctrl_row.addWidget(self.btn_prev)

        self.btn_play_pause = QPushButton("▶")
        self.btn_play_pause.setObjectName("PlayCircleBtn")
        self.btn_play_pause.setFixedSize(40, 40)
        self.btn_play_pause.clicked.connect(self._toggle_play_pause)
        ctrl_row.addWidget(self.btn_play_pause)

        self.btn_next = QPushButton("⏭")
        self.btn_next.setObjectName("IconFlatBtn")
        self.btn_next.clicked.connect(self._play_next)
        ctrl_row.addWidget(self.btn_next)

        self.btn_repeat = QPushButton("🔁")
        self.btn_repeat.setObjectName("IconFlatBtn")
        self.btn_repeat.clicked.connect(self._toggle_repeat)
        ctrl_row.addWidget(self.btn_repeat)

        ctrl_row.addStretch()
        center_col.addLayout(ctrl_row)

        seek_row = QHBoxLayout()
        seek_row.setSpacing(10)
        self.lbl_elapsed = QLabel("00:00")
        self.lbl_elapsed.setObjectName("TimeLabel")
        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setObjectName("SeekSlider")
        self.seek_slider.setRange(0, 1000)
        self.seek_slider.sliderPressed.connect(self._on_seek_start)
        self.seek_slider.sliderReleased.connect(self._on_seek_end)
        self.lbl_total = QLabel("00:00")
        self.lbl_total.setObjectName("TimeLabel")

        seek_row.addWidget(self.lbl_elapsed)
        seek_row.addWidget(self.seek_slider)
        seek_row.addWidget(self.lbl_total)
        center_col.addLayout(seek_row)

        pb_layout.addLayout(center_col, stretch=1)

        # Right: Volume + Signature
        right_box = QHBoxLayout()
        right_box.setSpacing(10)
        vol_icon = QLabel("🔊")
        vol_icon.setStyleSheet("color: #D4AF37; font-size: 14px;")
        right_box.addWidget(vol_icon)

        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setObjectName("VolSlider")
        self.vol_slider.setFixedWidth(100)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(85)
        self.vol_slider.valueChanged.connect(self._on_volume_changed)
        right_box.addWidget(self.vol_slider)

        sig_lbl = QLabel("made by amY")
        sig_lbl.setObjectName("SignatureLabel")
        right_box.addWidget(sig_lbl)

        pb_layout.addLayout(right_box)
        root_layout.addWidget(self.player_bar)

    def _setup_keyboard_navigation(self):
        sc_focus_search = QShortcut(QKeySequence("/"), self)
        sc_focus_search.activated.connect(self._focus_search_box)

        sc_ctrl_f = QShortcut(QKeySequence("Ctrl+F"), self)
        sc_ctrl_f.activated.connect(self._focus_search_box)

        sc_ctrl_k = QShortcut(QKeySequence("Ctrl+K"), self)
        sc_ctrl_k.activated.connect(self._focus_search_box)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress:
            key = event.key()
            focus_w = QApplication.focusWidget()

            if focus_w == self.suggestion_list:
                if key == Qt.Key.Key_Up and self.suggestion_list.currentRow() == 0:
                    self._hide_suggestions()
                    self.search_input.setFocus()
                    return True
                elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    item = self.suggestion_list.currentItem()
                    if item:
                        self._on_suggestion_clicked(item)
                    return True
                elif key == Qt.Key.Key_Escape:
                    self._hide_suggestions()
                    self.search_input.setFocus()
                    return True

            if focus_w != self.search_input:
                if key == Qt.Key.Key_Down:
                    self._move_table_down()
                    return True
                elif key == Qt.Key.Key_Up:
                    self._move_table_up()
                    return True
                elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    row = self.table.currentRow()
                    if row >= 0:
                        self._play_row(row)
                        return True
                elif key == Qt.Key.Key_Space:
                    self._toggle_play_pause()
                    return True
                elif key == Qt.Key.Key_Right:
                    self._seek_relative(5000)
                    return True
                elif key == Qt.Key.Key_Left:
                    self._seek_relative(-5000)
                    return True
                elif key == Qt.Key.Key_Escape:
                    self._hide_suggestions()
                    return True

        return super().eventFilter(obj, event)

    def _focus_search_box(self):
        self.search_input.setFocus()
        self.search_input.selectAll()

    def _focus_suggestions_or_table(self):
        if self.suggestion_list.isVisible() and self.suggestion_list.count() > 0:
            self.suggestion_list.setFocus()
            self.suggestion_list.setCurrentRow(0)
        else:
            self._move_table_down()

    def _move_table_down(self):
        if self.table.rowCount() == 0:
            return
        self.table.setFocus()
        cur = self.table.currentRow()
        nxt = 0 if cur < 0 else min(self.table.rowCount() - 1, cur + 1)
        self.table.selectRow(nxt)
        self.table.setCurrentCell(nxt, 2)

    def _move_table_up(self):
        if self.table.rowCount() == 0:
            return
        self.table.setFocus()
        cur = self.table.currentRow()
        if cur <= 0:
            self.search_input.setFocus()
        else:
            prv = cur - 1
            self.table.selectRow(prv)
            self.table.setCurrentCell(prv, 2)

    def _on_table_row_changed(self, currentRow, currentCol, prevRow, prevCol):
        if 0 <= currentRow < len(self.results):
            track = self.results[currentRow]
            if not self.current_track or currentRow != self.current_index:
                self.preview_title.setText(track["title"])
                self.btn_preview_play.setText("▶ Preview")

    def _play_or_toggle_preview(self):
        row = self.table.currentRow()
        if row >= 0 and row != self.current_index:
            self._play_row(row)
        elif self.current_track:
            self._toggle_play_pause()
        elif self.results:
            self._play_row(0)

    def _on_search_text_edited(self, text):
        if self._suppress_suggest:
            return
        if len(text.strip()) < 2:
            self._hide_suggestions()
            return
        self.suggest_debounce.start(260)

    def _fetch_suggestions(self):
        q = self.search_input.text().strip()
        if len(q) < 2:
            self._hide_suggestions()
            return
        self.sug_worker = SuggestionWorker(q)
        self.sug_worker.suggestions_ready.connect(self._show_suggestions)
        self.sug_worker.start()

    def _show_suggestions(self, query, items):
        if query != self.search_input.text().strip() or not items:
            self._hide_suggestions()
            return
        self.suggestion_list.clear()
        for text in items:
            item = QListWidgetItem(f"  🔍   {text}")
            item.setData(Qt.ItemDataRole.UserRole, text)
            item.setSizeHint(QSize(0, 36))
            self.suggestion_list.addItem(item)

        pos = self.search_input.mapTo(self.main_area, self.search_input.rect().bottomLeft())
        self.suggestion_list.move(pos.x(), pos.y() + 4)
        self.suggestion_list.setFixedWidth(self.search_input.width())
        self.suggestion_list.setFixedHeight(min(len(items) * 36 + 8, 296))
        self.suggestion_list.raise_()
        self.suggestion_list.show()

    def _hide_suggestions(self):
        self.suggestion_list.hide()

    def _on_suggestion_clicked(self, item):
        query = item.data(Qt.ItemDataRole.UserRole)
        self._suppress_suggest = True
        self.search_input.setText(query)
        self._suppress_suggest = False
        self._hide_suggestions()
        self._execute_search(query, is_trending=False)

    def _trigger_search_from_input(self):
        q = self.search_input.text().strip()
        self._hide_suggestions()
        if not q:
            return
        self._execute_search(q, is_trending=False)

    def _load_trending(self):
        self._hide_suggestions()
        self.section_title.setText("Trending Now")
        self._execute_search("", is_trending=True)

    def _execute_search(self, query, is_trending=False):
        self.status_label.setText("Searching...")
        if not is_trending:
            self.section_title.setText(f"Search Results — {query}")
        self.search_worker = SearchWorker(query, is_trending=is_trending)
        self.search_worker.results_ready.connect(self._populate_table)
        self.search_worker.error_occurred.connect(lambda err: self.status_label.setText(f"Error: {err}"))
        self.search_worker.start()

    def _populate_table(self, tracks):
        self.results = tracks
        self.table.setRowCount(0)
        self.status_label.setText(f"{len(tracks)} tracks found (↑ ↓ to navigate, Enter to play)")

        for idx, track in enumerate(tracks):
            self.table.insertRow(idx)
            self.table.setRowHeight(idx, 58)

            num_item = QTableWidgetItem(str(idx + 1))
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            num_item.setForeground(QColor("#8E8E93"))
            self.table.setItem(idx, 0, num_item)

            thumb_lbl = QLabel()
            thumb_lbl.setFixedSize(64, 42)
            thumb_lbl.setStyleSheet("background-color: #1A1A1D; border-radius: 5px; border: 1px solid #2C2C30;")
            thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setCellWidget(idx, 1, thumb_lbl)

            if track.get("thumb"):
                loader = ThumbnailLoader(idx, track["thumb"])
                loader.loaded.connect(self._set_row_thumbnail)
                self._thumb_workers.append(loader)
                loader.start()

            title_item = QTableWidgetItem(f"{track['title']}\n{track['channel']}")
            title_item.setForeground(QColor("#F5F5F7"))
            self.table.setItem(idx, 2, title_item)

            dur_item = QTableWidgetItem(track["duration"])
            dur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            dur_item.setForeground(QColor("#B0B0B5"))
            self.table.setItem(idx, 3, dur_item)

            act_widget = QWidget()
            act_layout = QHBoxLayout(act_widget)
            act_layout.setContentsMargins(4, 6, 4, 6)
            act_layout.setSpacing(6)

            btn_play = QPushButton("▶ Play")
            btn_play.setObjectName("RowPlayBtn")
            btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_play.clicked.connect(lambda checked, r=idx: self._play_row(r))

            btn_mp3 = QPushButton("MP3")
            btn_mp3.setObjectName("RowDlBtn")
            btn_mp3.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_mp3.clicked.connect(lambda checked, r=idx: self._download_row(r, "mp3"))

            btn_mp4 = QPushButton("MP4")
            btn_mp4.setObjectName("RowDlBtn")
            btn_mp4.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_mp4.clicked.connect(lambda checked, r=idx: self._download_row(r, "mp4"))

            act_layout.addWidget(btn_play)
            act_layout.addWidget(btn_mp3)
            act_layout.addWidget(btn_mp4)
            self.table.setCellWidget(idx, 4, act_widget)

        if tracks:
            self.table.selectRow(0)
            self.table.setCurrentCell(0, 2)
            self.table.setFocus()

    def _set_row_thumbnail(self, row, pixmap):
        if row < self.table.rowCount():
            lbl = self.table.cellWidget(row, 1)
            if isinstance(lbl, QLabel):
                scaled = pixmap.scaled(64, 42, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                lbl.setPixmap(scaled)

    def _play_row(self, row):
        if row < 0 or row >= len(self.results):
            return
        self.current_index = row
        track = self.results[row]
        self.current_track = track
        self.table.selectRow(row)

        self.status_label.setText(f"Loading video & audio: {track['title']}...")
        self.bar_title.setText(track["title"])
        self.bar_artist.setText(track["channel"])
        self.preview_title.setText(track["title"])
        self.btn_preview_play.setText("⏳ Loading")

        cell_lbl = self.table.cellWidget(row, 1)
        if isinstance(cell_lbl, QLabel) and cell_lbl.pixmap():
            pix = cell_lbl.pixmap()
            self.bar_thumb.setPixmap(pix.scaled(54, 54, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))

        if track not in self.recent_tracks:
            self.recent_tracks.insert(0, track)

        self.resolver = StreamResolverWorker(track)
        self.resolver.stream_ready.connect(self._start_vlc_playback)
        self.resolver.error_occurred.connect(self._on_stream_error)
        self.resolver.start()

    def _on_stream_error(self, err):
        self.status_label.setText(f"Playback error: {err}")
        self.btn_preview_play.setText("▶ Preview")

    def _start_vlc_playback(self, track, video_url, audio_url):
        if not self.player or not self.vlc_instance:
            self.status_label.setText("VLC Media Player not detected. Please ensure 64-bit VLC is installed.")
            return

        # Bind VLC video output directly inside NOW PREVIEWING frame
        win_id = int(self.preview_video_frame.winId())
        if sys.platform.startswith("linux"):
            self.player.set_xwindow(win_id)
        elif sys.platform == "win32":
            self.player.set_hwnd(win_id)
        elif sys.platform == "darwin":
            self.player.set_nsobject(win_id)

        media = self.vlc_instance.media_new(video_url)
        if audio_url:
            media.add_option(f":input-slave={audio_url}")
        self.player.set_media(media)
        self.player.audio_set_volume(self.vol_slider.value())
        self.player.play()
        self.btn_play_pause.setText("⏸")
        self.btn_preview_play.setText("⏸ Pause")
        self.status_label.setText(f"Now playing: {track['title']}")

    def _toggle_play_pause(self):
        if not self.player:
            return
        if self.player.is_playing():
            self.player.pause()
            self.btn_play_pause.setText("▶")
            self.btn_preview_play.setText("▶ Preview")
        else:
            self.player.play()
            self.btn_play_pause.setText("⏸")
            self.btn_preview_play.setText("⏸ Pause")

    def _play_next(self):
        if not self.results:
            return
        nxt = (self.current_index + 1) % len(self.results)
        self._play_row(nxt)

    def _play_prev(self):
        if not self.results:
            return
        prv = (self.current_index - 1) % len(self.results)
        self._play_row(prv)

    def _toggle_repeat(self):
        self.repeat_mode = not self.repeat_mode
        self.btn_repeat.setStyleSheet("color: #D4AF37;" if self.repeat_mode else "")

    def _toggle_shuffle(self):
        self.shuffle_mode = not self.shuffle_mode
        self.btn_shuffle.setStyleSheet("color: #D4AF37;" if self.shuffle_mode else "")

    def _toggle_favorite(self):
        if not self.current_track:
            return
        if self.current_track in self.library_tracks:
            self.library_tracks.remove(self.current_track)
            self.btn_fav.setText("♡")
        else:
            self.library_tracks.append(self.current_track)
            self.btn_fav.setText("♥")

    def _switch_nav(self, mode):
        self._hide_suggestions()
        if mode == "search":
            self.section_title.setText("Search Results")
            self._focus_search_box()
        elif mode == "library":
            self.section_title.setText("Saved Library")
            self._populate_table(self.library_tracks)
        elif mode == "recent":
            self.section_title.setText("Recently Played")
            self._populate_table(self.recent_tracks)

    def _copy_current_link(self):
        target = self.current_track
        if not target and 0 <= self.table.currentRow() < len(self.results):
            target = self.results[self.table.currentRow()]
        if target:
            QApplication.clipboard().setText(target["url"])
            self.status_label.setText("YouTube link copied to clipboard!")

    def _download_row(self, row, mode):
        if row < 0 or row >= len(self.results):
            return
        track = self.results[row]
        dl_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self.status_label.setText(f"Starting {mode.upper()} download: {track['title']}...")
        worker = DownloadWorker(track["url"], track["title"], mode, dl_dir)
        worker.finished_msg.connect(self.status_label.setText)
        self._dl_workers.append(worker)
        worker.start()

    def _on_volume_changed(self, val):
        if self.player:
            self.player.audio_set_volume(val)

    def _on_seek_start(self):
        self.is_seeking = True

    def _on_seek_end(self):
        self.is_seeking = False
        if self.player and self.player.get_length() > 0:
            ratio = self.seek_slider.value() / 1000.0
            self.player.set_position(ratio)

    def _seek_relative(self, delta_ms):
        if not self.player:
            return
        length = self.player.get_length()
        if length > 0:
            cur = self.player.get_time()
            target = max(0, min(length - 500, cur + delta_ms))
            self.player.set_time(target)

    def _update_playback_ui(self):
        if not self.player:
            return
        state = self.player.get_state()
        if state == vlc.State.Ended:
            if self.repeat_mode and self.current_index >= 0:
                self._play_row(self.current_index)
            else:
                self._play_next()
            return

        length = self.player.get_length()
        cur = self.player.get_time()
        if length > 0 and cur >= 0:
            self.lbl_elapsed.setText(self._ms_to_str(cur))
            self.lbl_total.setText(self._ms_to_str(length))
            if not self.is_seeking:
                pos = int((cur / length) * 1000)
                self.seek_slider.setValue(pos)

    @staticmethod
    def _ms_to_str(ms):
        sec = max(0, int(ms // 1000))
        m, s = divmod(sec, 60)
        return f"{m:02d}:{s:02d}"

    def _apply_luxury_netflix_theme(self):
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #0D0D0F;
                color: #F2F2F5;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 13px;
            }
            #Sidebar {
                background-color: #09090B;
                border-right: 1px solid #221F1A;
            }
            #BrandTitle {
                font-size: 20px;
                font-weight: 800;
                color: #FFFFFF;
                letter-spacing: 0.5px;
            }
            #BrandSub {
                font-size: 9px;
                font-weight: 700;
                color: #D4AF37;
                letter-spacing: 2.2px;
            }
            #NavBtn, #NavBtnActive {
                text-align: left;
                padding: 10px 14px;
                border-radius: 8px;
                font-size: 14px;
                font-weight: 600;
                border: none;
            }
            #NavBtn {
                background-color: transparent;
                color: #A0A0A8;
            }
            #NavBtn:hover {
                background-color: #18181C;
                color: #FFFFFF;
            }
            #NavBtnActive {
                background-color: #1A1415;
                color: #FFFFFF;
                border-left: 3px solid #E50914;
            }
            #NavContainer {
                border-radius: 8px;
                background-color: transparent;
            }
            #NavContainer:hover {
                background-color: #18181C;
            }
            #NavLabel {
                color: #E8D595;
                font-size: 14px;
                font-weight: 700;
            }
            #PreviewCard {
                background-color: #121215;
                border: 1px solid #2C2518;
                border-radius: 12px;
            }
            #PreviewHeader {
                color: #D4AF37;
                font-size: 10px;
                font-weight: 800;
                letter-spacing: 1.5px;
            }
            #PreviewVideoFrame {
                background-color: #000000;
                border: 1px solid #2E2618;
                border-radius: 8px;
            }
            #PreviewTitle {
                color: #EAEAEF;
                font-size: 12px;
                font-weight: 600;
            }
            #PrimaryRedBtnSmall {
                background-color: #E50914;
                color: #FFFFFF;
                border: 1px solid #FF2E38;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 700;
            }
            #PrimaryRedBtnSmall:hover {
                background-color: #F40D19;
            }
            #GoldOutlineBtn {
                background-color: #181510;
                color: #E8C766;
                border: 1px solid #8C6D1F;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 700;
            }
            #GoldOutlineBtn:hover {
                background-color: #262015;
                border-color: #D4AF37;
            }
            #MainArea {
                background-color: #111114;
            }
            #SearchInput {
                background-color: #18181C;
                border: 1px solid #2E2E35;
                border-radius: 10px;
                padding: 10px 16px;
                font-size: 14px;
                color: #FFFFFF;
            }
            #SearchInput:focus {
                border: 1px solid #D4AF37;
                background-color: #1D1D22;
            }
            #PrimaryRedBtn {
                background-color: #E50914;
                color: #FFFFFF;
                border: 1px solid #FF2E38;
                border-radius: 10px;
                padding: 10px 16px;
                font-weight: 700;
                font-size: 14px;
            }
            #PrimaryRedBtn:hover {
                background-color: #F40D19;
            }
            #SuggestionPopup {
                background-color: #17171B;
                border: 1px solid #8C6D1F;
                border-radius: 10px;
                padding: 4px;
                color: #F2F2F5;
                outline: none;
            }
            #SuggestionPopup::item {
                padding: 6px 10px;
                border-radius: 6px;
            }
            #SuggestionPopup::item:selected, #SuggestionPopup::item:hover {
                background-color: #2A1618;
                color: #F5D77F;
            }
            #SectionTitle {
                font-size: 19px;
                font-weight: 800;
                color: #FFFFFF;
            }
            #StatusLabel {
                color: #B8A56A;
                font-size: 12px;
            }
            #ResultsTable {
                background-color: #131317;
                border: 1px solid #222228;
                border-radius: 12px;
                outline: none;
            }
            #ResultsTable::item {
                padding: 6px;
                border-bottom: 1px solid #1C1C21;
            }
            #ResultsTable::item:selected {
                background-color: #261417;
                color: #FFFFFF;
            }
            QHeaderView::section {
                background-color: #16161B;
                color: #D4AF37;
                padding: 10px 8px;
                border: none;
                border-bottom: 1px solid #2A251A;
                font-weight: 700;
                font-size: 12px;
            }
            #RowPlayBtn {
                background-color: #E50914;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 5px 12px;
                font-weight: 700;
                font-size: 12px;
            }
            #RowPlayBtn:hover {
                background-color: #FF1E29;
            }
            #RowDlBtn {
                background-color: #1C1A15;
                color: #E5C567;
                border: 1px solid #5C4918;
                border-radius: 6px;
                padding: 5px 9px;
                font-weight: 700;
                font-size: 11px;
            }
            #RowDlBtn:hover {
                background-color: #2B261B;
                border-color: #D4AF37;
            }
            #PlayerBar {
                background-color: #09090B;
                border-top: 1px solid #2C2518;
            }
            #BarThumb {
                background-color: #18181D;
                border: 1px solid #4A3B16;
                border-radius: 8px;
            }
            #BarTitle {
                color: #FFFFFF;
                font-weight: 700;
                font-size: 13px;
            }
            #BarArtist {
                color: #9E9EA6;
                font-size: 11px;
            }
            #IconFlatBtn {
                background-color: transparent;
                color: #D0D0D8;
                border: none;
                font-size: 16px;
            }
            #IconFlatBtn:hover {
                color: #D4AF37;
            }
            #PlayCircleBtn {
                background-color: #E50914;
                color: #FFFFFF;
                border: 2px solid #D4AF37;
                border-radius: 20px;
                font-size: 16px;
                font-weight: bold;
            }
            #PlayCircleBtn:hover {
                background-color: #FF1A26;
            }
            #TimeLabel {
                color: #9E9EA6;
                font-size: 11px;
            }
            QSlider::groove:horizontal {
                height: 5px;
                background: #25252B;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #E50914, stop:1 #D4AF37);
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #F5D77F;
                border: 1px solid #8C6D1F;
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 6px;
            }
            #SignatureLabel {
                color: #8C7740;
                font-style: italic;
                font-size: 11px;
                padding-left: 8px;
            }
        """)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = WePlayerWindow()
    win.show()
    sys.exit(app.exec())
