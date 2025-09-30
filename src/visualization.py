import pygame
import math


class Dashboard:
    """
    Renders the simulation view and system status dashboard.
    """

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height))
        pygame.display.set_caption("Project Guardian 3.0 Dashboard")
        pygame.font.init()
        self.font = pygame.font.Font(None, 30)
        self.small_font = pygame.font.Font(None, 24)
        self.colors = {
            "white": (255, 255, 255),
            "green": (0, 255, 0),
            "yellow": (255, 255, 0),
            "orange": (255, 165, 0),
            "red": (255, 0, 0),
            "blue": (0, 100, 255),
            "bg": (0, 0, 0, 180)  # Black with transparency
        }

    def handle_events(self):
        """Handles Pygame events like closing the window."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return True
        return False

    def render(self, camera_surface, planner_data, detected_objects):
        """Draws all elements to the screen."""
        if camera_surface:
            self.screen.blit(camera_surface, (0, 0))

        self._draw_hud(planner_data)
        self._draw_detected_objects(detected_objects, planner_data)

        pygame.display.flip()

    def _draw_hud(self, data):
        """Draws the main Head-Up Display."""
        box_rect = pygame.Rect(10, 10, 340, 130)
        pygame.draw.rect(self.screen, self.colors['bg'], box_rect, border_radius=10)

        # Planner State
        state = data.get("State", "N/A")
        state_color = self.colors['green']
        if state == "MONITORING": state_color = self.colors['yellow']
        if state == "SLOWING_DOWN": state_color = self.colors['orange']
        if state in ["BRAKING", "STOPPED"]: state_color = self.colors['red']
        self._render_text(f"System State: {state}", (25, 25), state_color)

        # Threat Score
        score = data.get("Threat Score", 0.0)
        score_color = self.colors['white']
        if score > 0.5: score_color = self.colors['orange']
        if score > 0.75: score_color = self.colors['red']
        self._render_text(f"Max Threat Score: {score:.2f}", (25, 55), score_color)

        # Threat Info
        threat_id = data.get("Threat ID", "N/A")
        self._render_text(f"Threat Actor ID: {threat_id}", (25, 85), self.colors['white'])

        reason = data.get("Reason", "N/A")
        self._render_text(f"Reason: {reason}", (25, 115), self.colors['white'], font=self.small_font)

    def _draw_detected_objects(self, objects, planner_data):
        """Draws indicators for detected objects on the screen."""
        threat_id = planner_data.get("Threat ID")
        for obj in objects:
            # Simplified 3D to 2D projection
            x, y = obj['location'].x, obj['location'].y
            if x < 1.0: continue  # Avoid drawing objects behind us

            # Basic perspective scaling
            scale = 1800 / x
            screen_x = self.width / 2 + y * scale
            screen_y = self.height / 1.5 - (100 / x)  # Appears to get lower as it's further

            is_threat = obj['id'] == threat_id

            # Bounding box
            box_size = max(15, 600 / x)
            rect = pygame.Rect(screen_x - box_size / 2, screen_y - box_size / 2, box_size, box_size)

            color = self.colors['red'] if is_threat else self.colors['blue']
            pygame.draw.rect(self.screen, color, rect, 2, border_radius=3)

            # Info text
            info_text = f"ID:{obj['id']} | {obj['distance']:.1f}m | {obj['speed_kmh']:.0f}km/h"
            self._render_text(info_text, (rect.left, rect.top - 20), self.colors['white'], font=self.small_font)

    def _render_text(self, text, pos, color, font=None):
        if font is None:
            font = self.font
        text_surface = font.render(text, True, color)
        self.screen.blit(text_surface, pos)
