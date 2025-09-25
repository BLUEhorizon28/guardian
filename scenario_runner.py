import carla
import time
import random


class ScenarioRunner:
    def __init__(self, client):
        self.client = client
        self.world = client.get_world()
        self.blueprint_lib = self.world.get_blueprint_library()
        self.hero_vehicle = self._find_hero_vehicle()
        self.spawned_actors = []

    def _find_hero_vehicle(self):
        for actor in self.world.get_actors():
            if actor.attributes.get('role_name') == 'hero':
                print(f"Found hero vehicle (ID: {actor.id})")
                return actor
        return None

    def cleanup(self):
        if not self.spawned_actors:
            return
        print(f"Cleaning up {len(self.spawned_actors)} spawned actors...")
        self.client.apply_batch([carla.command.DestroyActor(x) for x in self.spawned_actors])
        self.spawned_actors.clear()
        print("Cleanup complete.")

    def run_jaywalking_pedestrian(self):
        """
        Spawns a pedestrian on a sidewalk 25m ahead of the hero vehicle
        and makes them walk across the street.
        """
        if not self.hero_vehicle: return
        self.cleanup()

        try:
            car_map = self.world.get_map()
            hero_location = self.hero_vehicle.get_location()
            hero_waypoint = car_map.get_waypoint(hero_location)

            # 1. Find a waypoint 25 meters ahead of the hero vehicle
            waypoints_ahead = hero_waypoint.next(25.0)
            if not waypoints_ahead:
                print("Error: Could not find a waypoint 25m ahead.")
                return
            spawn_waypoint = waypoints_ahead[0]

            # 2. Find a sidewalk waypoint to the right of our target waypoint
            sidewalk_waypoint = spawn_waypoint.get_right_lane()
            if not sidewalk_waypoint or sidewalk_waypoint.lane_type != carla.LaneType.Sidewalk:
                print("Error: Could not find a sidewalk to spawn the pedestrian on.")
                # As a fallback, try the left lane
                sidewalk_waypoint = spawn_waypoint.get_left_lane()
                if not sidewalk_waypoint or sidewalk_waypoint.lane_type != carla.LaneType.Sidewalk:
                    print("Error: Could not find a sidewalk on the left either. Aborting scenario.")
                    return

            # 3. Create a spawn transform with a slight Z offset
            spawn_transform = sidewalk_waypoint.transform
            spawn_transform.location.z += 1.0  # Raise pedestrian slightly to avoid spawning into the ground

            # 4. Spawn the pedestrian
            ped_bp = random.choice(self.blueprint_lib.filter('walker.pedestrian.*'))
            pedestrian = self.world.try_spawn_actor(ped_bp, spawn_transform)

            if pedestrian:
                self.spawned_actors.append(pedestrian)
                print(f"Spawned pedestrian (ID: {pedestrian.id}) on the sidewalk.")

                # 5. Command the pedestrian to walk across the road
                # The direction is perpendicular to the road's forward vector
                road_forward_vector = spawn_waypoint.transform.get_forward_vector()
                cross_road_vector = carla.Vector3D(x=-road_forward_vector.y, y=road_forward_vector.x, z=0)

                control = carla.WalkerControl(direction=cross_road_vector, speed=1.5)
                pedestrian.apply_control(control)
                print("Pedestrian is now walking across the road.")
            else:
                print("Error: Failed to spawn pedestrian at the chosen location.")

        except Exception as e:
            print(f"An error occurred in jaywalking scenario: {e}")
            self.cleanup()

    def run_sudden_braking_vehicle(self):
        if not self.hero_vehicle: return
        self.cleanup()

        hero_transform = self.hero_vehicle.get_transform()
        forward_vec = hero_transform.get_forward_vector()

        spawn_point = hero_transform.location + 20 * forward_vec + carla.Location(z=0.5)
        vehicle_bp = random.choice(self.blueprint_lib.filter('vehicle.toyota.prius'))
        other_vehicle = self.world.try_spawn_actor(vehicle_bp, carla.Transform(spawn_point, hero_transform.rotation))

        if other_vehicle:
            self.spawned_actors.append(other_vehicle)
            other_vehicle.set_autopilot(True)
            print(f"Spawned vehicle ahead (ID: {other_vehicle.id}), will brake in 3s...")
            time.sleep(3)
            other_vehicle.apply_control(carla.VehicleControl(brake=1.0))
            print("Braking applied!")

    def run_red_light_violation(self):
        # NOTE: This is a complex scenario and depends heavily on map layout.
        if not self.hero_vehicle: return
        self.cleanup()

        car_map = self.world.get_map()
        hero_waypoint = car_map.get_waypoint(self.hero_vehicle.get_location())

        # Find next intersection
        for i in range(1, 40):  # Search up to 40 meters ahead
            next_waypoints = hero_waypoint.next(float(i))
            if not next_waypoints: continue
            waypoint = next_waypoints[0]
            if waypoint.is_junction:
                junction = waypoint.get_junction()
                break
        else:
            print("No junction found ahead.")
            return

        # Find a spawn point on a cross street
        for other_waypoint in junction.get_waypoints(carla.LaneType.Driving):
            if other_waypoint[0].transform.rotation.yaw != waypoint.transform.rotation.yaw:
                spawn_point = other_waypoint[0].transform
                spawn_point.location.z += 1.0
                break
        else:
            print("Could not find a suitable cross-street spawn point.")
            return

        vehicle_bp = random.choice(self.blueprint_lib.filter('vehicle.nissan.patrol'))
        violator = self.world.try_spawn_actor(vehicle_bp, spawn_point)

        if violator:
            self.spawned_actors.append(violator)
            tm = self.client.get_trafficmanager()
            tm.ignore_lights_percentage(violator, 100)
            tm.vehicle_percentage_speed_difference(violator, -30)  # Make it go faster
            violator.set_autopilot(True)
            print(f"Spawned red-light violator (ID: {violator.id})")


def main():
    try:
        client = carla.Client('localhost', 2000)
        client.set_timeout(5.0)
        runner = ScenarioRunner(client)

        if not runner.hero_vehicle:
            print("Error: Could not find vehicle with role_name 'hero'. Is main.py running?")
            return

        while True:
            print("\n--- Project Guardian: Scenario Runner ---")
            print("1. Jaywalking Pedestrian")
            print("2. Sudden Braking Vehicle Ahead")
            print("3. Red Light Violation")
            print("4. Clean Up All Scenario Actors")
            print("q. Quit")
            choice = input("Enter choice: ")

            if choice == '1':
                runner.run_jaywalking_pedestrian()
            elif choice == '2':
                runner.run_sudden_braking_vehicle()
            elif choice == '3':
                runner.run_red_light_violation()
            elif choice == '4':
                runner.cleanup()
            elif choice.lower() == 'q':
                break
            else:
                print("Invalid choice.")

    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        if 'runner' in locals() and hasattr(runner, 'cleanup'):
            runner.cleanup()
        print("Scenario runner exited.")


if __name__ == '__main__':
    main()