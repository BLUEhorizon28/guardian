import time
import math
import carla


class ThreatAssessor:
    """Calculates a threat score for each detected object."""

    def __init__(self, config, ego_vehicle):
        self.config = config['planner']
        self.weights = self.config['threat_weights']
        self.ego_vehicle = ego_vehicle

    def calculate_threat(self, objects, ego_speed_kmh):
        """
        Assesses all objects and returns the one with the highest threat score.
        """
        highest_threat = {"score": 0.0, "object": None, "reason": "N/A"}
        ego_velocity = self.ego_vehicle.get_velocity()
        ego_speed_mps = ego_velocity.length()

        for obj in objects:
            # Basic filter: only consider objects somewhat in front
            ego_fwd = self.ego_vehicle.get_transform().get_forward_vector()
            obj_vec = obj['location']
            if ego_fwd.dot(obj_vec) < 0:  # Object is behind
                continue

            score = 0.0
            reasons = []

            # 1. Proximity Score
            proximity_score = max(0, 1 - (obj['distance'] / self.config['safe_distance']))
            if proximity_score > 0:
                score += proximity_score * self.weights['proximity']
                reasons.append(f"Prox({proximity_score:.2f})")

            # 2. TTC (Time to Collision) Score
            if ego_speed_kmh > self.config['min_ttc_calc_speed']:
                relative_velocity = ego_velocity - obj['velocity']
                closing_speed = relative_velocity.dot(obj['location'].make_unit_vector())
                if closing_speed > 0.1:
                    ttc = obj['distance'] / closing_speed
                    if ttc < 5.0:  # Only consider TTC under 5s
                        ttc_score = max(0, 1 - (ttc / 5.0))
                        score += ttc_score * self.weights['ttc']
                        reasons.append(f"TTC({ttc:.2f}s)")

            # 3. Red Light Anomaly Score
            if obj['is_red_light_running']:
                score += self.weights['red_light']
                reasons.append("RedLight")

            if score > highest_threat['score']:
                highest_threat = {
                    "score": score,
                    "object": obj,
                    "reason": ", ".join(reasons)
                }

        return highest_threat


class ActionPlanner:
    """
    A state machine that decides the vehicle's actions based on threat level.
    """

    def __init__(self, config):
        self.config = config['planner']
        self.state = "DRIVING"  # DRIVING, MONITORING, SLOWING_DOWN, BRAKING, STOPPED
        self.cooldown_end_time = 0
        self.current_threat = None

    def plan(self, threat, ego_speed_kmh):
        """
        Determines the appropriate action and target speed.
        Returns: (action, target_speed)
        """
        self.current_threat = threat
        current_time = time.time()

        # --- State Transitions ---
        if self.state in ["DRIVING", "MONITORING", "SLOWING_DOWN"]:
            if threat['score'] >= self.config['brake_threat_threshold']:
                self.state = "BRAKING"
            elif threat['score'] >= self.config['slow_down_threat_threshold']:
                self.state = "SLOWING_DOWN"
            elif threat['score'] >= self.config['monitor_threat_threshold']:
                self.state = "MONITORING"
            else:
                self.state = "DRIVING"

        elif self.state == "BRAKING":
            if ego_speed_kmh < self.config['stopped_speed_threshold']:
                self.state = "STOPPED"
                self.cooldown_end_time = current_time + self.config['cooldown_period']

        elif self.state == "STOPPED":
            if current_time > self.cooldown_end_time:
                self.state = "DRIVING"

        # --- Action Execution ---
        if self.state == "DRIVING":
            return "AUTOPILOT", None  # Let autopilot handle it
        elif self.state == "MONITORING":
            return "AUTOPILOT", None  # Autopilot still in control, but system is aware
        elif self.state == "SLOWING_DOWN":
            # Target a speed reduction
            return "CONTROLLED_DECEL", ego_speed_kmh * 0.7
        elif self.state in ["BRAKING", "STOPPED"]:
            return "EMERGENCY_BRAKE", 0.0

        return "AUTOPILOT", None  # Default fallback

    def get_debug_data(self):
        return {
            "State": self.state,
            "Threat Score": self.current_threat['score'] if self.current_threat else 0.0,
            "Threat ID": self.current_threat['object']['id'] if self.current_threat and self.current_threat[
                'object'] else "N/A",
            "Reason": self.current_threat['reason'] if self.current_threat else "N/A"
        }
