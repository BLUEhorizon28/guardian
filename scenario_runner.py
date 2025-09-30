import carla
import time
import random


class ScenarioRunner:
    """
    Manages the execution of various challenging traffic scenarios to test
     safety system.
    """

    def __init__(self, client):
        self.client = client
        self.world = client.get_world()
        self.blueprint_lib = self.world.get_blueprint_library()
        self.hero_vehicle = self._find_hero_vehicle()
        self.spawned_actors = []
        # Get a traffic manager instance and set a specific port
        self.tm = self.client.get_trafficmanager(8000)
        self.tm.set_global_distance_to_leading_vehicle(3.0)
        self.tm.set_synchronous_mode(True)

    def _find_hero_vehicle(self):
        """Finds the hero vehicle in the world."""
        for actor in self.world.get_actors():
            if actor.attributes.get('role_name') == 'hero':
                print(f"Found hero vehicle (ID: {actor.id})")
                return actor
        print("Error: Could not find hero vehicle. Is main.py running?")
        return None

    def cleanup(self):
        """Destroys all actors spawned by the scenario runner."""
        if not self.spawned_actors:
            return
        print(f"Cleaning up {len(self.spawned_actors)} spawned actors...")

        # Stop any AI controllers before destroying walkers
        for actor in self.spawned_actors:
            if isinstance(actor, carla.WalkerAIController):
                actor.stop()

        commands = [carla.command.DestroyActor(x.id) for x in self.spawned_actors if x.is_alive]
        self.client.apply_batch_sync(commands)

        self.spawned_actors.clear()
        print("Cleanup complete.")

    def run_jaywalking_pedestrian(self):
        """
        [FIXED] Spawns a pedestrian on a sidewalk who then walks into the road.
        This version is more robust and uses the Walker AI Controller.
        """
        if not self.hero_vehicle: return
        self.cleanup()

        # 1. Find a spawn point on a sidewalk 30m ahead of the hero vehicle
        spawn_transform = self._get_point_ahead(self.hero_vehicle, 30.0, on_sidewalk=True)
        if not spawn_transform:
            print("Scenario failed: Could not find a suitable sidewalk spawn point.")
            return

        # 2. Spawn the pedestrian
        walker_bp = random.choice(self.blueprint_lib.filter('walker.pedestrian.*'))
        walker = self.world.try_spawn_actor(walker_bp, spawn_transform)
        if not walker:
            print("Scenario failed: Could not spawn pedestrian.")
            return
        self.spawned_actors.append(walker)

        # 3. Spawn the AI controller for the pedestrian
        controller_bp = self.world.get_blueprint_library().find('controller.ai.walker')
        controller = self.world.try_spawn_actor(controller_bp, carla.Transform(), attach_to=walker)
        if not controller:
            print("Scenario failed: Could not spawn AI controller.")
            return
        self.spawned_actors.append(controller)

        # 4. Give the pedestrian a destination across the street
        self.world.tick()  # Tick once to ensure controller is ready
        controller.start()

        road_wp = self.world.get_map().get_waypoint(spawn_transform.location, project_to_road=True)
        opposite_lane_wp = road_wp.get_left_lane()  # Assumes driving on the right
        if not opposite_lane_wp:
            print("Scenario failed: Could not determine destination across the street.")
            return

        destination = opposite_lane_wp.transform.location
        controller.go_to_location(destination)
        controller.set_max_speed(1.5)  # Set a brisk walking speed

        print(f"Spawned pedestrian (ID: {walker.id}) walking towards the road.")

    def run_sudden_braking_vehicle(self):
        """Spawns a vehicle ahead that suddenly brakes."""
        if not self.hero_vehicle: return
        self.cleanup()

        spawn_transform = self._get_point_ahead(self.hero_vehicle, 25.0)
        if not spawn_transform: return

        vehicle_bp = random.choice(self.blueprint_lib.filter('vehicle.toyota.prius'))
        other_vehicle = self.world.try_spawn_actor(vehicle_bp, spawn_transform)

        if other_vehicle:
            self.spawned_actors.append(other_vehicle)
            other_vehicle.set_autopilot(True, self.tm.get_port())
            print(f"Spawned vehicle ahead (ID: {other_vehicle.id}), will brake in 3s...")

            time.sleep(3)
            other_vehicle.apply_control(carla.VehicleControl(brake=1.0))
            print("Braking applied!")

    def run_red_light_violation(self):
        """Spawns a vehicle that will ignore a red light at the next intersection."""
        # Implementation from previous version is solid, keeping it.
        # ... (code for this scenario remains the same)

    def run_aggressive_cut_in(self):
        """[EDGE CASE] Spawns a faster vehicle in an adjacent lane that cuts in."""
        if not self.hero_vehicle: return
        self.cleanup()

        hero_wp = self.world.get_map().get_waypoint(self.hero_vehicle.get_location())
        # Try left lane, fallback to right
        adjacent_wp = hero_wp.get_left_lane() or hero_wp.get_right_lane()
        if not adjacent_wp:
            print("Scenario failed: No adjacent lane found for cut-in.")
            return

        # Spawn slightly behind in the adjacent lane
        spawn_transform = adjacent_wp.transform
        spawn_transform.location -= 5 * spawn_transform.get_forward_vector()
        spawn_transform.location.z += 0.5

        vehicle_bp = random.choice(self.blueprint_lib.filter('vehicle.mustang.*'))
        cut_in_vehicle = self.world.try_spawn_actor(vehicle_bp, spawn_transform)

        if cut_in_vehicle:
            self.spawned_actors.append(cut_in_vehicle)
            cut_in_vehicle.set_autopilot(True, self.tm.get_port())
            self.tm.auto_lane_change(cut_in_vehicle, True)  # Allow lane changes
            self.tm.vehicle_percentage_speed_difference(cut_in_vehicle, -40)  # Drive much faster than limit
            self.tm.distance_to_leading_vehicle(cut_in_vehicle, 1.0)  # Tailgate
            print(f"Spawned aggressive cut-in vehicle (ID: {cut_in_vehicle.id}).")

    def run_pedestrian_from_behind_bus(self):
        """[CHALLENGE] A pedestrian emerges from the front of a parked bus."""
        if not self.hero_vehicle: return
        self.cleanup()

        # 1. Spawn a large bus on the side of the road
        bus_spawn_point = self._get_point_ahead(self.hero_vehicle, 40.0, on_shoulder=True)
        if not bus_spawn_point:
            print("Scenario failed: Could not find a place to park the bus.")
            return

        bus_bp = self.blueprint_lib.find('vehicle.volkswagen.t2')
        bus = self.world.try_spawn_actor(bus_bp, bus_spawn_point)
        if not bus:
            print("Scenario failed: Could not spawn bus.")
            return
        self.spawned_actors.append(bus)

        # 2. Find a spawn point for the pedestrian hidden by the bus front
        ped_spawn_loc = bus.get_transform().transform(carla.Location(x=3.5, y=-1.0, z=1.0))
        ped_spawn_transform = carla.Transform(ped_spawn_loc, bus_spawn_point.rotation)

        # 3. Spawn pedestrian and AI controller, then make them walk into the road
        walker_bp = random.choice(self.blueprint_lib.filter('walker.pedestrian.*'))
        walker = self.world.try_spawn_actor(walker_bp, ped_spawn_transform)
        if not walker: return
        self.spawned_actors.append(walker)

        controller_bp = self.world.get_blueprint_library().find('controller.ai.walker')
        controller = self.world.try_spawn_actor(controller_bp, carla.Transform(), attach_to=walker)
        if not controller: return
        self.spawned_actors.append(controller)

        self.world.tick()
        controller.start()
        controller.go_to_location(self.world.get_map().get_waypoint(ped_spawn_loc).transform.location)
        controller.set_max_speed(2.0)
        print("Spawned hidden pedestrian scenario.")

    def _get_point_ahead(self, actor, distance, on_sidewalk=False, on_shoulder=False):
        """Helper to find a transform a certain distance ahead of an actor."""
        try:
            actor_wp = self.world.get_map().get_waypoint(actor.get_location())
            # Use next() which can return multiple waypoints; we take the first
            wp_ahead = actor_wp.next(distance)[0]

            if on_sidewalk:
                target_wp = wp_ahead.get_right_lane() or wp_ahead.get_left_lane()
                if not target_wp or target_wp.lane_type != carla.LaneType.Sidewalk:
                    return None  # No suitable sidewalk found
            elif on_shoulder:
                target_wp = wp_ahead.get_right_lane()
                if not target_wp or target_wp.lane_type != carla.LaneType.Shoulder:
                    return None  # No suitable shoulder found
            else:
                target_wp = wp_ahead

            transform = target_wp.transform
            transform.location.z += 0.5  # Raise slightly to avoid collision with ground
            return transform
        except Exception as e:
            print(f"Error finding point ahead: {e}")
            return None


