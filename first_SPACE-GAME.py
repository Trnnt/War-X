import arcade
import math
import random
import os
from PIL import Image  # Required for background removal

# ---------------- CONSTANTS ---------------- #
SCREEN_WIDTH = 900
SCREEN_HEIGHT = 600
SCREEN_TITLE = "SPACE_GAME"

# --- SCALING CONSTANTS ---
PLAYER_SCALE = 0.15
SPRITE_SCALE = 0.30
BOSS_SCALE = 0.6
BULLET_SCALE = 0.45

# Player
PLAYER_SPEED = 5
PLAYER_RADIUS = 15
PLAYER_MAX_HEALTH = 100
PLAYER_SHOOT_COOLDOWN = 0.12

# Bullets
BULLET_SPEED = 25
BULLET_RADIUS = 4

# Enemies
BASE_ENEMY_SPAWN_RATE = 1.0
BASE_ENEMY_SPEED_MIN = 1
BASE_ENEMY_SPEED_MAX = 2
BASE_ENEMY_RADIUS = 15
BASE_ENEMY_MAX_HEALTH = 50
ENEMY_BULLET_DAMAGE = 10
ENEMY_COLLISION_DAMAGE = 10
ENEMY_TYPES = ["normal", "shooter"]
ENEMY_SHOOT_COOLDOWN = 2.0
ENEMY_BULLET_SPEED = 5
ENEMY_BULLET_COLOR = arcade.color.RED

# Green Mini-Boss Specifics
MINI_BOSS_COLLISION_DAMAGE = 20
MINI_BOSS_BOMB_DAMAGE = 15
MINI_BOSS_BOMB_SPEED = 4

# Boss
BASE_BOSS_HEALTH = 500
BASE_BOSS_SPEED = 1.5
BOSS_RADIUS = 60
BOSS_ALERT_DURATION = 2.0
BOSS_RING_COOLDOWN = 4.0

# Powerups
POWERUP_DROP_CHANCE = 0.2
POWERUP_DURATION = 5.0


# ------------ HELPERS ------------ #
def draw_rect_filled(cx, cy, w, h, color):
    points = [
        (cx - w / 2, cy - h / 2),
        (cx + w / 2, cy - h / 2),
        (cx + w / 2, cy + h / 2),
        (cx - w / 2, cy + h / 2),
    ]
    arcade.draw_polygon_filled(points, color)


def draw_rect_outline(cx, cy, w, h, color, thickness=1):
    x1, y1 = cx - w / 2, cy - h / 2
    x2, y2 = cx + w / 2, cy + h / 2
    arcade.draw_line(x1, y1, x2, y1, color, thickness)
    arcade.draw_line(x2, y1, x2, y2, color, thickness)
    arcade.draw_line(x2, y2, x1, y2, color, thickness)
    arcade.draw_line(x1, y2, x1, y1, color, thickness)


def draw_text_shadow(text, x, y, color, size, anchor_x="center", bold=True):
    if size < 1:
        return
    arcade.draw_text(text, x + 2, y - 2, arcade.color.BLACK, size, anchor_x=anchor_x, bold=bold)
    arcade.draw_text(text, x, y, color, size, anchor_x=anchor_x, bold=bold)


def load_sound_safe(path: str):
    try:
        return arcade.load_sound(path)
    except Exception:
        return None


# --- AGGRESSIVE TEXTURE LOADER ---
# Fixes "Black Box" issue by removing dark pixels
def load_texture_safe(filename):
    if os.path.exists(filename):
        try:
            # 1. Open image
            image = Image.open(filename).convert("RGBA")
            data = image.getdata()
            new_data = []
            
            # 2. Check for black pixels
            # THRESHOLD SET TO 60: This removes dark grey/black noise
            for item in data:
                # If pixel is dark (R < 60, G < 60, B < 60)
                if item[0] < 60 and item[1] < 60 and item[2] < 60:
                    # Make transparent
                    new_data.append((0, 0, 0, 0))
                else:
                    # Keep original
                    new_data.append(item)
            
            # 3. Update image
            image.putdata(new_data)
            return arcade.Texture(name=filename, image=image)
        except Exception as e:
            print(f"Error loading {filename}: {e}")
            return None
    return None


# ---------- ENTITIES ---------- #
class PowerUp:
    def __init__(self, x, y, power_type):
        self.x = x
        self.y = y
        self.type = power_type
        self.radius = 15
        self.speed_y = -1.5

        if power_type == "rapid_fire":
            self.color = arcade.color.DARK_CYAN
            self.symbol = "⚡"
        elif power_type == "shield":
            self.color = arcade.color.BLUE
            self.symbol = "♡"
        else:
            self.color = arcade.color.GREEN
            self.symbol = "✚"

    def update(self, dt: float):
        self.y += self.speed_y * dt * 60

    def draw(self):
        arcade.draw_circle_filled(self.x, self.y, self.radius, self.color)
        arcade.draw_circle_outline(self.x, self.y, self.radius, arcade.color.WHITE, 2)
        arcade.draw_text(self.symbol, self.x, self.y, arcade.color.WHITE, 14, bold=True, anchor_x="center",
                         anchor_y="center")


