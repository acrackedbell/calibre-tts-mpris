import os
import sys
import threading
import time
import inspect
from calibre.customize import InterfaceActionBase
from qt.core import QApplication, QObject, pyqtClassInfo, pyqtProperty, pyqtSignal, pyqtSlot
from qt.dbus import QDBusAbstractAdaptor, QDBusConnection


@pyqtClassInfo("D-Bus Interface", "org.mpris.MediaPlayer2")
class MprisRootAdaptor(QDBusAbstractAdaptor):
    def __init__(self, parent):
        super().__init__(parent)

    @pyqtProperty(bool)
    def CanQuit(self):
        return False

    @pyqtProperty(bool)
    def CanRaise(self):
        return True

    @pyqtProperty(bool)
    def HasTrackList(self):
        return False

    @pyqtProperty(str)
    def Identity(self):
        return "Calibre E-book Viewer"

    @pyqtProperty("QStringList")
    def SupportedUriSchemes(self):
        return []

    @pyqtProperty("QStringList")
    def SupportedMimeTypes(self):
        return []

    @pyqtSlot()
    def Raise(self):
        from calibre.gui2.viewer.ui import get_boss
        boss = get_boss()
        if boss:
            boss.raise_()
            boss.activateWindow()

    @pyqtSlot()
    def Quit(self):
        pass

@pyqtClassInfo("D-Bus Interface", "org.mpris.MediaPlayer2.Player")
class MprisPlayerAdaptor(QDBusAbstractAdaptor):
    def __init__(self, parent):
        super().__init__(parent)
        self._paused = False

    @pyqtProperty(str)
    def PlaybackStatus(self):
        # Always report "Playing" so playerctl and KDE Connect never refuse commands
        return "Playing"

    @pyqtProperty(float)
    def Rate(self):
        return 1.0

    @pyqtProperty(float)
    def MinimumRate(self):
        return 1.0

    @pyqtProperty(float)
    def MaximumRate(self):
        return 1.0

    @pyqtProperty(float)
    def Volume(self):
        return 1.0

    @pyqtProperty("qlonglong")
    def Position(self):
        return 0

    @pyqtProperty(bool)
    def CanGoNext(self):
        return True

    @pyqtProperty(bool)
    def CanGoPrevious(self):
        return True

    @pyqtProperty(bool)
    def CanPlay(self):
        return True

    @pyqtProperty(bool)
    def CanPause(self):
        return True

    @pyqtProperty(bool)
    def CanSeek(self):
        return False

    @pyqtProperty(bool)
    def CanControl(self):
        return True

    def _get_tts(self):
        from calibre.gui2.viewer.ui import get_boss
        boss = get_boss()
        if not boss or not hasattr(boss, "web_view"):
            print("MPRIS: viewer web_view not ready", flush=True)
            return None, None
        return boss, getattr(boss.web_view, "tts", None)

    def _do_pause(self):
        boss, tts = self._get_tts()
        if not tts:
            return
        try:
            tts.pause({})
            self._paused = True
            print("MPRIS: Paused TTS", flush=True)
        except Exception as e:
            print("MPRIS: pause failed:", e, flush=True)

    def _do_play(self):
        boss, tts = self._get_tts()
        if not tts:
            return
        try:
            if self._paused:
                tts.resume({})
                self._paused = False
                print("MPRIS: Resumed TTS", flush=True)
            else:
                # Start Read Aloud if it hasn't been started yet
                boss.web_view.generic_action("start-read-aloud")
                self._paused = False
                print("MPRIS: Started Read Aloud", flush=True)
        except Exception as e:
            print("MPRIS: play/resume failed:", e, flush=True)

    @pyqtSlot()
    def PlayPause(self):
        print("MPRIS: PlayPause called!", flush=True)
        if self._paused:
            self._do_play()
        else:
            self._do_pause()

    @pyqtSlot()
    def Play(self):
        print("MPRIS: Play called!", flush=True)
        self._do_play()

    @pyqtSlot()
    def Pause(self):
        print("MPRIS: Pause called!", flush=True)
        self._do_pause()

    @pyqtSlot()
    def Stop(self):
        print("MPRIS: Stop called!", flush=True)
        boss, tts = self._get_tts()
        if tts:
            tts.stop({})
            self._paused = False

    @pyqtSlot()
    def Next(self):
        pass

    @pyqtSlot()
    def Previous(self):
        pass


class MprisService(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.root_adaptor = MprisRootAdaptor(self)
        self.player_adaptor = MprisPlayerAdaptor(self)

        bus = QDBusConnection.sessionBus()
        service_name = f"org.mpris.MediaPlayer2.calibre.instance{os.getpid()}"
        if not bus.registerService(service_name):
            print("MPRIS: Failed to register D-Bus service:", bus.lastError().message())
        if not bus.registerObject("/org/mpris/MediaPlayer2", self):
            print("MPRIS: Failed to register D-Bus object:", bus.lastError().message())


class _MainThreadDispatcher(QObject):
    trigger = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.trigger.connect(self._on_trigger)

    @pyqtSlot()
    def _on_trigger(self):
        app = QApplication.instance()
        app._tts_mpris_service = MprisService(app)
        print("MPRIS: Registered Calibre E-book Viewer on D-Bus!")
        self.deleteLater()


class TTSMprisPlugin(InterfaceActionBase):
    name = "TTS MPRIS2 Media Control"
    description = "Exposes Calibre E-book Viewer Read Aloud over MPRIS2 D-Bus"
    supported_platforms = ["linux"]
    author = "George Bell"
    version = (1, 1, 0)
    minimum_calibre_version = (6, 0, 0)

    def initialize(self):
        if "calibre-customize" in sys.argv[0]:
            return

        def _wait_for_viewer():
            for _ in range(20):
                time.sleep(0.5)
                app = QApplication.instance()
                if app is not None:
                    from calibre.gui2.viewer.ui import get_boss
                    boss = get_boss()
                    if boss is not None:
                        self._dispatcher = _MainThreadDispatcher()
                        self._dispatcher.moveToThread(app.thread())
                        self._dispatcher.trigger.emit()
                        return

        threading.Thread(target=_wait_for_viewer, daemon=True).start()