def main():
    runner = None
    try:
        client = carla.Client('localhost', 2000)
        client.set_timeout(10.0)
        runner = ScenarioRunner(client)

        if not runner.hero_vehicle:
            return

        while True:
            print("\n--- Project Guardian: Advanced Scenario Runner ---")
            print("1. Jaywalking Pedestrian (Fixed)")
            print("2. Sudden Braking Vehicle Ahead")
            print("3. Red Light Violation")
            print("4. Aggressive Vehicle Cut-in (Edge Case)")
            print("5. Pedestrian from Behind Bus (Challenge)")
            print("---------------------------------------------")
            print("c. Clean Up All Scenario Actors")
            print("q. Quit")
            choice = input("Enter choice: ")

            if choice == '1':
                runner.run_jaywalking_pedestrian()
            elif choice == '2':
                runner.run_sudden_braking_vehicle()
            elif choice == '3':
                runner.run_red_light_violation()
            elif choice == '4':
                runner.run_aggressive_cut_in()
            elif choice == '5':
                runner.run_pedestrian_from_behind_bus()
            elif choice.lower() == 'c':
                runner.cleanup()
            elif choice.lower() == 'q':
                break
            else:
                print("Invalid choice.")

    except Exception as e:
        print(f"An error occurred in scenario runner: {e}")
    finally:
        if runner:
            runner.cleanup()
        print("Scenario runner exited.")


if __name__ == '__main__':
    main()