class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        angle = random.uniform(0, 360)
        speed = random.uniform(2, 8)
        self.vx = math.cos(math.radians(angle)) * speed
        self.vy = math.sin(math.radians(angle)) * speed
        self.radius = random.uniform(2, 5)
        self.life = random.uniform(0.5, 1.2)
        self.color = color

    def update(self, dt):
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        self.life -= dt
        self.radius *= 0.95

    def draw(self):
        if self.life > 0:
            arcade.draw_circle_filled(self.x, self.y, self.radius, self.color)


class EnemyBomb:
    def __init__(self, x, y, angle):
        self.x = x
        self.y = y
        self.angle = angle
        self.speed = MINI_BOSS_BOMB_SPEED
        self.radius = 12
        self.color = arcade.color.LIME_GREEN
        self.damage = MINI_BOSS_BOMB_DAMAGE

    def update(self):
        self.x += math.cos(math.radians(self.angle)) * self.speed
        self.y += math.sin(math.radians(self.angle)) * self.speed

    def draw(self):
        arcade.draw_circle_filled(self.x, self.y, self.radius, self.color)
        arcade.draw_circle_filled(self.x, self.y, self.radius * 0.6, arcade.color.WHITE)

    def is_off_screen(self):
        return (self.x < 0 or self.x > SCREEN_WIDTH or self.y < 0 or self.y > SCREEN_HEIGHT)


class Bullet:
    def __init__(self, x, y, angle, is_enemy=False, damage=10, speed=None, is_bomb=False):
        self.x = x
        self.y = y
        self.angle = angle
        self.is_enemy = is_enemy
        self.damage = damage
        self.is_bomb = is_bomb
        self.speed = speed if speed is not None else (ENEMY_BULLET_SPEED if is_enemy else BULLET_SPEED)
        self.radius = 12 if is_bomb else (6 if is_enemy else BULLET_RADIUS)

        # 1. Define color (Fixes color crash)
        if self.is_enemy:
            if self.is_bomb:
                self.color = arcade.color.LIME_GREEN
            else:
                self.color = arcade.color.RED
        else:
            self.color = arcade.color.YELLOW

        # 2. Setup Sprite List (Fixes 'draw' crash)
        self.sprite_list = arcade.SpriteList()
        self.sprite = None
        
        tex = load_texture_safe("bullet.png")
        if tex:
            self.sprite = arcade.Sprite(scale=BULLET_SCALE)
            self.sprite.texture = tex
            self.sprite.center_x = self.x
            self.sprite.center_y = self.y
            self.sprite.angle = self.angle - 90
            self.sprite_list.append(self.sprite) # IMPORTANT: Add to list

    def update(self):
        self.x += math.cos(math.radians(self.angle)) * self.speed
        self.y += math.sin(math.radians(self.angle)) * self.speed
        if self.sprite:
            self.sprite.center_x = self.x
            self.sprite.center_y = self.y
            self.sprite.angle = self.angle - 90

    def draw(self):
        if self.sprite:
            # FIX: Draw the LIST, never the sprite directly
            self.sprite_list.draw()
        else:
            # Fallback drawing
            c = self.color
            arcade.draw_circle_filled(self.x, self.y, self.radius + 2, (255, 255, 255, 100))
            arcade.draw_circle_filled(self.x, self.y, self.radius, c)
            arcade.draw_circle_filled(self.x, self.y, max(1, self.radius * 0.4), arcade.color.WHITE)

    def is_off_screen(self):
        return (self.x < -50 or self.x > SCREEN_WIDTH + 50 or self.y < -50 or self.y > SCREEN_HEIGHT + 50)


