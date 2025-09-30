import carla
import time
import math


class PIDController:
    """A simple Proportional-Integral-Derivative controller."""

    def __init__(self, kp, ki, kd, dt):  # CHANGED: Kp, Ki, Kd -> kp, ki, kd
        self.Kp = kp
        self.Ki = ki
        self.Kd = kd
        self.dt = dt
        self._last_error = 0.0
        self._integral = 0.0

    def update(self, error):
        """Calculates PID output."""
        proportional = self.Kp * error
        self._integral += error * self.dt
        integral = self.Ki * self._integral
        derivative = self.Kd * (error - self._last_error) / self.dt

        self._last_error = error

        return proportional + integral + derivative


class VehicleController:
    """
    Manages the vehicle's physical controls using PID controllers.
    """

    def __init__(self, vehicle, config):
        self.vehicle = vehicle
        dt = config['simulation']['fixed_delta_seconds']
        self.pid_longitudinal = PIDController(dt=dt, **config['pid_longitudinal'])
        self.pid_lateral = PIDController(dt=dt, **config['pid_lateral'])
        self.waypoint_buffer = -1  # Using collections.deque is not supported

    def execute_step(self, action, target_speed_kmh, target_waypoint=None):
        """
        Applies control to the vehicle based on the planner's action.
        """
        current_speed_kmh = 3.6 * self.vehicle.get_velocity().length()

        # Get target speed from action
        if action == "EMERGENCY_BRAKE":
            control = carla.VehicleControl(brake=1.0, throttle=0.0, steer=0.0)
            self.vehicle.apply_control(control)
            return

        # Longitudinal Control
        speed_error = target_speed_kmh - current_speed_kmh
        accel = self.pid_longitudinal.update(speed_error)

        throttle = max(0.0, min(1.0, accel))
        brake = max(0.0, min(1.0, -accel))

        # Lateral Control (Steering)
        steer = 0.0
        if target_waypoint:
            steer_error = self._calculate_steer_error(target_waypoint)
            steer = self.pid_lateral.update(steer_error)
            steer = max(-1.0, min(1.0, steer))

        # Apply control
        control = carla.VehicleControl(throttle=throttle, brake=brake, steer=steer)
        self.vehicle.apply_control(control)

    def _calculate_steer_error(self, waypoint):
        """Calculates the steering error towards a waypoint."""
        vehicle_transform = self.vehicle.get_transform()
        v_loc = vehicle_transform.location
        v_fwd = vehicle_transform.get_forward_vector()

        w_loc = waypoint.transform.location
        vec_to_waypoint = w_loc - v_loc

        # Angle between forward vector and vector to waypoint
        angle = math.atan2(v_fwd.y, v_fwd.x) - math.atan2(vec_to_waypoint.y, vec_to_waypoint.x)
        if angle > math.pi: angle -= 2 * math.pi
        if angle < -math.pi: angle += 2 * math.pi

        return -angle

