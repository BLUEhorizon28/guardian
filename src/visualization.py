import pygame
import math


class Dashboard:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height))
        pygame.display.set_caption("Project Guardian 2.0 Dashboard")
        self.font = pygame.font.Font(None, 32)
        self.small_font = pygame.font.Font(None, 24)

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return True
        return False

    def render(self, camera_surface, control_status, planner_state, debug_data, detected_objects):
        if camera_surface:
            self.screen.blit(camera_surface, (0, 0))

        self._draw_detected_objects(detected_objects)
        self._draw_hud(control_status, planner_state, debug_data)

        pygame.display.flip()

    def _draw_hud(self, control_status, planner_state, debug_data):
        # Info Box Background
        box_rect = pygame.Rect(10, 10, 300, 100)
        pygame.draw.rect(self.screen, (0, 0, 0, 150), box_rect)

        # Control Status
        color = (0, 255, 0) if control_status == "Autopilot" else (255, 165, 0)
        text = self.font.render(f"Control: {control_status}", True, color)
        self.screen.blit(text, (20, 20))

        # Planner State
        text = self.font.render(f"Planner State: {planner_state}", True, (255, 255, 255))
        self.screen.blit(text, (20, 50))

        # TTC Debug
        ttc = debug_data.get("TTC", float('inf'))
        ttc_text = f"Min TTC: {ttc:.2f}s" if ttc != float('inf') else "Min TTC: N/A"
        color = (255, 0, 0) if ttc < 3.0 else (255, 255, 255)
        text = self.font.render(ttc_text, True, color)
        self.screen.blit(text, (20, 80))

    def _draw_detected_objects(self, objects):
        # Project 3D points to 2D screen space (simplified)
        for obj in objects:
            # This is a very rough projection and doesn't account for camera intrinsics.
            # It's for visualization purposes only.
            x, y = obj['location'].x, obj['location'].y

            # Simple perspective scaling
            if x < 1.0: continue  # Avoid drawing objects behind us
            scale = 1500 / x

            screen_x = self.width / 2 + y * scale
            screen_y = self.height / 2 + 100  # Offset to appear lower on screen

            color = (255, 0, 0) if obj['tag'] == 'Pedestrian' else (0, 0, 255)
            pygame.draw.circle(self.screen, color, (int(screen_x), int(screen_y)), 10)

            dist_text = self.small_font.render(f"{obj['distance']:.1f}m", True, (255, 255, 255))
            self.screen.blit(dist_text, (int(screen_x) + 15, int(screen_y)))