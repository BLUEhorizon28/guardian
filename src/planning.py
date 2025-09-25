import time


class PlanningModule:
    def __init__(self, config):
        self.config = config
        self.state = "IDLE"  # States: IDLE, BRAKING, COOLDOWN
        self.cooldown_end_time = 0
        self.last_ttc = float('inf')

    def plan(self, detected_objects, ego_speed):
        """
        Plans the vehicle's behavior based on perceived objects.
        Returns a tuple: (behavior_command, target_speed).
        """
        current_time = time.time()

        # Calculate the minimum TTC to any object directly in front
        min_ttc = float('inf')
        closest_object = None
        for obj in detected_objects:
            # Simple check for "in front"
            if abs(obj["location"].y) < 2.0:  # Object is within 2m laterally
                # Simplified TTC: distance / ego_speed (assumes object is stationary)
                # A real system would use relative velocity.
                speed_mps = ego_speed / 3.6
                if speed_mps > 0.5:
                    ttc = obj["distance"] / speed_mps
                    if ttc < min_ttc:
                        min_ttc = ttc
                        closest_object = obj

        self.last_ttc = min_ttc

        # --- State Machine ---
        if self.state == "IDLE":
            if min_ttc < self.config['activation_ttc']:
                print(f"PLANNER: TTC alert! TTC is {min_ttc:.2f}s. Engaging emergency brake.")
                self.state = "BRAKING"
                return "EMERGENCY_STOP", 0.0

        elif self.state == "BRAKING":
            if ego_speed < self.config['stopped_speed_threshold']:
                print("PLANNER: Vehicle stopped. Entering cooldown.")
                self.state = "COOLDOWN"
                self.cooldown_end_time = current_time + self.config['cooldown_period']
            else:
                return "EMERGENCY_STOP", 0.0

        elif self.state == "COOLDOWN":
            if current_time > self.cooldown_end_time:
                print("PLANNER: Cooldown finished. Returning to IDLE.")
                self.state = "IDLE"

        return "LANE_KEEP", None  # Default behavior

    def get_state(self):
        return self.state

    def get_debug_data(self):
        return {"TTC": self.last_ttc}