import carla
import time


class PIDController:
    def __init__(self, Kp, Ki, Kd):
        self.Kp = Kp
        self.Ki = Ki
        self.Kd = Kd
        self.last_error = 0
        self.integral = 0
        self.last_time = time.time()

    def update(self, error):
        current_time = time.time()
        delta_time = current_time - self.last_time
        if delta_time == 0:
            return 0  # Avoid division by zero

        self.integral += error * delta_time
        derivative = (error - self.last_error) / delta_time

        output = self.Kp * error + self.Ki * self.integral + self.Kd * derivative

        self.last_error = error
        self.last_time = current_time
        return output


class ControlModule:
    def __init__(self, vehicle, pid_config):
        self.vehicle = vehicle
        self.pid_longitudinal = PIDController(
            pid_config['kp'], pid_config['ki'], pid_config['kd']
        )
        self.target_speed = pid_config['target_speed']

    def execute_step(self, target_speed, current_speed):
        """
        Calculate the control commands to reach the target speed.
        """
        speed_error = current_speed - target_speed

        # The PID output will be a value that we map to throttle/brake
        # A positive error means we are too fast -> we need to brake.
        control_signal = self.pid_longitudinal.update(speed_error)

        # Clamp the output and apply as brake
        brake = max(0.0, min(1.0, control_signal))

        return carla.VehicleControl(throttle=0.0, brake=brake, steer=0.0)