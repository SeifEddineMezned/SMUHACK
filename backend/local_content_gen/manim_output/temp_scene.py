from manim import *

class GeneratedScene(Scene):
    def construct(self):
        # Create a right triangle with vertices at (0,0), (3,0), and (0,4)
        triangle = Polygon(ORIGIN, 3*RIGHT, 4*UP)
        self.play(Create(triangle))
        self.wait(1)
        # Draw the hypotenuse of the triangle
        hypotenuse = Line(*triangle.get_vertices(), stroke_width=5)
        self.play(DrawPolygon(hypotenuse))