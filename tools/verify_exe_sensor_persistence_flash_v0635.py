"""Frozen v0.6.35 rerun of the Sensor Readout persistence Flash protocol."""
from pathlib import Path

import verify_exe_sensor_persistence_flash as trial


trial.EXE_SHA256 = "9f99360b1b7a21172361b3af4ae5f7ebfad1e7f7fc4c71df94371f3cf0cffda7"
trial.DEFAULT_OUT = Path(__file__).resolve().parents[1] / "build/f01-v0635-sensor-persistence-flash"


if __name__ == "__main__":
    trial.main()