class Boss:
    def __init__(self, level):
        self.level = level
        self.x = SCREEN_WIDTH // 2
        self.y = SCREEN_HEIGHT + 50
        self.speed = BASE_BOSS_SPEED + 0.2 * (level - 1)
        self.radius = BOSS_RADIUS
        self.max_health = BASE_BOSS_HEALTH + 100 * (level - 1)
        self.health = self.max_health
        self.angle = 270

        self.normal_shoot_cooldown = 0.0
        self.big_shoot_cooldown = 0.0
        self.ring_shoot_cooldown = 2.0

        self.damage_flash_timer = 0.0
        self.flashing = False
        self.color = arcade.color.DARK_ORANGE
        self.phase = 1

        self.texture_p1 = load_texture_safe("Boss_enemy_L1(phase1).png")
        self.texture_p2 = load_texture_safe("Boss_enemy_L1(phase2).png")

        # Setup Sprite List (Fixes 'draw' crash)
        self.sprite_list = arcade.SpriteList()
        self.sprite = None

        if self.texture_p1:
            self.sprite = arcade.Sprite(scale=BOSS_SCALE)
            self.sprite.texture = self.texture_p1
            self.sprite_list.append(self.sprite)

    def take_damage(self, amount):
        self.health -= amount
        self.damage_flash_timer = 0.1
        self.flashing = True
        return self.health <= 0

    def update(self, player_x, player_y, delta_time):
        if self.health < self.max_health * 0.5:
            self.phase = 2
            self.color = arcade.color.RED_DEVIL
            current_speed = self.speed * 1.5
            if self.sprite and self.texture_p2:
                self.sprite.texture = self.texture_p2
        else:
            self.phase = 1
            self.color = arcade.color.DARK_ORANGE
            current_speed = self.speed
            if self.sprite and self.texture_p1:
                self.sprite.texture = self.texture_p1

        dx = player_x - self.x
        dy = (player_y + 200) - self.y
        target_angle = math.degrees(math.atan2(dy, dx))

        self.x += math.cos(math.radians(target_angle)) * current_speed
        self.y += math.sin(math.radians(target_angle)) * current_speed

        shoot_dx = player_x - self.x
        shoot_dy = player_y - self.y
        self.angle = math.degrees(math.atan2(shoot_dy, shoot_dx))

        if self.sprite:
            self.sprite.center_x = self.x
            self.sprite.center_y = self.y
            self.sprite.angle = 180

        self.normal_shoot_cooldown -= delta_time
        self.big_shoot_cooldown -= delta_time
        self.ring_shoot_cooldown -= delta_time

        if self.flashing:
            self.damage_flash_timer -= delta_time
            if self.damage_flash_timer <= 0:
                self.flashing = False

    def shoot_normal(self):
        if self.normal_shoot_cooldown <= 0:
            bx = self.x + math.cos(math.radians(self.angle)) * self.radius
            by = self.y + math.sin(math.radians(self.angle)) * self.radius
            cd = 0.2 if self.phase == 2 else 0.5
            self.normal_shoot_cooldown = max(0.1, cd - 0.05 * (self.level - 1))
            damage = 20 + 5 * (self.level - 1)
            return [Bullet(bx, by, self.angle, is_enemy=True, damage=damage, speed=7)]
        return []

    def shoot_big(self):
        if self.big_shoot_cooldown <= 0:
            bx = self.x + math.cos(math.radians(self.angle)) * self.radius
            by = self.y + math.sin(math.radians(self.angle)) * self.radius
            cd = 1.5 if self.phase == 2 else 3.0
            self.big_shoot_cooldown = max(1.0, cd - 0.2 * (self.level - 1))
            damage = 50 + 10 * (self.level - 1)
            b = Bullet(bx, by, self.angle, is_enemy=True, damage=damage, speed=7)
            b.radius = 15
            return [b]
        return []

    def shoot_ring(self):
        if self.ring_shoot_cooldown <= 0:
            bullets = []
            num_bullets = 12 if self.phase == 2 else 8
            angle_step = 360 / num_bullets
            damage = 30
            for i in range(num_bullets):
                ang = i * angle_step
                bx = self.x + math.cos(math.radians(ang)) * self.radius
                by = self.y + math.sin(math.radians(ang)) * self.radius
                bullets.append(Bullet(bx, by, ang, is_enemy=True, damage=damage, speed=7))

            self.ring_shoot_cooldown = BOSS_RING_COOLDOWN
            return bullets
        return []

    def draw(self):
        if self.sprite:
            if self.flashing:
                self.sprite.color = (255, 150, 150)
            else:
                self.sprite.color = (255, 255, 255)
            # FIX: Draw the LIST
            self.sprite_list.draw()
        else:
            color = arcade.color.WHITE if self.flashing else self.color
            r = self.radius
            points = [
                (self.x, self.y + r), (self.x + r, self.y + r * 0.3),
                (self.x + r * 0.6, self.y - r), (self.x - r * 0.6, self.y - r),
                (self.x - r, self.y + r * 0.3),
            ]
            arcade.draw_polygon_filled(points, color)

        self.draw_health_bar()

    def draw_health_bar(self):
        bar_width = 220
        bar_height = 16
        pct = self.health / self.max_health
        bar_x, bar_y = self.x, self.y + self.radius + 30

        draw_rect_filled(bar_x, bar_y, bar_width, bar_height, arcade.color.RED)
        if pct > 0:
            color = arcade.color.GREEN if pct > 0.5 else (arcade.color.YELLOW if pct > 0.2 else arcade.color.RED)
            gw = bar_width * pct
            draw_rect_filled(bar_x - bar_width / 2 + gw / 2, bar_y, gw, bar_height, color)
        draw_rect_outline(bar_x, bar_y, bar_width, bar_height, arcade.color.WHITE, 2)

        p_text = " (PHASE 2)" if self.phase == 2 else " (PHASE 1)"
        arcade.draw_text(f"BOSS L{self.level}{p_text}: {int(self.health)}", bar_x, bar_y + 22, arcade.color.WHITE, 12,
                         anchor_x="center")


