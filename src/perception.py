import carla
import numpy as np
import pygame
from collections import deque, defaultdict
import math


class PerceptionModule:
    """
    Handles sensor setup, data processing, and object tracking.
    """

    def __init__(self, vehicle, config):
        self.world = vehicle.get_world()
        self.vehicle = vehicle
        self.config = config
        self.camera_config = config['camera']
        self.lidar_config = config['semantic_lidar']
        self.sensors = []

        # Data storage
        self.camera_data = deque(maxlen=1)
        self.lidar_data = deque(maxlen=1)

        # Object tracking
        self.tracked_objects = {}
        self.object_history = defaultdict(lambda: deque(maxlen=5))  # Store last 5 locations for velocity estimation
        self._frame_count = 0

        self._setup_sensors()

    def _setup_sensors(self):
        """Initializes and attaches sensors to the ego vehicle."""
        # Camera
        camera_bp = self.world.get_blueprint_library().find('sensor.camera.rgb')
        camera_bp.set_attribute('image_size_x', str(self.camera_config['image_size_x']))
        camera_bp.set_attribute('image_size_y', str(self.camera_config['image_size_y']))
        camera_bp.set_attribute('fov', str(self.camera_config['fov']))
        transform = carla.Transform(
            carla.Location(**self.camera_config['transform']['location']),
            carla.Rotation(**self.camera_config['transform']['rotation'])
        )
        camera = self.world.spawn_actor(camera_bp, transform, attach_to=self.vehicle)
        camera.listen(self.camera_data.append)
        self.sensors.append(camera)

        # Semantic LiDAR
        lidar_bp = self.world.get_blueprint_library().find('sensor.lidar.ray_cast_semantic')
        for key, value in self.lidar_config.items():
            if key != 'transform':
                lidar_bp.set_attribute(str(key), str(value))
        transform = carla.Transform(carla.Location(**self.lidar_config['transform']['location']))
        lidar = self.world.spawn_actor(lidar_bp, transform, attach_to=self.vehicle)
        lidar.listen(self.lidar_data.append)
        self.sensors.append(lidar)
        print("Perception sensors initialized.")

    def get_camera_surface(self):
        """Processes raw camera data into a Pygame surface."""
        if not self.camera_data:
            return None
        image = self.camera_data[0]
        array = np.frombuffer(image.raw_data, dtype=np.dtype("uint8"))
        array = np.reshape(array, (image.height, image.width, 4))
        array = array[:, :, :3]
        array = array[:, :, ::-1]
        return pygame.surfarray.make_surface(array.swapaxes(0, 1))

    def process_world_objects(self):
        """
        Processes LiDAR data, tracks objects, and enriches their data.
        """
        self._frame_count += 1
        if not self.lidar_data:
            return list(self.tracked_objects.values())

        current_detections = self.lidar_data[0]
        detected_ids = set()

        # Cluster points by object ID
        clusters = defaultdict(list)
        for detection in current_detections:
            if detection.object_tag in [4, 10]:  # Pedestrian or Vehicle
                clusters[detection.object_idx].append(detection.point)
                detected_ids.add(detection.object_idx)

        # Update tracked objects
        for obj_id, points in clusters.items():
            actor = self.world.get_actor(obj_id)
            if not actor:
                continue

            # Calculate center point
            center_x = np.mean([p.x for p in points])
            center_y = np.mean([p.y for p in points])
            location = carla.Location(x=center_x, y=center_y)
            distance = math.sqrt(center_x ** 2 + center_y ** 2)

            # Update history and calculate velocity
            self.object_history[obj_id].append(location)
            velocity = self._calculate_velocity(obj_id)

            # Get additional info from the actor
            actor_velocity = actor.get_velocity()
            speed = 3.6 * math.sqrt(actor_velocity.x ** 2 + actor_velocity.y ** 2 + actor_velocity.z ** 2)
            is_red_light_running = False
            if isinstance(actor, carla.Vehicle) and actor.is_at_traffic_light():
                if actor.get_traffic_light_state() == carla.TrafficLightState.Red:
                    is_red_light_running = speed > 1.0  # Check if moving at red light

            self.tracked_objects[obj_id] = {
                "id": obj_id,
                "tag": "Pedestrian" if isinstance(actor, carla.Walker) else "Vehicle",
                "actor": actor,
                "location": location,
                "distance": distance,
                "velocity": velocity,
                "speed_kmh": speed,
                "is_red_light_running": is_red_light_running,
                "last_seen": self._frame_count
            }

        # Clean up old objects
        stale_ids = [
            obj_id for obj_id, data in self.tracked_objects.items()
            if self._frame_count - data["last_seen"] > self.config['perception']['object_tracking_lifetime']
        ]
        for obj_id in stale_ids:
            del self.tracked_objects[obj_id]
            del self.object_history[obj_id]

        return list(self.tracked_objects.values())

    def _calculate_velocity(self, obj_id):
        """Estimates velocity based on location history."""
        history = self.object_history[obj_id]
        if len(history) < 2:
            return carla.Vector3D()  # Not enough data

        # Simple velocity calculation (v = dx/dt)
        delta_time = self.world.get_settings().fixed_delta_seconds * (len(history) - 1)
        if delta_time == 0:
            return carla.Vector3D()

        start_pos = history[0]
        end_pos = history[-1]

        dx = end_pos.x - start_pos.x
        dy = end_pos.y - start_pos.y

        return carla.Vector3D(x=dx / delta_time, y=dy / delta_time, z=0)

    def destroy_sensors(self):
        """Destroys all created sensors."""
        for sensor in self.sensors:
            if sensor.is_alive:
                sensor.stop()
                sensor.destroy()
        self.sensors.clear()
        print("Perception sensors destroyed.")
