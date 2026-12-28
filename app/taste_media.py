"""Read a frame and audio levels from local media. Cache only in memory."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

from PySide6.QtCore import QObject, QTimer, Qt, QUrl
from PySide6.QtMultimedia import QMediaPlayer, QVideoSink

_FFMPEG = Path(__file__).resolve().parents[1] / 'tools' / 'ffmpeg.exe'
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='taste-preview')


def _waveform(path):
    args = ['-nostdin', '-v', 'error', '-protocol_whitelist', 'file,pipe', '-threads', '1']
    args += ['-i', str(path), '-vn', '-t', '3600', '-ac', '1', '-ar', '2000', '-f', 'u8']
    try:
        data = subprocess.check_output([str(_FFMPEG), *args, 'pipe:1'], timeout=12,
                                       creationflags=subprocess.CREATE_NO_WINDOW, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    table = bytes(abs(i-128) for i in range(256))
    return [sum(data[i:i+160].translate(table))/160 for i in range(0, len(data), 160)]


class Poster(QObject):
    """Decode one local frame without an audio output or a JPEG encoder."""
    def __init__(self, parent, key, path):
        super().__init__(parent)
        self.key = key
        self.player = QMediaPlayer(self)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self.capture)
        self.player.mediaStatusChanged.connect(self.status)
        self.player.errorOccurred.connect(self.failed)
        self.deadline = QTimer(self)
        self.deadline.setSingleShot(True)
        self.deadline.timeout.connect(self.failed)
        self.deadline.start(5000)
        self.player.setSource(QUrl.fromLocalFile(str(path)))

    def status(self, state):
        if state == QMediaPlayer.LoadedMedia and self.deadline.isActive():
            if not self.player.hasVideo():
                self.failed()
                return
            if self.player.duration() > 1500:
                self.player.setPosition(1000)
            self.player.play()

    def capture(self, frame):
        if self.deadline.isActive() and frame.isValid():
            image = frame.toImage()
            if not image.isNull():
                self.finish(image.scaled(960, 960, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def failed(self, *_):
        self.finish(None)

    def finish(self, image):
        if self.key is None:
            return
        key, self.key = self.key, None
        self.deadline.stop()
        self.parent().store(key, image)
        self.deleteLater()


class Previews(QObject):
    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.current = None
        self.cache = {}
        self.pending = {}
        self.queue = {}
        self.poster = None
        self.next_frame = QTimer(self)
        self.next_frame.setSingleShot(True)
        self.next_frame.timeout.connect(self.start_frame)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)

    def request(self, key, path):
        if key in self.cache or key in self.pending or key in self.queue or not path.is_file():
            return
        if key[-1]:
            self.pending[key] = _pool.submit(_waveform, path)
            self.timer.start(90)
        elif not self.poster or key != self.poster.key:
            self.queue[key] = path
            if not self.poster:
                self.next_frame.start(0)

    def start_frame(self):
        if self.poster or not self.queue:
            return
        key = next((item for item in self.queue if item[:2] == self.current), next(iter(self.queue)))
        self.poster = Poster(self, key, self.queue.pop(key))
        self.poster.destroyed.connect(self.advance)

    def advance(self):
        self.poster = None
        if self.queue:
            self.next_frame.start(0)

    def select(self):
        d = self.desk
        self.current = (d.d, d.v)
        self.queue = {key:path for key, path in self.queue.items() if key[0] == d.d}
        d.seek.levels = self.cache.get((*self.current, True))
        d.seek.update()
        for key, job in list(self.pending.items()):
            if key[:2] != self.current and (key[-1] or key[0] != d.d) and job.cancel():
                del self.pending[key]
        if d.i >= 0:
            for sound in (False, True):
                key = (*self.current, sound)
                if not self.cache.get(key):
                    self.cache.pop(key, None)
                self.request(key, d.file(d.i))

    def image(self, row):
        d = self.desk
        if not 0 <= row < len(d.items):
            return None
        key = (d.d, d.items[row]['v'], False)
        if key not in self.cache and key not in self.pending:
            self.request(key, d.file(row))
        return self.cache.get(key)

    def check(self):
        for key, job in list(self.pending.items()):
            if not job.done():
                continue
            del self.pending[key]
            if job.cancelled():
                continue
            self.store(key, job.result())
        if not self.pending:
            self.timer.stop()

    def store(self, key, result):
        desk = self.desk
        self.cache[key] = result
        if key[-1] and key[:2] == self.current:
            desk.seek.levels = result
            desk.seek.update()
        while len(self.cache) > 32:
            old = next(item for item in self.cache if item[:2] != self.current)
            del self.cache[old]
        desk.news.viewport().update()
        desk.video.update()
