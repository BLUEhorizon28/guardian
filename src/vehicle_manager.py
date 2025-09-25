import carla
import random

class VehicleManager:
    def __init__(self, world, config):
        self.world = world
        self.config = config
        self.blueprint_lib = world.get_blueprint_library()
        self.ego_vehicle = None
        self.actors = []
        self._cleanup_previous()

    def _cleanup_previous(self):
        for actor in self.world.get_actors().filter(f"*{self.config['role_name']}*"):
            if actor.attributes.get('role_name') == self.config['role_name']:
                actor.destroy()

    def spawn_vehicle(self):
        vehicle_bp = self.blueprint_lib.find(self.config['blueprint'])
        vehicle_bp.set_attribute('role_name', self.config['role_name'])
        spawn_point = random.choice(self.world.get_map().get_spawn_points())
        self.ego_vehicle = self.world.spawn_actor(vehicle_bp, spawn_point)
        self.actors.append(self.ego_vehicle)
        print(f"Spawned ego vehicle (ID: {self.ego_vehicle.id})")
        return self.ego_vehicle

    def get_actors(self):
        return self.actors