class Enemy:
    def __init__(self, level, is_rare=False):
        side = random.choice(["top", "right", "bottom", "left"])
        if side == "top":
            self.x, self.y = random.uniform(0, SCREEN_WIDTH), SCREEN_HEIGHT + 30
        elif side == "right":
            self.x, self.y = SCREEN_WIDTH + 30, random.uniform(0, SCREEN_HEIGHT)
        elif side == "bottom":
            self.x, self.y = random.uniform(0, SCREEN_WIDTH), -30
        else:
            self.x, self.y = -30, random.uniform(0, SCREEN_HEIGHT)

        self.speed = random.uniform(BASE_ENEMY_SPEED_MIN, BASE_ENEMY_SPEED_MAX) + (0.2 * (level - 1))
        self.angle = 0
        self.radius = BASE_ENEMY_RADIUS
        self.max_health = BASE_ENEMY_MAX_HEALTH + 10 * (level - 1)
        self.shoot_cooldown = ENEMY_SHOOT_COOLDOWN
        self.level = level
        self.is_rare = is_rare

        # Setup Sprite List (Fixes 'draw' crash)
        self.sprite_list = arcade.SpriteList()
        self.sprite = None

        if self.is_rare:
            self.enemy_type = "mini_boss"
            self.color = arcade.color.LIME_GREEN
            self.radius = BASE_ENEMY_RADIUS + 12
            self.max_health = int(self.max_health * 2.5)
            self.speed *= 0.8
            tex = load_texture_safe("green_enemy.png")
            if tex:
                self.sprite = arcade.Sprite(scale=SPRITE_SCALE)
                self.sprite.texture = tex
                self.sprite_list.append(self.sprite)
        else:
            self.enemy_type = random.choice(ENEMY_TYPES)
            if self.enemy_type == "normal":
                self.color = arcade.color.BLUE
                tex = load_texture_safe("blue_enemy.png")
                if not tex: tex = load_texture_safe("red_enemy.png")
                
                if tex:
                    self.sprite = arcade.Sprite(scale=SPRITE_SCALE)
                    self.sprite.texture = tex
                    self.sprite_list.append(self.sprite)
            elif self.enemy_type == "shooter":
                self.color = arcade.color.RED
                tex = load_texture_safe("red_enemy.png")
                if tex:
                    self.sprite = arcade.Sprite(scale=SPRITE_SCALE)
                    self.sprite.texture = tex
                    self.sprite_list.append(self.sprite)

        self.health = self.max_health

    def update(self, px, py, dt):
        dx, dy = px - self.x, py - self.y
        self.angle = math.degrees(math.atan2(dy, dx))
        self.x += math.cos(math.radians(self.angle)) * self.speed
        self.y += math.sin(math.radians(self.angle)) * self.speed

        if self.enemy_type == "shooter" or self.is_rare:
            self.shoot_cooldown -= dt

        if self.sprite:
            self.sprite.center_x = self.x
            self.sprite.center_y = self.y
            self.sprite.angle = self.angle - 90

    def shoot(self):
        if self.is_rare and self.shoot_cooldown <= 0:
            self.shoot_cooldown = ENEMY_SHOOT_COOLDOWN * 1.5
            return [Bullet(self.x, self.y, self.angle, is_enemy=True, damage=MINI_BOSS_BOMB_DAMAGE, speed=MINI_BOSS_BOMB_SPEED,
                           is_bomb=True)]

        if self.enemy_type == "shooter" and self.shoot_cooldown <= 0:
            bullets = []
            bx = self.x + math.cos(math.radians(self.angle)) * self.radius
            by = self.y + math.sin(math.radians(self.angle)) * self.radius
            bullets.append(Bullet(bx, by, self.angle, is_enemy=True))

            if self.level >= 2:
                bx2 = self.x + math.cos(math.radians(self.angle + 15)) * self.radius
                by2 = self.y + math.sin(math.radians(self.angle + 15)) * self.radius
                bullets.append(Bullet(bx2, by2, self.angle + 15, is_enemy=True))

            self.shoot_cooldown = ENEMY_SHOOT_COOLDOWN
            return bullets
        return []

    def draw(self):
        if self.sprite:
            # FIX: Draw the LIST
            self.sprite_list.draw()
        else:
            a, r = self.angle, self.radius
            if self.is_rare:
                draw_rect_filled(self.x, self.y, r * 2.2, r * 2.2, arcade.color.DARK_GREEN)
                draw_rect_filled(self.x, self.y, r * 1.4, r * 1.4, arcade.color.LIME_GREEN)
            elif self.enemy_type == "normal":
                arcade.draw_triangle_filled(
                    self.x + math.cos(math.radians(a)) * r * 1.5,
                    self.y + math.sin(math.radians(a)) * r * 1.5,
                    self.x + math.cos(math.radians(a + 150)) * r,
                    self.y + math.sin(math.radians(a + 150)) * r,
                    self.x + math.cos(math.radians(a - 150)) * r,
                    self.y + math.sin(math.radians(a - 150)) * r,
                    self.color,
                )
            elif self.enemy_type == "shooter":
                draw_rect_filled(self.x, self.y, r * 2, r * 2, self.color)

        self.draw_health_bar()

    def draw_health_bar(self):
        bw, bh = 40, 6
        pct = self.health / self.max_health
        bx, by = self.x, self.y + self.radius + 10

        draw_rect_filled(bx, by, bw, bh, arcade.color.RED)
        if pct > 0:
            gw = bw * pct
            draw_rect_filled(bx - bw / 2 + gw / 2, by, gw, bh, arcade.color.GREEN)
        draw_rect_outline(bx, by, bw, bh, arcade.color.WHITE, 1)

    def is_off_screen(self):
        return (
                self.x < -60
                or self.x > SCREEN_WIDTH + 60
                or self.y < -60
                or self.y > SCREEN_HEIGHT + 60
        )


