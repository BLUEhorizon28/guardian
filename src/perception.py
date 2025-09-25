import carla
import numpy as np
import pygame
from collections import deque
import math


class PerceptionModule:
    def __init__(self, vehicle, camera_config, lidar_config):
        self.world = vehicle.get_world()
        self.vehicle = vehicle
        self.camera_config = camera_config
        self.lidar_config = lidar_config
        self.sensors = []

        # Data storage with thread-safe access (deque is GIL-safe)
        self.camera_data = deque(maxlen=1)
        self.lidar_data = deque(maxlen=1)

        self.detected_objects = []

        self._setup_sensors()

    def _setup_sensors(self):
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
        lidar_bp.set_attribute('range', str(self.lidar_config['range']))
        lidar_bp.set_attribute('channels', str(self.lidar_config['channels']))
        lidar_bp.set_attribute('points_per_second', str(self.lidar_config['points_per_second']))
        lidar_bp.set_attribute('rotation_frequency', str(self.lidar_config['rotation_frequency']))
        lidar_bp.set_attribute('upper_fov', str(self.lidar_config['upper_fov']))
        lidar_bp.set_attribute('lower_fov', str(self.lidar_config['lower_fov']))

        # THIS IS THE CORRECTED LINE:
        transform = carla.Transform(carla.Location(**self.lidar_config['transform']['location']))

        lidar = self.world.spawn_actor(lidar_bp, transform, attach_to=self.vehicle)
        lidar.listen(self.lidar_data.append)
        self.sensors.append(lidar)

    def get_camera_data(self):
        if not self.camera_data:
            return None

        image = self.camera_data[0]
        array = np.frombuffer(image.raw_data, dtype=np.dtype("uint8"))
        array = np.reshape(array, (image.height, image.width, 4))
        array = array[:, :, :3]
        array = array[:, :, ::-1]
        return pygame.surfarray.make_surface(array.swapaxes(0, 1))

    def get_detected_objects(self):
        if not self.lidar_data:
            return []

        data = self.lidar_data[0]
        points = []
        # We only care about vehicles (10) and pedestrians (4)
        for detection in data:
            if detection.object_tag in [4, 10]:
                points.append({
                    "point": detection.point,
                    "tag": "Pedestrian" if detection.object_tag == 4 else "Vehicle",
                    "obj_id": detection.object_idx
                })

        # Simple clustering by object ID
        clusters = {}
        for p in points:
            if p["obj_id"] not in clusters:
                clusters[p["obj_id"]] = {"points": [], "tag": p["tag"]}
            clusters[p["obj_id"]]["points"].append(p["point"])

        self.detected_objects = []
        for obj_id, cluster in clusters.items():
            x_coords = [p.x for p in cluster["points"]]
            y_coords = [p.y for p in cluster["points"]]

            # Check if the object has any points in front of the vehicle
            if not any(x > 0 for x in x_coords):
                continue

            center_x = np.mean(x_coords)
            center_y = np.mean(y_coords)
            distance = math.sqrt(center_x ** 2 + center_y ** 2)

            self.detected_objects.append({
                "id": obj_id,
                "tag": cluster["tag"],
                "distance": distance,
                "location": carla.Location(x=center_x, y=center_y)
            })

        return self.detected_objects

    def get_sensors(self):
        return self.sensors