# Project Guardian 2.0: Advanced Proactive Safety System

This is an upgraded version of Project Guardian, designed with a more robust and modular architecture that mirrors real-world autonomous systems. It serves as a practical step towards a full ROS-based implementation.

## Key Architectural Improvements

-   **Modular Design**: Code is logically separated into `perception`, `planning`, and `control` modules.
-   **Configuration Driven**: All system parameters are managed via `config/config.yaml`.
-   **Advanced Perception**: Uses a Semantic LiDAR sensor to simulate the output of a 3D object detection model, providing a list of nearby vehicles and pedestrians.
-   **Proactive Planning**: The planner uses a **Time-to-Collision (TTC)** metric to assess risk and trigger actions *before* a dangerous situation becomes critical.
-   **Smooth Control**: A **PID controller** is used for emergency braking, resulting in a smoother, more controlled stop.

## How to Run

### 1. Prerequisites

-   You have a working CARLA server (0.9.13+).
-   You have Python 3.8+ installed.

### 2. Installation

1.  Create the directory structure as outlined in the documentation.
2.  Place each code file in its respective location.
3.  Install the required Python packages from the `requirements.txt` file.

    ```bash
    pip install -r requirements.txt
    ```

### 3. Execution

The project requires two separate terminals to run concurrently.

* **Terminal 1: Run the Main Simulation**

    This terminal runs the ego vehicle, its sensors, the safety system pipeline, and the visual dashboard.

    ```bash
    python main.py
    ```

    A Pygame window will appear, showing the vehicle's view and the system's status, including detected objects and the current TTC.

* **Terminal 2: Run the Scenario Runner**

    The original `scenario_runner.py` is compatible with this version. Use it to trigger dangerous events to test the system's response.

    ```bash
    python scenario_runner.py
    ```