# ---------------- GAME WINDOW ---------------- #
class GameWindow(arcade.Window):
    def __init__(self):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)
        self.set_vsync(True)

        # Background
        self.background_list = arcade.SpriteList()
        try:
            bg_sprite = arcade.Sprite("Space_bg.jpg")
            bg_sprite.center_x = SCREEN_WIDTH // 2
            bg_sprite.center_y = SCREEN_HEIGHT // 2
            bg_sprite.width = SCREEN_WIDTH
            bg_sprite.height = SCREEN_HEIGHT
            self.background_list.append(bg_sprite)
        except Exception:
            arcade.set_background_color(arcade.color.BLACK)

        # Sounds
        self.snd_shoot = load_sound_safe("shoot.wav") or load_sound_safe("laser.wav")
        self.snd_enemy_die = load_sound_safe("hit.wav") or load_sound_safe("destroy.wav")
        self.snd_boss_spawn = load_sound_safe("boss_spawn.wav")
        self.snd_powerup = load_sound_safe("powerup.wav")
        self.snd_hit = load_sound_safe("hit.wav")
        self.snd_game_over = load_sound_safe("game_over.wav")
        self.music = load_sound_safe("background_music.mp3")

        self.music_player = None
        self.master_volume = 0.6
        self.difficulty_names = ["Easy", "Normal", "Hard"]
        self.difficulty_index = 1
        self.update_difficulty_factors()

        self.state = "start"
        self.reset_game_variables(full_reset=True)
        self.start_music()

        # Player sprite
        self.player_list = arcade.SpriteList()
        self.player_sprite = None
        player_tex = load_texture_safe("player.png") or load_texture_safe("player_ship.png") or load_texture_safe("blue_enemy.png")
        if player_tex:
            self.player_sprite = arcade.Sprite(scale=PLAYER_SCALE)
            self.player_sprite.texture = player_tex
            self.player_list.append(self.player_sprite)

    def update_difficulty_factors(self):
        name = self.difficulty_names[self.difficulty_index]
        self.difficulty_name = name
        if name == "Easy":
            self.speed_factor = 0.9
            self.damage_factor = 0.8
            self.spawn_factor = 1.4
        elif name == "Hard":
            self.speed_factor = 1.2
            self.damage_factor = 1.3
            self.spawn_factor = 0.7
        else:
            self.speed_factor = 1.0
            self.damage_factor = 1.0
            self.spawn_factor = 1.0

    def start_music(self):
        if self.music is not None:
            try:
                self.music_player = arcade.play_sound(self.music, volume=self.master_volume, loop=True)
            except Exception:
                pass

    def update_music_volume(self):
        if self.music_player is not None:
            try:
                self.music_player.volume = self.master_volume
            except Exception:
                pass

    def play_sound(self, sound, volume_scale=1.0):
        if sound is not None:
            volume = max(0.0, min(1.0, self.master_volume * volume_scale))
            arcade.play_sound(sound, volume=volume)

    def reset_game_variables(self, full_reset=False):
        self.player_x = SCREEN_WIDTH // 2
        self.player_y = SCREEN_HEIGHT // 2
        self.player_angle = 0
        self.player_radius = PLAYER_RADIUS

        self.player_health = PLAYER_MAX_HEALTH
        self.player_displayed_health = PLAYER_MAX_HEALTH

        self.keys_pressed = set()

        self.bullets = []
        self.enemy_bullets = []
        self.boss_bullets = []
        self.enemies = []
        self.powerups = []
        self.particles = []

        self.boss = None

        if full_reset:
            self.level = 1
            self.score = 0
            self.next_boss_score = 100
            self.total_time = 0.0

        self.boss_alert_timer = 0.0
        self.shoot_cooldown = 0.0
        self.shoot_delay = PLAYER_SHOOT_COOLDOWN
        self.rapid_fire_timer = 0.0
        self.shield_timer = 0.0
        self.enemy_spawn_timer = 0.0
        self.game_over_timer = 0.0

    def spawn_particles(self, x, y, color, count):
        for _ in range(count):
            self.particles.append(Particle(x, y, color))

    def damage_player(self, amount):
        if self.shield_timer > 0:
            return
        amount *= self.damage_factor
        self.player_health -= amount
        self.play_sound(self.snd_hit, volume_scale=0.8)

        if self.player_health <= 0:
            self.player_health = 0
            self.state = "game_over"
            self.game_over_timer = 0.0
            self.play_sound(self.snd_game_over, volume_scale=1.0)
            self.spawn_particles(self.player_x, self.player_y, arcade.color.WHITE, 60)
            self.spawn_particles(self.player_x, self.player_y, arcade.color.ORANGE_RED, 40)
            self.spawn_particles(self.player_x, self.player_y, arcade.color.YELLOW, 30)

    # ---------- DRAW ---------- #
    def draw_player_health_bar(self):
        bar_x = 110
        bar_y = SCREEN_HEIGHT - 30
        bar_width = 200
        bar_height = 20

        draw_rect_filled(bar_x, bar_y, bar_width, bar_height, arcade.color.BLACK)

        display_pct = self.player_displayed_health / PLAYER_MAX_HEALTH
        if display_pct > 0:
            d_width = bar_width * display_pct
            draw_rect_filled(bar_x - bar_width / 2 + d_width / 2, bar_y, d_width, bar_height, arcade.color.YELLOW)

        pct = self.player_health / PLAYER_MAX_HEALTH
        if pct > 0:
            h_width = bar_width * pct
            draw_rect_filled(bar_x - bar_width / 2 + h_width / 2, bar_y, h_width, bar_height, arcade.color.RED)

        draw_rect_outline(bar_x, bar_y, bar_width, bar_height, arcade.color.WHITE, 2)
        arcade.draw_text(f"HP: {int(self.player_health)}", bar_x, bar_y - 5, arcade.color.WHITE, 12, anchor_x="center",
                         bold=True)

    def on_draw(self):
        self.clear()
        if self.state == "start":
            self.background_list.draw()
            self.draw_start_screen()
            return
        if self.state == "settings":
            self.background_list.draw()
            self.draw_settings()
            return

        self.background_list.draw()
        self.draw_world()

        if self.state == "paused":
            draw_rect_filled(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, 150))
            draw_text_shadow("PAUSED", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 20, arcade.color.YELLOW, 40, anchor_x="center",
                             bold=True)
            self.draw_player_health_bar()
            return

        if self.state == "game_over":
            fade_delay = 0.5
            fade_duration = 1.0
            if self.game_over_timer > fade_delay:
                alpha = int(((self.game_over_timer - fade_delay) / fade_duration) * 255)
                alpha = max(0, min(255, alpha))
                draw_rect_filled(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, alpha))
            for p in self.particles:
                p.draw()
            text_delay = 1.2
            if self.game_over_timer > text_delay:
                text_time = self.game_over_timer - text_delay
                scale = min(1.0, text_time * 4)
                pulse = math.sin(self.total_time * 8) * 5
                final_size = int((50 + pulse) * scale)
                game_over_size = int(50 * scale)
                final_size = max(1, final_size)
                game_over_size = max(1, game_over_size)
                draw_text_shadow("GAME OVER", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 60, arcade.color.RED, game_over_size,
                                 anchor_x="center", bold=True)
                draw_text_shadow("TRY AGAIN LOSER!", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2, arcade.color.RED_ORANGE,
                                 final_size, anchor_x="center", bold=True)
                if scale >= 0.8:
                    draw_text_shadow("Press R to crawl back in", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 130,
                                     arcade.color.WHITE, 18, anchor_x="center")
                    arcade.draw_text(f"Final Score: {self.score}", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 60,
                                     arcade.color.YELLOW, 22, anchor_x="center")
                    minutes = int(self.total_time) // 60
                    seconds = int(self.total_time) % 60
                    arcade.draw_text(f"Time Survived: {minutes:02d}:{seconds:02d}", SCREEN_WIDTH // 2,
                                     SCREEN_HEIGHT // 2 - 90, arcade.color.CYAN, 18, anchor_x="center")
            return

        self.draw_player_health_bar()
        arcade.draw_text(f"Score: {self.score}", 10, SCREEN_HEIGHT - 65, arcade.color.YELLOW, 16)
        arcade.draw_text(f"Level: {self.level}", 10, SCREEN_HEIGHT - 85, arcade.color.CYAN, 16)
        minutes = int(self.total_time) // 60
        seconds = int(self.total_time) % 60
        arcade.draw_text(f"Time: {minutes:02d}:{seconds:02d}", 10, SCREEN_HEIGHT - 105, arcade.color.LIGHT_GRAY, 16)

        hy = SCREEN_HEIGHT - 135
        if self.rapid_fire_timer > 0:
            arcade.draw_text(f"Rapid Fire: {self.rapid_fire_timer:.1f}s", 10, hy, arcade.color.CYAN, 14)
            hy -= 20
        if self.shield_timer > 0:
            arcade.draw_text(f"Shield: {self.shield_timer:.1f}s", 10, hy, arcade.color.BLUE, 14)

    def draw_start_screen(self):
        draw_text_shadow("SPACE GAME", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 50, arcade.color.CYAN, 60, anchor_x="center",
                         bold=True)
        draw_text_shadow("Press ENTER to Start", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 20, arcade.color.WHITE, 24,
                         anchor_x="center")
        draw_text_shadow("Press ESC for Settings   |   'C' to Pause   |   'V' to Resume", SCREEN_WIDTH // 2,
                         SCREEN_HEIGHT // 2 - 55, arcade.color.LIGHT_GRAY, 16, anchor_x="center")

    def draw_settings(self):
        draw_text_shadow("SETTINGS", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 80, arcade.color.CYAN, 40, anchor_x="center",
                         bold=True)
        vol_percent = int(self.master_volume * 100)
        draw_text_shadow(f"Volume: {vol_percent}%", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 20, arcade.color.WHITE, 20,
                         anchor_x="center")
        draw_text_shadow(f"Difficulty: {self.difficulty_name}", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 20,
                         arcade.color.WHITE, 20, anchor_x="center")
        draw_text_shadow("UP/DOWN: Volume     LEFT/RIGHT: Difficulty", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 70,
                         arcade.color.LIGHT_GRAY, 14, anchor_x="center")
        draw_text_shadow("ENTER or ESC: Back", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 95, arcade.color.LIGHT_GRAY, 14,
                         anchor_x="center")

    def draw_world(self):
        if self.player_health > 0:
            if self.player_sprite:
                self.player_sprite.center_x = self.player_x
                self.player_sprite.center_y = self.player_y
                self.player_sprite.angle = self.player_angle - 90
                # FIX: Draw LIST
                self.player_list.draw()
            else:
                a, r = self.player_angle, self.player_radius
                nose_x = self.player_x + math.cos(math.radians(a)) * r * 1.5
                nose_y = self.player_y + math.sin(math.radians(a)) * r * 1.5
                left_x = self.player_x + math.cos(math.radians(a + 150)) * r
                left_y = self.player_y + math.sin(math.radians(a + 150)) * r
                right_x = self.player_x + math.cos(math.radians(a - 150)) * r
                right_y = self.player_y + math.sin(math.radians(a - 150)) * r
                arcade.draw_triangle_filled(nose_x, nose_y, left_x, left_y, right_x, right_y, arcade.color.WHITE)
            if self.shield_timer > 0:
                arcade.draw_circle_outline(self.player_x, self.player_y, self.player_radius + 8, arcade.color.CYAN, 3)

        for b in self.bullets:
            b.draw()
        for eb in self.enemy_bullets:
            eb.draw()
        for bb in self.boss_bullets:
            bb.draw()
        for e in self.enemies:
            e.draw()
        for pwr in self.powerups:
            pwr.draw()
        for p in self.particles:
            p.draw()

        if self.boss:
            self.boss.draw()
            if int(self.total_time * 4) % 2 == 0 and self.boss_alert_timer > 0:
                arcade.draw_text("BOSS ALERT!", SCREEN_WIDTH // 2, SCREEN_HEIGHT - 50, arcade.color.RED, 26,
                                 anchor_x="center", bold=True)

    def on_update(self, dt):
        if self.player_displayed_health > self.player_health:
            self.player_displayed_health -= 60 * dt
            if self.player_displayed_health < self.player_health:
                self.player_displayed_health = self.player_health
        elif self.player_displayed_health < self.player_health:
            self.player_displayed_health = self.player_health

        if self.state != "playing":
            if self.state == "game_over":
                self.game_over_timer += dt
                for p in self.particles[:]:
                    p.update(dt)
                    if p.life <= 0:
                        self.particles.remove(p)
            return

        self.total_time += dt

        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= dt
        if self.boss_alert_timer > 0:
            self.boss_alert_timer -= dt
        if self.rapid_fire_timer > 0:
            self.rapid_fire_timer -= dt
            if self.rapid_fire_timer <= 0:
                self.rapid_fire_timer = 0
                self.shoot_delay = PLAYER_SHOOT_COOLDOWN
        if self.shield_timer > 0:
            self.shield_timer -= dt
            if self.shield_timer <= 0:
                self.shield_timer = 0

        if self.boss is None and self.score >= self.next_boss_score:
            self.boss = Boss(self.level)
            self.boss.speed *= self.speed_factor
            self.enemies.clear()
            self.boss_alert_timer = BOSS_ALERT_DURATION
            self.play_sound(self.snd_boss_spawn, volume_scale=1.0)

        if self.boss is None:
            self.enemy_spawn_timer += dt
            base = BASE_ENEMY_SPAWN_RATE / (1 + 0.1 * (self.level - 1))
            spawn_rate = base * self.spawn_factor
            if self.enemy_spawn_timer >= spawn_rate:
                is_rare = (random.randint(1, 10) == 1)
                enemy = Enemy(self.level, is_rare=is_rare)
                enemy.speed *= self.speed_factor
                self.enemies.append(enemy)
                self.enemy_spawn_timer = 0.0

        change_x, change_y = 0, 0
        if arcade.key.W in self.keys_pressed:
            change_y += 1
        if arcade.key.S in self.keys_pressed:
            change_y -= 1
        if arcade.key.A in self.keys_pressed:
            change_x -= 1
        if arcade.key.D in self.keys_pressed:
            change_x += 1

        if change_x != 0 or change_y != 0:
            length = math.hypot(change_x, change_y)
            change_x /= length
            change_y /= length
            self.player_x += change_x * PLAYER_SPEED * dt * 60
            self.player_y += change_y * PLAYER_SPEED * dt * 60

        self.player_x = max(20, min(SCREEN_WIDTH - 20, self.player_x))
        self.player_y = max(20, min(SCREEN_HEIGHT - 20, self.player_y))

        for p in self.particles[:]:
            p.update(dt)
            if p.life <= 0:
                self.particles.remove(p)

        for pwr in self.powerups[:]:
            pwr.update(dt)
            if math.hypot(pwr.x - self.player_x, pwr.y - self.player_y) < pwr.radius + 20:
                self.spawn_particles(pwr.x, pwr.y, pwr.color, 20)
                self.play_sound(self.snd_powerup, volume_scale=0.9)
                if pwr.type == "rapid_fire":
                    self.rapid_fire_timer = POWERUP_DURATION
                    self.shoot_delay = PLAYER_SHOOT_COOLDOWN / 3
                elif pwr.type == "shield":
                    self.shield_timer = POWERUP_DURATION
                else:
                    self.player_health = min(PLAYER_MAX_HEALTH, self.player_health + 25)
                self.powerups.remove(pwr)
            elif pwr.y < -20:
                self.powerups.remove(pwr)

        for b in self.bullets[:]:
            b.update()
            if b.is_off_screen():
                self.bullets.remove(b)

        for eb in self.enemy_bullets[:]:
            eb.update()
            if math.hypot(eb.x - self.player_x, eb.y - self.player_y) < eb.radius + 20:
                if isinstance(eb, EnemyBomb):
                    self.spawn_particles(self.player_x, self.player_y, arcade.color.LIME_GREEN, 30)
                    self.spawn_particles(self.player_x, self.player_y, arcade.color.YELLOW, 20)
                    self.damage_player(eb.damage)
                else:
                    self.spawn_particles(self.player_x, self.player_y, arcade.color.RED_ORANGE, 10)
                    self.damage_player(eb.damage)
                self.enemy_bullets.remove(eb)
            elif eb.is_off_screen():
                self.enemy_bullets.remove(eb)

        if self.boss:
            self.boss.update(self.player_x, self.player_y, dt)
            for nb in self.boss.shoot_normal():
                self.boss_bullets.append(nb)
            for bb in self.boss.shoot_big():
                self.boss_bullets.append(bb)
            for rb in self.boss.shoot_ring():
                self.boss_bullets.append(rb)

            for b in self.bullets[:]:
                if math.hypot(self.boss.x - b.x, self.boss.y - b.y) < self.boss.radius + b.radius:
                    self.spawn_particles(b.x, b.y, arcade.color.YELLOW, 15)
                    self.bullets.remove(b)
                    if self.boss.take_damage(10):
                        self.spawn_particles(self.boss.x, self.boss.y, arcade.color.ORANGE, 60)
                        self.play_sound(self.snd_enemy_die, volume_scale=1.0)
                        self.boss = None
                        self.score += 500
                        self.level += 1
                        self.next_boss_score = self.score + 500
                    break

            if self.boss and math.hypot(self.boss.x - self.player_x, self.boss.y - self.player_y) < self.boss.radius + 20:
                self.damage_player(1)
                self.spawn_particles(self.player_x, self.player_y, arcade.color.RED, 5)

        for bb in self.boss_bullets[:]:
            bb.update()
            if math.hypot(bb.x - self.player_x, bb.y - self.player_y) < bb.radius + 20:
                self.damage_player(bb.damage)
                self.spawn_particles(self.player_x, self.player_y, arcade.color.RED_ORANGE, 10)
                self.boss_bullets.remove(bb)
            elif bb.is_off_screen():
                self.boss_bullets.remove(bb)

        for e in self.enemies[:]:
            e.update(self.player_x, self.player_y, dt)
            bullets = e.shoot()
            for bullet in bullets:
                self.enemy_bullets.append(bullet)

            if math.hypot(e.x - self.player_x, e.y - self.player_y) < e.radius + 20:
                if e.is_rare:
                    self.damage_player(MINI_BOSS_COLLISION_DAMAGE)
                    self.spawn_particles(self.player_x, self.player_y, arcade.color.LIME_GREEN, 40)
                    self.spawn_particles(self.player_x, self.player_y, arcade.color.WHITE, 20)
                else:
                    self.damage_player(ENEMY_COLLISION_DAMAGE)
                    self.spawn_particles(self.player_x, self.player_y, e.color, 12)
                self.enemies.remove(e)
                continue

            for b in self.bullets[:]:
                if math.hypot(e.x - b.x, e.y - b.y) < e.radius + 4:
                    e.health -= ENEMY_BULLET_DAMAGE
                    self.spawn_particles(b.x, b.y, arcade.color.YELLOW, 10)
                    self.bullets.remove(b)
                    if e.health <= 0:
                        self.spawn_particles(e.x, e.y, e.color, 20)
                        self.spawn_particles(e.x, e.y, arcade.color.YELLOW, 10)
                        self.play_sound(self.snd_enemy_die, volume_scale=0.9)
                        if random.random() < POWERUP_DROP_CHANCE:
                            self.powerups.append(PowerUp(e.x, e.y, random.choice(["rapid_fire", "shield", "heal"])))
                        self.enemies.remove(e)
                        self.score += 10 + (20 if e.is_rare else 0)
                    break

            if e.is_off_screen() and e in self.enemies:
                self.enemies.remove(e)

        if arcade.key.SPACE in self.keys_pressed:
            self.shoot()

    def shoot(self):
        if self.shoot_cooldown <= 0:
            bx = self.player_x + math.cos(math.radians(self.player_angle)) * 20
            by = self.player_y + math.sin(math.radians(self.player_angle)) * 20
            self.bullets.append(Bullet(bx, by, self.player_angle))
            self.shoot_cooldown = self.shoot_delay
            self.play_sound(self.snd_shoot, volume_scale=0.7)

    def on_mouse_press(self, x, y, button, modifiers):
        pass

    def on_key_press(self, key, modifiers):
        if self.state == "start":
            if key == arcade.key.ENTER:
                self.reset_game_variables(full_reset=True)
                self.state = "playing"
            elif key == arcade.key.ESCAPE:
                self.state = "settings"
            return

        if self.state == "settings":
            if key == arcade.key.UP:
                self.master_volume = min(1.0, self.master_volume + 0.05)
                self.update_music_volume()
            elif key == arcade.key.DOWN:
                self.master_volume = max(0.0, self.master_volume - 0.05)
                self.update_music_volume()
            elif key == arcade.key.LEFT:
                self.difficulty_index = (self.difficulty_index - 1) % len(self.difficulty_names)
                self.update_difficulty_factors()
            elif key == arcade.key.RIGHT:
                self.difficulty_index = (self.difficulty_index + 1) % len(self.difficulty_names)
                self.update_difficulty_factors()
            elif key in (arcade.key.ENTER, arcade.key.ESCAPE):
                self.state = "start"
            return

        if key == arcade.key.C and self.state == "playing":
            self.state = "paused"
        elif key == arcade.key.V and self.state == "paused":
            self.state = "playing"

        if self.state == "game_over" and key == arcade.key.R:
            self.reset_game_variables(full_reset=True)
            self.state = "playing"
            return

        if self.state == "playing":
            self.keys_pressed.add(key)

    def on_key_release(self, key, modifiers):
        if key in self.keys_pressed:
            self.keys_pressed.remove(key)

    def on_mouse_motion(self, x, y, dx, dy):
        if self.state in ("playing", "paused"):
            self.player_angle = math.degrees(math.atan2(y - self.player_y, x - self.player_x))


def main():
    GameWindow()
    arcade.run()


if __name__ == "__main__":
    main()


