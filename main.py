import carla
import pygame
import yaml
import logging

from src.vehicle_manager import VehicleManager
from src.perception import PerceptionModule
from src.planning import ThreatAssessor, ActionPlanner
from src.control import VehicleController
from src.visualization import Dashboard


def game_loop():
    """Main function to run Project Guardian 3.0."""
    pygame.init()
    client = None
    world = None
    original_settings = None

    try:
        # --- Initialization ---------------------------------------------------
        logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

        with open("config/config.yaml", "r") as f:
            config = yaml.safe_load(f)

        # Connect to CARLA
        client = carla.Client(config['simulation']['host'], config['simulation']['port'])
        client.set_timeout(config['simulation']['timeout'])
        world = client.get_world()

        # Apply synchronous mode settings
        original_settings = world.get_settings()
        settings = world.get_settings()
        settings.synchronous_mode = config['simulation']['synchronous_mode']
        settings.fixed_delta_seconds = config['simulation']['fixed_delta_seconds']
        world.apply_settings(settings)

        # Initialize Modules
        dashboard = Dashboard(config['simulation']['window_width'], config['simulation']['window_height'])
        vehicle_manager = VehicleManager(world, config)
        ego_vehicle = vehicle_manager.spawn_vehicle()

        perception = PerceptionModule(ego_vehicle, config)
        threat_assessor = ThreatAssessor(config, ego_vehicle)
        action_planner = ActionPlanner(config)
        controller = VehicleController(ego_vehicle, config)

        ego_vehicle.set_autopilot(True, 6000)
        clock = pygame.time.Clock()

        # --- Main Loop --------------------------------------------------------
        while True:
            if dashboard.handle_events():
                return

            world.tick()
            clock.tick_busy_loop(60)

            # --- 1. PERCEIVE: Gather information from the world ---
            camera_surface = perception.get_camera_surface()
            detected_objects = perception.process_world_objects()
            ego_speed = 3.6 * ego_vehicle.get_velocity().length()

            # --- 2. PLAN: Assess threats and decide on an action ---
            highest_threat = threat_assessor.calculate_threat(detected_objects, ego_speed)
            action, target_speed = action_planner.plan(highest_threat, ego_speed)

            # --- 3. ACT: Execute the planned action ---
            if action == "AUTOPILOT":
                ego_vehicle.set_autopilot(True, 6000)
            else:
                ego_vehicle.set_autopilot(False, 6000)
                # For controlled deceleration, we need a target waypoint
                current_map = world.get_map()
                target_waypoint = current_map.get_waypoint(ego_vehicle.get_location(), project_to_road=True,
                                                           lane_type=carla.LaneType.Driving)
                controller.execute_step(action, target_speed, target_waypoint)

            # --- 4. VISUALIZE: Update the dashboard ---
            dashboard.render(
                camera_surface,
                action_planner.get_debug_data(),
                detected_objects
            )

    except Exception as e:
        logging.error(f"An error occurred: {e}", exc_info=True)

    finally:
        # --- Cleanup ----------------------------------------------------------
        logging.info("Starting cleanup...")
        if original_settings and world:
            world.apply_settings(original_settings)
        if 'perception' in locals():
            perception.destroy_sensors()
        if client and 'vehicle_manager' in locals():
            client.apply_batch([carla.command.DestroyActor(x) for x in vehicle_manager.get_actors()])

        pygame.quit()
        logging.info("Cleanup complete. Simulation exited.")


if __name__ == '__main__':
    game_loop()
