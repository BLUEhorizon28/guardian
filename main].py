import carla
import pygame
import yaml

from src.vehicle_manager import VehicleManager
from src.perception import PerceptionModule
from src.planning import PlanningModule
from src.control import ControlModule
from src.visualization import Dashboard


def main():
    """Main function to run Project Guardian 2.0."""
    # Load configuration
    with open("config/config.yaml", "r") as f:
        config = yaml.safe_load(f)

    pygame.init()
    actor_list = []
    client = None

    try:
        # 1. Connect to CARLA and setup world
        client = carla.Client(config['simulation']['host'], config['simulation']['port'])
        client.set_timeout(config['simulation']['timeout'])
        world = client.get_world()
        original_settings = world.get_settings()

        # Optional: Run in synchronous mode for consistency
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = 0.05
        world.apply_settings(settings)

        # 2. Initialize Modules
        dashboard = Dashboard(config['simulation']['window_width'], config['simulation']['window_height'])
        vehicle_manager = VehicleManager(world, config['vehicle'])
        ego_vehicle = vehicle_manager.spawn_vehicle()
        actor_list.extend(vehicle_manager.get_actors())

        perception = PerceptionModule(ego_vehicle, config['camera'], config['semantic_lidar'])
        actor_list.extend(perception.get_sensors())

        control = ControlModule(ego_vehicle, config['pid_controller'])
        planner = PlanningModule(config['planner'])

        # Start normal driving
        ego_vehicle.set_autopilot(True)

        # 3. Main Simulation Loop
        clock = pygame.time.Clock()
        while True:
            if dashboard.handle_events():
                return

            world.tick()
            clock.tick()

            # Get latest data from sensors
            camera_data = perception.get_camera_data()
            detected_objects = perception.get_detected_objects()

            if camera_data is None:
                continue

            # --- Proactive Safety System Pipeline ---
            # a. Planning: Assess threat and decide on a behavior
            ego_speed = 3.6 * ego_vehicle.get_velocity().length()  # in km/h
            behavior, target_speed = planner.plan(detected_objects, ego_speed)

            # b. Control: Execute the planned behavior
            control_status = "Autopilot"
            if behavior == "EMERGENCY_STOP":
                ego_vehicle.set_autopilot(False, 6000)
                vehicle_control = control.execute_step(target_speed, ego_speed)
                ego_vehicle.apply_control(vehicle_control)
                control_status = "Guardian Override"
            elif planner.get_state() == "IDLE":
                # Ensure autopilot is re-enabled after an event
                ego_vehicle.set_autopilot(True, 6000)

            # c. Visualization
            dashboard.render(
                camera_data,
                control_status,
                planner.get_state(),
                planner.get_debug_data(),
                detected_objects
            )

    finally:
        print("Destroying actors and cleaning up...")
        if 'original_settings' in locals() and 'world' in locals() and world:
            world.apply_settings(original_settings)
        if client and actor_list:
            client.apply_batch([carla.command.DestroyActor(x) for x in actor_list])
        pygame.quit()
        print("Simulation cleaned up.")


if __name__ == '__main__':
    main()