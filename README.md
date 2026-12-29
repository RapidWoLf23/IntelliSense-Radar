# IntelliSense Radar

A real-time human presence and movement detection system using an **LD2410 mmWave radar sensor**, ESP32 and Python-based visualisation dashboard.

The system detects moving and stationary human presence and displays the detection information through an interactive radar monitoring interface.

## Features

- Real-time human presence and movement detection.
- Moving and stationary target monitoring.
- Distance and detection energy monitoring.
- Interactive radar visualisation.
- Live hardware and simulation modes.
- Event logging with CSV export.
- Audio feedback and visual indicators.

## Project Overview

The system uses an LD2410 mmWave radar sensor connected to an ESP32 to detect human presence and movement.

The ESP32 communicates the sensor data to a Python-based dashboard, where the information is processed and displayed through radar visualisation and monitoring components.

## Hardware Components

- ESP32 Development Board
- LD2410 mmWave Radar Sensor
- Power supply and connecting wires
- Additional components used in the circuit

## Circuit Connections

The LD2410 radar sensor communicates with the ESP32 through UART.

| LD2410 | ESP32 |
|---|---|
| TX | GPIO 16 (RX2) |
| RX | GPIO 17 (TX2) |
| OUT | GPIO 26 |
| GND | GND |
| VCC | 5V |

## Screenshots

### 1. Dashboard Interface

The main dashboard displays radar detection information, monitoring indicators and system status.

![Dashboard Screenshot](docs/images/dashboard.png)

### 2. Circuit Connection Diagram

The circuit diagram illustrates the connections between the ESP32, LD2410 sensor and other hardware components.

![Circuit Diagram](docs/images/circuit-diagram.png)

### 3. Hardware Implementation

Actual hardware implementation of the IntelliSense Radar system.

![Hardware Implementation](docs/images/hardware-setup.jpg)

## Installation and Setup

**1. Clone the repository**

```bash
git clone YOUR_REPOSITORY_URL
cd intellisense_radar
```

**2. Create a virtual environment**

```bash
python -m venv .venv
```

**3. Activate the environment**

Windows:

```bash
.venv\Scripts\activate
```

Linux/macOS:

```bash
source .venv/bin/activate
```

**4. Install dependencies**

```bash
pip install -r requirements.txt
```

**5. Run the application**

```bash
python main.py
```

## Operating Modes

**Simulation Mode:** Allows the dashboard to be tested using simulated radar detection data without connecting the physical hardware.

**Live Hardware Mode:** Receives real-time sensor data from the ESP32 through serial communication.

## Technologies Used

- Python
- PySide6
- NumPy
- PyQtGraph
- ESP32
- LD2410 mmWave Radar Sensor
- Serial Communication (UART)

## Project Purpose

This project demonstrates the integration of embedded hardware, radar-based human presence detection and Python-based real-time data visualisation.

---

**Developed as an embedded systems and hardware-software integration project.**

## License

This project is licensed under the **MIT License**.

You are free to use, copy, modify, merge, publish, distribute, sublicense and/or sell copies of this software, subject to the conditions of the MIT License.

See the [LICENSE](LICENSE) file for the complete license terms.
