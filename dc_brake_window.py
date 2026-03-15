"""
DC Braking Settings Window for Toshiba VF-AS3 VFD.

Provides read/write access to F250-F253 DC braking parameters:
  F250: DC braking starting frequency (Hz)
  F251: DC braking voltage/current level (% of rated)
  F252: DC braking time at stop (seconds)
  F253: DC braking time at start (seconds)

Note: Writing parameters stores to VFD EEPROM. Avoid frequent writes.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QGroupBox, QLabel, QDoubleSpinBox, QPushButton, QMessageBox,
)

from constants import (
    DC_BRAKE_FREQ_MIN, DC_BRAKE_FREQ_MAX, DC_BRAKE_FREQ_DEFAULT,
    DC_BRAKE_VOLTAGE_MIN, DC_BRAKE_VOLTAGE_MAX, DC_BRAKE_VOLTAGE_DEFAULT,
    DC_BRAKE_TIME_STOP_MIN, DC_BRAKE_TIME_STOP_MAX, DC_BRAKE_TIME_STOP_DEFAULT,
    DC_BRAKE_TIME_START_MIN, DC_BRAKE_TIME_START_MAX, DC_BRAKE_TIME_START_DEFAULT,
)


class DcBrakeWindow(QWidget):
    """Settings window for VFD DC braking parameters (F250-F253)."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._controller = controller
        self._controller.dc_brake_params_read.connect(self._on_params_read)

        self.setWindowTitle("DC Braking Settings — F250-F253")
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Title
        title = QLabel("DC Braking Parameters")
        title.setFont(QFont("", 13, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        note = QLabel(
            "These parameters are stored in VFD EEPROM.\n"
            "Avoid writing frequently to prevent memory wear."
        )
        note.setStyleSheet("color: #888888; font-style: italic;")
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        note.setWordWrap(True)
        layout.addWidget(note)

        # Parameter group
        group = QGroupBox("Parameters")
        grid = QGridLayout(group)
        grid.setSpacing(8)

        # Column headers
        grid.addWidget(QLabel("Parameter"), 0, 0)
        header_val = QLabel("Value")
        header_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(header_val, 0, 1)
        header_reg = QLabel("Register")
        header_reg.setStyleSheet("color: #888888;")
        header_reg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(header_reg, 0, 2)

        # F250: DC braking frequency
        grid.addWidget(QLabel("Starting Frequency:"), 1, 0)
        self._freq_spin = QDoubleSpinBox()
        self._freq_spin.setRange(DC_BRAKE_FREQ_MIN, DC_BRAKE_FREQ_MAX)
        self._freq_spin.setDecimals(1)
        self._freq_spin.setSingleStep(0.1)
        self._freq_spin.setValue(DC_BRAKE_FREQ_DEFAULT)
        self._freq_spin.setSuffix(" Hz")
        grid.addWidget(self._freq_spin, 1, 1)
        f250_label = QLabel("F250")
        f250_label.setStyleSheet("color: #888888;")
        f250_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(f250_label, 1, 2)

        desc = QLabel("Frequency at which DC braking activates during deceleration stop")
        desc.setStyleSheet("color: #666666; font-size: 9pt;")
        desc.setWordWrap(True)
        grid.addWidget(desc, 2, 0, 1, 3)

        # F251: DC braking voltage
        grid.addWidget(QLabel("Braking Voltage:"), 3, 0)
        self._voltage_spin = QDoubleSpinBox()
        self._voltage_spin.setRange(DC_BRAKE_VOLTAGE_MIN, DC_BRAKE_VOLTAGE_MAX)
        self._voltage_spin.setDecimals(1)
        self._voltage_spin.setSingleStep(1.0)
        self._voltage_spin.setValue(DC_BRAKE_VOLTAGE_DEFAULT)
        self._voltage_spin.setSuffix(" %")
        grid.addWidget(self._voltage_spin, 3, 1)
        f251_label = QLabel("F251")
        f251_label.setStyleSheet("color: #888888;")
        f251_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(f251_label, 3, 2)

        desc = QLabel("DC voltage level as percentage of rated motor current")
        desc.setStyleSheet("color: #666666; font-size: 9pt;")
        desc.setWordWrap(True)
        grid.addWidget(desc, 4, 0, 1, 3)

        # F252: DC braking time at stop
        grid.addWidget(QLabel("Brake Time (at stop):"), 5, 0)
        self._time_stop_spin = QDoubleSpinBox()
        self._time_stop_spin.setRange(DC_BRAKE_TIME_STOP_MIN, DC_BRAKE_TIME_STOP_MAX)
        self._time_stop_spin.setDecimals(1)
        self._time_stop_spin.setSingleStep(0.1)
        self._time_stop_spin.setValue(DC_BRAKE_TIME_STOP_DEFAULT)
        self._time_stop_spin.setSuffix(" s")
        grid.addWidget(self._time_stop_spin, 5, 1)
        f252_label = QLabel("F252")
        f252_label.setStyleSheet("color: #888888;")
        f252_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(f252_label, 5, 2)

        desc = QLabel("Duration of DC braking applied at deceleration stop")
        desc.setStyleSheet("color: #666666; font-size: 9pt;")
        desc.setWordWrap(True)
        grid.addWidget(desc, 6, 0, 1, 3)

        # F253: DC braking time at start
        grid.addWidget(QLabel("Brake Time (at start):"), 7, 0)
        self._time_start_spin = QDoubleSpinBox()
        self._time_start_spin.setRange(DC_BRAKE_TIME_START_MIN, DC_BRAKE_TIME_START_MAX)
        self._time_start_spin.setDecimals(1)
        self._time_start_spin.setSingleStep(0.1)
        self._time_start_spin.setValue(DC_BRAKE_TIME_START_DEFAULT)
        self._time_start_spin.setSuffix(" s")
        grid.addWidget(self._time_start_spin, 7, 1)
        f253_label = QLabel("F253")
        f253_label.setStyleSheet("color: #888888;")
        f253_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(f253_label, 7, 2)

        desc = QLabel("Duration of DC braking applied before motor starts (pre-excitation)")
        desc.setStyleSheet("color: #666666; font-size: 9pt;")
        desc.setWordWrap(True)
        grid.addWidget(desc, 8, 0, 1, 3)

        layout.addWidget(group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self._read_btn = QPushButton("Read from VFD")
        self._read_btn.setFixedHeight(36)
        self._read_btn.setStyleSheet(
            "QPushButton { background-color: #3a7ca5; color: white; "
            "font-weight: bold; border-radius: 4px; } "
            "QPushButton:hover { background-color: #4a9cc5; }"
        )
        self._read_btn.clicked.connect(self._on_read)
        btn_layout.addWidget(self._read_btn)

        self._write_btn = QPushButton("Write to VFD")
        self._write_btn.setFixedHeight(36)
        self._write_btn.setStyleSheet(
            "QPushButton { background-color: #2e7d32; color: white; "
            "font-weight: bold; border-radius: 4px; } "
            "QPushButton:hover { background-color: #3da042; }"
        )
        self._write_btn.clicked.connect(self._on_write)
        btn_layout.addWidget(self._write_btn)

        layout.addLayout(btn_layout)

        # Status label
        self._status_label = QLabel("")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setStyleSheet("color: #888888;")
        layout.addWidget(self._status_label)

        layout.addStretch()

    def _on_read(self):
        if not self._controller.is_connected():
            self._status_label.setText("VFD not connected")
            self._status_label.setStyleSheet("color: #cc0000;")
            return
        self._status_label.setText("Reading parameters...")
        self._status_label.setStyleSheet("color: #daa520;")
        self._controller.read_dc_brake_params()

    def _on_params_read(self, params: dict):
        self._freq_spin.setValue(params.get("freq", 0.0))
        self._voltage_spin.setValue(params.get("voltage", 0.0))
        self._time_stop_spin.setValue(params.get("time_stop", 0.0))
        self._time_start_spin.setValue(params.get("time_start", 0.0))
        self._status_label.setText("Parameters read from VFD")
        self._status_label.setStyleSheet("color: #4caf50;")

    def _on_write(self):
        if not self._controller.is_connected():
            self._status_label.setText("VFD not connected")
            self._status_label.setStyleSheet("color: #cc0000;")
            return

        reply = QMessageBox.question(
            self, "Write DC Brake Parameters",
            "Write these values to VFD EEPROM?\n\n"
            f"  Starting Frequency: {self._freq_spin.value():.1f} Hz\n"
            f"  Braking Voltage: {self._voltage_spin.value():.1f} %\n"
            f"  Time at Stop: {self._time_stop_spin.value():.1f} s\n"
            f"  Time at Start: {self._time_start_spin.value():.1f} s",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._controller.write_dc_brake_params(
            freq_hz=self._freq_spin.value(),
            voltage_pct=self._voltage_spin.value(),
            time_stop_s=self._time_stop_spin.value(),
            time_start_s=self._time_start_spin.value(),
        )
        self._status_label.setText("Parameters written to VFD EEPROM")
        self._status_label.setStyleSheet("color: #4caf50;")
