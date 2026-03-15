"""
QThread HTTP client for the Arduino PMC RPM sensor.

Polls http://<ip>/rpm at a configurable rate and parses the "RPM: <value>"
response format.
"""

import math
import time
import logging
import urllib.request
import urllib.error

from PyQt6.QtCore import QThread, pyqtSignal

from constants import PMC_RECONNECT_DELAY, PMC_SAMPLE_RATE_HZ

log = logging.getLogger(__name__)


class PMCReader(QThread):
    """
    Worker thread that polls RPM from an Arduino PMC via HTTP.

    Signals:
        rpm_updated(float): Emitted with each new RPM reading.
        connected_changed(bool): Emitted on connect/disconnect.
    """

    rpm_updated = pyqtSignal(float)
    connected_changed = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._host: str = ""
        self._running = False
        self._should_connect = False
        self._poll_interval = 1.0 / PMC_SAMPLE_RATE_HZ

    def connect_pmc(self, host: str):
        """Request connection to PMC."""
        self._host = host
        self._should_connect = True

    def disconnect_pmc(self):
        """Request disconnection."""
        self._should_connect = False

    def stop_thread(self):
        self._running = False
        self._should_connect = False

    def run(self):
        self._running = True

        while self._running:
            if self._should_connect and self._host:
                try:
                    self._poll_loop()
                except Exception as e:
                    log.error("PMC connection error: %s", e)
                    self.connected_changed.emit(False)

                if self._running and self._should_connect:
                    time.sleep(PMC_RECONNECT_DELAY)
            else:
                time.sleep(0.1)

    def _poll_loop(self):
        """Poll the PMC /rpm endpoint."""
        url = f"http://{self._host}/rpm"

        # Test connectivity with first request
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                text = resp.read().decode().strip()
                rpm = float(text.split(":")[1].strip())
        except Exception as e:
            log.error("Failed to connect to PMC at %s: %s", url, e)
            self.connected_changed.emit(False)
            return

        self.connected_changed.emit(True)
        log.info("PMC connected at %s", url)
        if not math.isnan(rpm) and not math.isinf(rpm):
            self.rpm_updated.emit(rpm)

        while self._running and self._should_connect:
            t0 = time.monotonic()

            try:
                with urllib.request.urlopen(url, timeout=3) as resp:
                    text = resp.read().decode().strip()
                    rpm = float(text.split(":")[1].strip())
                    if not math.isnan(rpm) and not math.isinf(rpm):
                        self.rpm_updated.emit(rpm)
            except Exception as e:
                log.error("PMC read error: %s", e)
                break

            elapsed = time.monotonic() - t0
            remaining = self._poll_interval - elapsed
            if remaining > 0:
                time.sleep(remaining)

        self.connected_changed.emit(False)
