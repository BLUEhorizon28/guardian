import carla
import random


class VehicleManager:
    """
    Manages the spawning and cleanup of the ego vehicle.
    """

    def __init__(self, world, config):
        self.world = world
        self.config = config['vehicle']
        self.blueprint_lib = world.get_blueprint_library()
        self.ego_vehicle = None
        self.actors = []
        self._cleanup_previous()

    def _cleanup_previous(self):
        """Finds and destroys any previously spawned hero vehicle."""
        for actor in self.world.get_actors().filter(f"*{self.config['role_name']}*"):
            if actor.attributes.get('role_name') == self.config['role_name']:
                print(f"Destroying previous hero vehicle (ID: {actor.id})")
                actor.destroy()

    def spawn_vehicle(self):
        """Spawns the ego vehicle based on configuration."""
        try:
            vehicle_bp = self.blueprint_lib.find(self.config['blueprint'])
            vehicle_bp.set_attribute('role_name', self.config['role_name'])
        except IndexError:
            raise ValueError(f"Blueprint '{self.config['blueprint']}' not found!")

        spawn_points = self.world.get_map().get_spawn_points()
        if self.config.get('spawn_point_index') is not None:
            spawn_point = spawn_points[self.config['spawn_point_index']]
        else:
            spawn_point = random.choice(spawn_points)

        self.ego_vehicle = self.world.try_spawn_actor(vehicle_bp, spawn_point)
        if not self.ego_vehicle:
            raise RuntimeError("Failed to spawn ego vehicle. Try a different spawn point.")

        self.actors.append(self.ego_vehicle)
        print(f"Spawned ego vehicle (ID: {self.ego_vehicle.id}) at {spawn_point.location}")
        return self.ego_vehicle

    def get_actors(self):
        return self.actors
