"""
Car Catch Deluxe
----------------
A more advanced "car catch" style game that runs with Python's built-in tkinter
(so it works in Python IDLE without extra installations).

How to run:
    python car_catch_deluxe.py

Controls:
    Left / Right arrows or A / D   -> move
    Space                          -> activate shield (if available)
    P                              -> pause/resume
    R                              -> restart (after game over)
"""

from __future__ import annotations

import math
import random
import time
import tkinter as tk
from dataclasses import dataclass


WIDTH = 900
HEIGHT = 600
ROAD_LEFT = 160
ROAD_RIGHT = WIDTH - 160
ROAD_WIDTH = ROAD_RIGHT - ROAD_LEFT
LANES = 4
LANE_WIDTH = ROAD_WIDTH / LANES

FPS = 60
FRAME_MS = int(1000 / FPS)


@dataclass
class RectEntity:
    x: float
    y: float
    w: float
    h: float

    @property
    def left(self) -> float:
        return self.x - self.w / 2

    @property
    def right(self) -> float:
        return self.x + self.w / 2

    @property
    def top(self) -> float:
        return self.y - self.h / 2

    @property
    def bottom(self) -> float:
        return self.y + self.h / 2

    def intersects(self, other: "RectEntity") -> bool:
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )


class CarCatchGame:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Car Catch Deluxe")
        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="#222")
        self.canvas.pack()

        self.keys_pressed: set[str] = set()
        self.bind_inputs()

        self.running = True
        self.paused = False
        self.game_over = False

        self.bg_offset = 0.0
        self.last_tick = time.perf_counter()

        self.player = RectEntity(
            x=(ROAD_LEFT + ROAD_RIGHT) / 2,
            y=HEIGHT - 90,
            w=54,
            h=98,
        )
        self.player_speed = 380.0
        self.base_road_speed = 220.0
        self.road_speed = self.base_road_speed

        self.score = 0
        self.best_score = 0
        self.distance = 0.0
        self.level = 1
        self.lives = 3

        self.shield_charges = 2
        self.shield_timer = 0.0
        self.shield_duration = 2.2
        self.shield_cooldown = 0.0
        self.shield_recharge_clock = 0.0

        self.combo = 0
        self.combo_decay_timer = 0.0

        self.obstacles: list[dict] = []
        self.coins: list[dict] = []
        self.powerups: list[dict] = []
        self.particles: list[dict] = []

        self.spawn_timer_obstacle = 0.0
        self.spawn_timer_coin = 0.0
        self.spawn_timer_powerup = 0.0

        self.restart_game(reset_best=False)
        self.loop()

    # ---------- Input ----------
    def bind_inputs(self) -> None:
        self.root.bind("<KeyPress>", self.on_key_press)
        self.root.bind("<KeyRelease>", self.on_key_release)

    def on_key_press(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        self.keys_pressed.add(key)

        if key == "space":
            self.activate_shield()
        elif key == "p" and not self.game_over:
            self.paused = not self.paused
        elif key == "r" and self.game_over:
            self.restart_game(reset_best=False)

    def on_key_release(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        self.keys_pressed.discard(key)

    # ---------- Game state ----------
    def restart_game(self, reset_best: bool = False) -> None:
        self.game_over = False
        self.paused = False

        if reset_best:
            self.best_score = 0

        self.player.x = (ROAD_LEFT + ROAD_RIGHT) / 2
        self.player.y = HEIGHT - 90

        self.score = 0
        self.distance = 0.0
        self.level = 1
        self.lives = 3
        self.road_speed = self.base_road_speed

        self.shield_charges = 2
        self.shield_timer = 0.0
        self.shield_cooldown = 0.0
        self.shield_recharge_clock = 0.0

        self.combo = 0
        self.combo_decay_timer = 0.0

        self.obstacles.clear()
        self.coins.clear()
        self.powerups.clear()
        self.particles.clear()

        self.spawn_timer_obstacle = 0.6
        self.spawn_timer_coin = 0.4
        self.spawn_timer_powerup = 8.0

        self.last_tick = time.perf_counter()

    def activate_shield(self) -> None:
        if self.paused or self.game_over:
            return
        if self.shield_charges <= 0:
            return
        if self.shield_timer > 0 or self.shield_cooldown > 0:
            return

        self.shield_charges -= 1
        self.shield_timer = self.shield_duration
        self.shield_cooldown = 1.5

        for _ in range(25):
            angle = random.random() * math.tau
            speed = random.uniform(120, 260)
            self.particles.append(
                {
                    "x": self.player.x,
                    "y": self.player.y,
                    "vx": math.cos(angle) * speed,
                    "vy": math.sin(angle) * speed,
                    "life": random.uniform(0.3, 0.7),
                    "color": "#6ef2ff",
                    "size": random.randint(2, 4),
                }
            )

    # ---------- Simulation ----------
    def loop(self) -> None:
        now = time.perf_counter()
        dt = min(now - self.last_tick, 0.05)
        self.last_tick = now

        if self.running:
            if not self.paused and not self.game_over:
                self.update(dt)
            self.draw()
            self.root.after(FRAME_MS, self.loop)

    def update(self, dt: float) -> None:
        self.handle_player_movement(dt)
        self.scale_difficulty(dt)
        self.spawn_entities(dt)
        self.update_entities(dt)
        self.check_collisions()
        self.update_effects(dt)
        self.update_score(dt)

    def handle_player_movement(self, dt: float) -> None:
        left = "left" in self.keys_pressed or "a" in self.keys_pressed
        right = "right" in self.keys_pressed or "d" in self.keys_pressed

        if left and not right:
            self.player.x -= self.player_speed * dt
        elif right and not left:
            self.player.x += self.player_speed * dt

        margin = self.player.w / 2 + 5
        self.player.x = max(ROAD_LEFT + margin, min(ROAD_RIGHT - margin, self.player.x))

    def scale_difficulty(self, dt: float) -> None:
        self.distance += self.road_speed * dt
        self.level = 1 + int(self.distance / 1200)
        self.road_speed = min(self.base_road_speed + self.level * 20, 530)

    def spawn_entities(self, dt: float) -> None:
        self.spawn_timer_obstacle -= dt
        self.spawn_timer_coin -= dt
        self.spawn_timer_powerup -= dt

        obstacle_interval = max(0.22, 0.9 - self.level * 0.05)
        coin_interval = max(0.16, 0.46 - self.level * 0.02)

        if self.spawn_timer_obstacle <= 0:
            self.spawn_obstacle()
            self.spawn_timer_obstacle += obstacle_interval * random.uniform(0.75, 1.2)

        if self.spawn_timer_coin <= 0:
            self.spawn_coin_cluster()
            self.spawn_timer_coin += coin_interval * random.uniform(0.8, 1.35)

        if self.spawn_timer_powerup <= 0:
            self.spawn_powerup()
            self.spawn_timer_powerup += random.uniform(8.0, 13.0)

    def random_lane_x(self, lane: int | None = None) -> float:
        if lane is None:
            lane = random.randint(0, LANES - 1)
        return ROAD_LEFT + lane * LANE_WIDTH + LANE_WIDTH / 2

    def spawn_obstacle(self) -> None:
        lane = random.randint(0, LANES - 1)
        kind = random.choices(
            ["car", "truck", "cone"],
            weights=[0.58, 0.24, 0.18],
            k=1,
        )[0]

        if kind == "car":
            w, h, color = 52, 95, random.choice(["#e63946", "#f77f00", "#2a9d8f", "#8d99ae"])
        elif kind == "truck":
            w, h, color = 64, 130, random.choice(["#495057", "#1d3557", "#6c757d"])
        else:
            w, h, color = 36, 44, "#ffb703"

        speed = self.road_speed + random.uniform(40, 160) + self.level * 8
        zigzag = kind == "cone" and random.random() < 0.45

        self.obstacles.append(
            {
                "entity": RectEntity(self.random_lane_x(lane), -h, w, h),
                "speed": speed,
                "kind": kind,
                "color": color,
                "lane": lane,
                "zigzag": zigzag,
                "zig_clock": random.uniform(0, 10),
            }
        )

    def spawn_coin_cluster(self) -> None:
        lane = random.randint(0, LANES - 1)
        cluster_len = random.randint(1, 4)
        start_y = random.randint(-240, -40)

        for i in range(cluster_len):
            self.coins.append(
                {
                    "entity": RectEntity(self.random_lane_x(lane), start_y - i * 45, 22, 22),
                    "speed": self.road_speed + 40,
                    "value": 10,
                    "phase": random.random() * math.tau,
                }
            )

    def spawn_powerup(self) -> None:
        lane = random.randint(0, LANES - 1)
        ptype = random.choice(["life", "magnet", "slow"])
        self.powerups.append(
            {
                "entity": RectEntity(self.random_lane_x(lane), -35, 28, 28),
                "speed": self.road_speed + 30,
                "type": ptype,
                "pulse": random.random() * math.tau,
            }
        )

    def update_entities(self, dt: float) -> None:
        for obs in self.obstacles:
            ent = obs["entity"]
            ent.y += obs["speed"] * dt
            if obs["zigzag"]:
                obs["zig_clock"] += dt * 6
                ent.x += math.sin(obs["zig_clock"]) * 40 * dt
                ent.x = max(ROAD_LEFT + ent.w / 2, min(ROAD_RIGHT - ent.w / 2, ent.x))

        for coin in self.coins:
            ent = coin["entity"]
            ent.y += coin["speed"] * dt
            coin["phase"] += dt * 8
            ent.x += math.sin(coin["phase"]) * 18 * dt

        for p in self.powerups:
            p["entity"].y += p["speed"] * dt
            p["pulse"] += dt * 6

        self.obstacles = [o for o in self.obstacles if o["entity"].top < HEIGHT + 20]
        self.coins = [c for c in self.coins if c["entity"].top < HEIGHT + 20]
        self.powerups = [p for p in self.powerups if p["entity"].top < HEIGHT + 20]

    def check_collisions(self) -> None:
        # Coin collection
        kept_coins = []
        for coin in self.coins:
            if self.player.intersects(coin["entity"]):
                self.combo += 1
                self.combo_decay_timer = 2.2
                bonus = min(self.combo, 20)
                self.score += coin["value"] + bonus
                self.emit_pickup_particles(coin["entity"].x, coin["entity"].y, "#ffd166", 8)
            else:
                kept_coins.append(coin)
        self.coins = kept_coins

        # Powerup collection
        kept_powerups = []
        for p in self.powerups:
            if self.player.intersects(p["entity"]):
                ptype = p["type"]
                if ptype == "life":
                    self.lives = min(5, self.lives + 1)
                elif ptype == "slow":
                    self.road_speed = max(self.base_road_speed, self.road_speed - 80)
                elif ptype == "magnet":
                    self.score += 120
                self.emit_pickup_particles(p["entity"].x, p["entity"].y, "#b8f2e6", 12)
            else:
                kept_powerups.append(p)
        self.powerups = kept_powerups

        # Obstacle collisions
        kept_obstacles = []
        for obs in self.obstacles:
            if self.player.intersects(obs["entity"]):
                if self.shield_timer > 0:
                    self.score += 20
                    self.emit_pickup_particles(obs["entity"].x, obs["entity"].y, "#80ffdb", 20)
                    continue

                self.lives -= 1
                self.combo = 0
                self.combo_decay_timer = 0
                self.emit_pickup_particles(self.player.x, self.player.y, "#ff4d6d", 24)

                if self.lives <= 0:
                    self.trigger_game_over()
                    return
            else:
                kept_obstacles.append(obs)
        self.obstacles = kept_obstacles

    def update_effects(self, dt: float) -> None:
        if self.shield_timer > 0:
            self.shield_timer -= dt
        if self.shield_cooldown > 0:
            self.shield_cooldown -= dt

        self.shield_recharge_clock += dt
        if self.shield_recharge_clock >= 7.5:
            self.shield_recharge_clock = 0
            self.shield_charges = min(3, self.shield_charges + 1)

        if self.combo_decay_timer > 0:
            self.combo_decay_timer -= dt
            if self.combo_decay_timer <= 0:
                self.combo = 0

        alive_particles = []
        for p in self.particles:
            p["life"] -= dt
            if p["life"] > 0:
                p["x"] += p["vx"] * dt
                p["y"] += p["vy"] * dt
                p["vy"] += 260 * dt
                alive_particles.append(p)
        self.particles = alive_particles

    def update_score(self, dt: float) -> None:
        self.score += int((self.road_speed * dt) / 25)
        self.best_score = max(self.best_score, self.score)

    def emit_pickup_particles(self, x: float, y: float, color: str, amount: int) -> None:
        for _ in range(amount):
            angle = random.random() * math.tau
            speed = random.uniform(60, 250)
            self.particles.append(
                {
                    "x": x,
                    "y": y,
                    "vx": math.cos(angle) * speed,
                    "vy": math.sin(angle) * speed,
                    "life": random.uniform(0.25, 0.9),
                    "color": color,
                    "size": random.randint(2, 5),
                }
            )

    def trigger_game_over(self) -> None:
        self.game_over = True
        self.paused = False

    # ---------- Rendering ----------
    def draw(self) -> None:
        self.canvas.delete("all")
        self.draw_background()
        self.draw_entities()
        self.draw_player()
        self.draw_hud()
        if self.paused and not self.game_over:
            self.draw_center_text("PAUSED", "Press P to Resume")
        if self.game_over:
            self.draw_center_text("GAME OVER", "Press R to Restart")

    def draw_background(self) -> None:
        # Grass
        self.canvas.create_rectangle(0, 0, ROAD_LEFT, HEIGHT, fill="#1b5e20", width=0)
        self.canvas.create_rectangle(ROAD_RIGHT, 0, WIDTH, HEIGHT, fill="#1b5e20", width=0)

        # Road
        self.canvas.create_rectangle(ROAD_LEFT, 0, ROAD_RIGHT, HEIGHT, fill="#3c3c3c", width=0)

        # Lane lines
        self.bg_offset = (self.bg_offset + self.road_speed / FPS) % 60
        for i in range(1, LANES):
            x = ROAD_LEFT + i * LANE_WIDTH
            for y in range(-60, HEIGHT + 60, 60):
                y1 = y + self.bg_offset
                self.canvas.create_rectangle(x - 2, y1, x + 2, y1 + 30, fill="#f1faee", width=0)

        # Side stripes
        self.canvas.create_rectangle(ROAD_LEFT - 6, 0, ROAD_LEFT, HEIGHT, fill="#ffd60a", width=0)
        self.canvas.create_rectangle(ROAD_RIGHT, 0, ROAD_RIGHT + 6, HEIGHT, fill="#ffd60a", width=0)

    def draw_player(self) -> None:
        x1, y1 = self.player.left, self.player.top
        x2, y2 = self.player.right, self.player.bottom

        body_color = "#00b4d8" if self.shield_timer <= 0 else "#7bdff2"
        self.canvas.create_rectangle(x1, y1, x2, y2, fill=body_color, outline="#caf0f8", width=2)

        self.canvas.create_rectangle(x1 + 8, y1 + 14, x2 - 8, y1 + 46, fill="#03045e", width=0)
        self.canvas.create_oval(x1 + 4, y1 + 12, x1 + 14, y1 + 22, fill="#f8f9fa", width=0)
        self.canvas.create_oval(x2 - 14, y1 + 12, x2 - 4, y1 + 22, fill="#f8f9fa", width=0)

        self.canvas.create_rectangle(x1 - 6, y1 + 18, x1, y1 + 26, fill="#ff6b6b", width=0)
        self.canvas.create_rectangle(x2, y1 + 18, x2 + 6, y1 + 26, fill="#ff6b6b", width=0)

        if self.shield_timer > 0:
            r = 46 + 6 * math.sin(time.perf_counter() * 10)
            self.canvas.create_oval(
                self.player.x - r,
                self.player.y - r,
                self.player.x + r,
                self.player.y + r,
                outline="#80ffdb",
                width=3,
            )

    def draw_entities(self) -> None:
        for obs in self.obstacles:
            e = obs["entity"]
            color = obs["color"]
            if obs["kind"] == "cone":
                self.canvas.create_polygon(
                    e.x,
                    e.top,
                    e.left,
                    e.bottom,
                    e.right,
                    e.bottom,
                    fill=color,
                    outline="#ffd166",
                )
            else:
                self.canvas.create_rectangle(e.left, e.top, e.right, e.bottom, fill=color, outline="#222", width=2)

        for coin in self.coins:
            e = coin["entity"]
            self.canvas.create_oval(e.left, e.top, e.right, e.bottom, fill="#ffd166", outline="#ffb703", width=2)
            self.canvas.create_text(e.x, e.y, text="$", fill="#6a040f", font=("Arial", 11, "bold"))

        for p in self.powerups:
            e = p["entity"]
            t = p["type"]
            if t == "life":
                fill = "#ef476f"
                text = "+"
            elif t == "slow":
                fill = "#118ab2"
                text = "S"
            else:
                fill = "#06d6a0"
                text = "M"

            pulse = 1 + 0.08 * math.sin(p["pulse"])
            w = e.w * pulse
            h = e.h * pulse
            self.canvas.create_oval(e.x - w / 2, e.y - h / 2, e.x + w / 2, e.y + h / 2, fill=fill, outline="#f1faee")
            self.canvas.create_text(e.x, e.y, text=text, fill="#ffffff", font=("Arial", 11, "bold"))

        for particle in self.particles:
            s = particle["size"]
            self.canvas.create_oval(
                particle["x"] - s,
                particle["y"] - s,
                particle["x"] + s,
                particle["y"] + s,
                fill=particle["color"],
                width=0,
            )

    def draw_hud(self) -> None:
        hud_text = (
            f"Score: {self.score}    Best: {self.best_score}    Lives: {self.lives}    "
            f"Level: {self.level}    Combo: x{max(self.combo, 1)}"
        )
        self.canvas.create_rectangle(0, 0, WIDTH, 42, fill="#000000", stipple="gray25", width=0)
        self.canvas.create_text(16, 21, text=hud_text, anchor="w", fill="#ffffff", font=("Consolas", 14, "bold"))

        shield_status = f"Shield: {self.shield_charges}"
        if self.shield_timer > 0:
            shield_status += f" (ACTIVE {self.shield_timer:.1f}s)"
        elif self.shield_cooldown > 0:
            shield_status += f" (cooldown {self.shield_cooldown:.1f}s)"

        self.canvas.create_text(WIDTH - 16, 21, text=shield_status, anchor="e", fill="#80ffdb", font=("Consolas", 12, "bold"))

    def draw_center_text(self, title: str, subtitle: str) -> None:
        self.canvas.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#000", stipple="gray50", width=0)
        self.canvas.create_text(WIDTH / 2, HEIGHT / 2 - 20, text=title, fill="#ffffff", font=("Arial", 44, "bold"))
        self.canvas.create_text(WIDTH / 2, HEIGHT / 2 + 30, text=subtitle, fill="#f1faee", font=("Arial", 20))


def main() -> None:
    root = tk.Tk()
    game = CarCatchGame(root)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
