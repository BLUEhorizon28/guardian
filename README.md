Project Guardian 3.0: Proactive Safety System for Autonomous Driving
Project Guardian 3.0 is a complete overhaul of the original system, architected for real-world readiness. It moves beyond simple reactive behaviors to a sophisticated, multi-stage pipeline that can perceive, plan, and act with greater intelligence and precision. This version serves as a robust framework for developing and testing advanced driver-assistance systems (ADAS) and autonomous driving strategies.

Core Architectural Pillars
Modular Perceive -> Plan -> Act Pipeline: The main loop is structured around the classic robotics model, ensuring a clear and scalable flow of data and commands.

Stateful Perception: The system no longer just detects objects; it tracks them over time, allowing for velocity estimation and a more dynamic understanding of the environment.

Advanced Threat Assessment: A dedicated ThreatAssessor module calculates a nuanced threat score for each object based on multiple factors, including Time-to-Collision (TTC), proximity, relative velocity, and behavioral anomalies (e.g., running a red light).

State-Machine Action Planner: The ActionPlanner uses a robust state machine (DRIVING, MONITORING, BRAKING, etc.) to select from a range of actions, moving beyond a simple "brake-only" response.

Dual PID Control: The VehicleController now uses separate, fine-tuned PID controllers for longitudinal (throttle/brake) and lateral (steering) control, enabling smoother, more precise vehicle maneuvers.

Configuration-Driven Design: All key parameters, from sensor settings to threat assessment weights and PID gains, are managed in a single, comprehensive config.yaml file.

How to Run
1. Prerequisites
A working CARLA server (0.9.13 or newer is recommended).

Python 3.8+.

2. Installation
Clone or download the project and arrange the files according to the documented structure.

Install the required Python packages:

pip install -r requirements.txt

3. Execution
The project requires two terminals to be run concurrently for interactive testing.

Terminal 1: Run the Main Guardian System
This terminal runs the ego vehicle, its sensors, the safety system pipeline, and the visual dashboard.

python main.py

A Pygame window will appear, showing the vehicle's camera view and an enhanced dashboard displaying the system's state, threat scores, and information about tracked objects.

Terminal 2: Run the Scenario Runner
Use this terminal to trigger dangerous events and test the system's response in real-time.

python scenario_runner.py

You will be presented with a menu of challenging scenarios to choose from, including:

Jaywalking Pedestrians

Sudden Braking Vehicles

Aggressive Lane Cut-ins

Red Light Violations

This updated framework provides a powerful platform for experimenting with and developing the next generation of vehicle safety systems.