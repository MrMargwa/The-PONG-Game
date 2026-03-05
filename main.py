import sys
import math
import random
import pygame

VERSION = "1.0"
WINDOW_TITLE = "Pong Game"

# -------------------------------
# Game Variabelen
# -------------------------------
SCREEN_WIDTH = 1200
SCREEN_HEIGHT = 720

PADDLE_WIDTH = 20
PADDLE_HEIGHT = 100
SMALL_PADDLE_HEIGHT = 60
SHRINK_POWERUP_HEIGHT = 50
SUDDEN_DEATH_PADDLE_HEIGHT = 70

FPS = 60

SPEED = 8
MAX_SPEED = 20
BOUNCES_PER_SPEED_UP = 5
SPEED_INCREMENT = 2
MAX_BOUNCE_ANGLE = math.radians(65)
PADDLE_SPIN_FACTOR = 0.35
MIN_VERTICAL_FACTOR = 0.08
SHRINK_SCORE = 5
WIN_SCORE = 10
SUDDEN_DEATH_SCORE = 9

POWERUP_SIZE = 26
POWERUP_SPAWN_MIN_MS = 9000
POWERUP_SPAWN_MAX_MS = 14000
SHRINK_POWERUP_DURATION_MS = 5000
DECOY_HITS_TO_LIVE = 5

POWERUP_DECOY = "decoy"
POWERUP_SHRINK = "shrink"

# Paddle Colors
RED = (200, 50, 50)
BLUE = (50, 50, 200)
WHITE = (255, 255, 255)
BG_COLOR = (33, 33, 33)
BTN_COLOR = (70, 70, 70)
BTN_HOVER = (110, 110, 110)
CENTER_LINE_COLOR = (170, 170, 170)
CENTER_LINE_WIDTH = 4
CENTER_SEGMENT_HEIGHT = 22
CENTER_SEGMENT_GAP = 16
YELLOW = (240, 210, 70)
CYAN = (80, 220, 230)

STATE_MAIN_MENU = "main_menu"
STATE_COUNTDOWN = "countdown"
STATE_PLAYING = "playing"
STATE_PAUSED = "paused"
STATE_INGAME_MENU = "ingame_menu"
STATE_GAME_OVER = "game_over"


# -----------------------------
# Ball Class
# -----------------------------

class Ball(pygame.sprite.Sprite):
    def __init__(self, vector):
        super().__init__()

        self.radius = 10
        self.image = pygame.Surface((self.radius * 2, self.radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(
            self.image,
            (255, 255, 255),
            (self.radius, self.radius),
            self.radius,
        )

        self.rect = self.image.get_rect()
        self.area = pygame.display.get_surface().get_rect()
        self.vector = vector
        self.hit = False
        self.bounces = 0
        self.last_hitter = None

        self.rect.center = self.area.center

    @staticmethod
    def _clamp(value, minimum, maximum):
        return max(minimum, min(maximum, value))

    def _get_bounce_angle(self, paddle, direction_sign):
        # Combine hit position + paddle movement for tactical control.
        hit_offset = (self.rect.centery - paddle.rect.centery) / (paddle.height / 2)
        move_factor = 0
        if paddle.speed:
            move_factor = (paddle.movepos / paddle.speed) * PADDLE_SPIN_FACTOR

        vertical_factor = self._clamp(hit_offset + move_factor, -1, 1)
        if abs(vertical_factor) < MIN_VERTICAL_FACTOR:
            vertical_factor = random.choice([-MIN_VERTICAL_FACTOR, MIN_VERTICAL_FACTOR])

        if direction_sign > 0:
            return vertical_factor * MAX_BOUNCE_ANGLE
        return math.pi - (vertical_factor * MAX_BOUNCE_ANGLE)

    def reset(self, direction: int):
        speed = SPEED
        base_angle = random.uniform(-1.0, 1.0)
        angle = base_angle if direction > 0 else math.pi - base_angle
        self.vector = (angle, speed)
        self.rect.center = self.area.center
        self.bounces = 0
        self.hit = False
        self.last_hitter = None

    def _handle_paddle_collision(self, paddle, direction_sign, speed):
        angle, _ = self.vector
        angle = self._get_bounce_angle(paddle, direction_sign=direction_sign)
        self.bounces += 1
        if self.bounces % BOUNCES_PER_SPEED_UP == 0:
            speed = min(MAX_SPEED, speed + SPEED_INCREMENT)
        return angle, speed

    def update(self, left_paddle, right_paddle):
        angle, speed = self.vector
        dx = speed * math.cos(angle)
        dy = speed * math.sin(angle)

        newpos = self.rect.move(dx, dy)

        # Top/bottom collision
        if newpos.top <= 0 or newpos.bottom >= self.area.height:
            angle = -angle

        # Paddle collision
        if newpos.colliderect(left_paddle.rect) and not self.hit:
            angle, speed = self._handle_paddle_collision(left_paddle, direction_sign=1, speed=speed)
            self.hit = True
            self.last_hitter = "left"
        elif newpos.colliderect(right_paddle.rect) and not self.hit:
            angle, speed = self._handle_paddle_collision(right_paddle, direction_sign=-1, speed=speed)
            self.hit = True
            self.last_hitter = "right"
        elif self.hit:
            self.hit = False

        self.vector = (angle, speed)
        self.rect = self.rect.move(
            speed * math.cos(angle),
            speed * math.sin(angle),
        )


# -----------------------------
# Paddle Class
# -----------------------------

class Paddle(pygame.sprite.Sprite):
    def __init__(self, side: str, color):
        super().__init__()

        self.width = PADDLE_WIDTH
        self.height = PADDLE_HEIGHT

        self.color = color
        self.image = pygame.Surface((self.width, self.height))

        self.image.fill(self.color)

        self.rect = self.image.get_rect()
        self.area = pygame.display.get_surface().get_rect()

        self.speed = 8
        self.movepos = 0
        self.side = side
        self.reinit()

    def reinit(self):
        if self.side == "left":
            self.rect.midleft = (10, self.area.centery)
        else:
            self.rect.midright = (self.area.width - 10, self.area.centery)

    def update(self):
        newpos = self.rect.move(0, self.movepos)

        if newpos.top >= 0 and newpos.bottom <= self.area.height:
            self.rect = newpos

    def moveup(self):
        self.movepos = -self.speed

    def movedown(self):
        self.movepos = self.speed

    def stop(self):
        self.movepos = 0

    def set_height(self, new_height: int):
        if new_height == self.height:
            return

        current_center = self.rect.center
        self.height = new_height
        self.image = pygame.Surface((self.width, self.height))
        self.image.fill(self.color)
        self.rect = self.image.get_rect(center=current_center)

        if self.rect.top < 0:
            self.rect.top = 0
        if self.rect.bottom > self.area.height:
            self.rect.bottom = self.area.height


class DecoyBall(pygame.sprite.Sprite):
    def __init__(self, area_rect):
        super().__init__()

        self.radius = 8
        self.image = pygame.Surface((self.radius * 2, self.radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(self.image, YELLOW, (self.radius, self.radius), self.radius)

        self.rect = self.image.get_rect()
        self.area = area_rect
        self.vector = (0.0, SPEED + 1)
        self.hit = False
        self.paddle_hits = 0
        self.active = False

    def activate(self, center_pos):
        angle = random.uniform(-0.9, 0.9)
        self.vector = (angle, SPEED + 1)
        self.rect.center = center_pos
        self.paddle_hits = 0
        self.hit = False
        self.active = True

    def deactivate(self):
        self.active = False
        self.paddle_hits = 0
        self.hit = False

    def update(self, left_paddle, right_paddle):
        if not self.active:
            return

        angle, speed = self.vector
        dx = speed * math.cos(angle)
        dy = speed * math.sin(angle)
        newpos = self.rect.move(dx, dy)

        if newpos.top <= 0 or newpos.bottom >= self.area.height:
            angle = -angle

        if newpos.colliderect(left_paddle.rect) and not self.hit:
            angle = math.pi - angle + random.uniform(-0.2, 0.2)
            self.paddle_hits += 1
            self.hit = True
        elif newpos.colliderect(right_paddle.rect) and not self.hit:
            angle = math.pi - angle + random.uniform(-0.2, 0.2)
            self.paddle_hits += 1
            self.hit = True
        elif self.hit:
            self.hit = False

        self.vector = (angle, speed)
        self.rect = self.rect.move(speed * math.cos(angle), speed * math.sin(angle))

        if self.paddle_hits >= DECOY_HITS_TO_LIVE:
            self.deactivate()


def update_paddle_sizes(
    score1,
    score2,
    player1_obj,
    player2_obj,
    shrink_left_active=False,
    shrink_right_active=False,
    sudden_death_active=False,
):
    if sudden_death_active:
        player1_obj.set_height(SUDDEN_DEATH_PADDLE_HEIGHT)
        player2_obj.set_height(SUDDEN_DEATH_PADDLE_HEIGHT)
        return

    left_base = SMALL_PADDLE_HEIGHT if score1 >= SHRINK_SCORE else PADDLE_HEIGHT
    right_base = SMALL_PADDLE_HEIGHT if score2 >= SHRINK_SCORE else PADDLE_HEIGHT

    player1_obj.set_height(SHRINK_POWERUP_HEIGHT if shrink_left_active else left_base)
    player2_obj.set_height(SHRINK_POWERUP_HEIGHT if shrink_right_active else right_base)


def reset_round(ball, player1_obj, player2_obj):
    player1_obj.reinit()
    player2_obj.reinit()
    direction = random.choice([-1, 1])
    ball.reset(direction=direction)


def draw_center_text(surface, text, font, y, color=WHITE):
    text_surf = font.render(text, True, color)
    text_rect = text_surf.get_rect(center=(surface.get_width() // 2, y))
    surface.blit(text_surf, text_rect)


def draw_button(surface, rect, text, font, mouse_pos):
    is_hovered = rect.collidepoint(mouse_pos)
    pygame.draw.rect(surface, BTN_HOVER if is_hovered else BTN_COLOR, rect, border_radius=10)
    pygame.draw.rect(surface, WHITE, rect, width=2, border_radius=10)
    text_surf = font.render(text, True, WHITE)
    text_rect = text_surf.get_rect(center=rect.center)
    surface.blit(text_surf, text_rect)


def draw_center_line(surface):
    center_x = surface.get_width() // 2
    y = 0
    while y < surface.get_height():
        pygame.draw.line(
            surface,
            CENTER_LINE_COLOR,
            (center_x, y),
            (center_x, min(y + CENTER_SEGMENT_HEIGHT, surface.get_height())),
            CENTER_LINE_WIDTH,
        )
        y += CENTER_SEGMENT_HEIGHT + CENTER_SEGMENT_GAP


def draw_powerup(surface, powerup_rect, powerup_type, font):
    if powerup_rect is None:
        return

    if powerup_type == POWERUP_DECOY:
        color = YELLOW
        label = "D"
    else:
        color = CYAN
        label = "S"

    pygame.draw.ellipse(surface, color, powerup_rect)
    pygame.draw.ellipse(surface, WHITE, powerup_rect, width=2)
    text_surf = font.render(label, True, BG_COLOR)
    text_rect = text_surf.get_rect(center=powerup_rect.center)
    surface.blit(text_surf, text_rect)


# -----------------------------
# Main Game
# -----------------------------

def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.FULLSCREEN)
    pygame.display.set_caption(WINDOW_TITLE)

    background = pygame.Surface(screen.get_size())
    background.fill(BG_COLOR)

    player1 = Paddle("left", RED)
    player2 = Paddle("right", BLUE)

    ball = Ball((0, SPEED))

    playersprites = pygame.sprite.Group(player1, player2)
    ballsprite = pygame.sprite.Group(ball)

    score_font = pygame.font.Font(None, 45)
    title_font = pygame.font.Font(None, 96)
    menu_font = pygame.font.Font(None, 56)
    info_font = pygame.font.Font(None, 36)

    score1 = 0
    score2 = 0
    winner_name = ""
    winner_color = WHITE
    sudden_death_active = False
    sudden_death_text_until = 0

    game_state = STATE_MAIN_MENU

    countdown_steps = ["3", "2", "1", "Begin!"]
    countdown_index = 0
    countdown_start_ticks = 0
    countdown_step_ms = 900

    button_w = 280
    button_h = 80
    screen_w = screen.get_width()
    screen_h = screen.get_height()

    title_y = screen_h // 3
    first_button_y = title_y + 70
    second_button_y = first_button_y + button_h + 20

    start_button = pygame.Rect((screen_w - button_w) // 2, first_button_y, button_w, button_h)
    exit_button = pygame.Rect((screen_w - button_w) // 2, second_button_y, button_w, button_h)
    continue_button = pygame.Rect((screen_w - button_w) // 2, first_button_y, button_w, button_h)
    back_to_menu_button = pygame.Rect((screen_w - button_w) // 2, second_button_y, button_w, button_h)

    game_over_first_button_y = title_y + 190
    game_over_second_button_y = game_over_first_button_y + button_h + 20
    game_over_start_button = pygame.Rect((screen_w - button_w) // 2, game_over_first_button_y, button_w, button_h)
    game_over_exit_button = pygame.Rect((screen_w - button_w) // 2, game_over_second_button_y, button_w, button_h)

    decoy_ball = DecoyBall(screen.get_rect())
    powerup_font = pygame.font.Font(None, 28)

    powerup_rect = None
    powerup_type = None
    shrink_left_until = 0
    shrink_right_until = 0
    next_powerup_spawn_at = pygame.time.get_ticks() + random.randint(POWERUP_SPAWN_MIN_MS, POWERUP_SPAWN_MAX_MS)

    def schedule_next_powerup(now_ticks):
        nonlocal next_powerup_spawn_at
        next_powerup_spawn_at = now_ticks + random.randint(POWERUP_SPAWN_MIN_MS, POWERUP_SPAWN_MAX_MS)

    def spawn_powerup():
        nonlocal powerup_rect, powerup_type

        powerup_type = random.choice([POWERUP_DECOY, POWERUP_SHRINK])
        x = random.randint(screen_w // 4, (screen_w * 3) // 4)
        y = random.randint(80, screen_h - 80)
        powerup_rect = pygame.Rect(0, 0, POWERUP_SIZE, POWERUP_SIZE)
        powerup_rect.center = (x, y)

    def begin_match():
        nonlocal score1, score2, winner_name, winner_color
        nonlocal game_state, countdown_index, countdown_start_ticks
        nonlocal sudden_death_active, sudden_death_text_until
        nonlocal powerup_rect, powerup_type, shrink_left_until, shrink_right_until

        score1 = 0
        score2 = 0
        winner_name = ""
        winner_color = WHITE
        sudden_death_active = False
        sudden_death_text_until = 0
        shrink_left_until = 0
        shrink_right_until = 0
        powerup_rect = None
        powerup_type = None
        decoy_ball.deactivate()
        schedule_next_powerup(pygame.time.get_ticks())

        update_paddle_sizes(score1, score2, player1, player2)
        player1.stop()
        player2.stop()
        reset_round(ball, player1, player2)
        countdown_index = 0
        countdown_start_ticks = pygame.time.get_ticks()
        game_state = STATE_COUNTDOWN

    def get_powerup_owner(ball_obj):
        if ball_obj.last_hitter in ("left", "right"):
            return ball_obj.last_hitter

        angle, _ = ball_obj.vector
        return "left" if math.cos(angle) > 0 else "right"

    clock = pygame.time.Clock()
    running = True

    while running:
        clock.tick(FPS)
        mouse_pos = pygame.mouse.get_pos()
        now_ticks = pygame.time.get_ticks()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if game_state == STATE_PLAYING:
                        game_state = STATE_INGAME_MENU
                    elif game_state in (STATE_PAUSED, STATE_INGAME_MENU):
                        game_state = STATE_PLAYING

                if game_state == STATE_PLAYING:
                    if event.key == pygame.K_w:
                        player1.moveup()
                    elif event.key == pygame.K_s:
                        player1.movedown()
                    elif event.key == pygame.K_UP:
                        player2.moveup()
                    elif event.key == pygame.K_DOWN:
                        player2.movedown()
                    elif event.key == pygame.K_p:
                        game_state = STATE_PAUSED
                elif game_state == STATE_PAUSED and event.key == pygame.K_p:
                    game_state = STATE_PLAYING

            elif event.type == pygame.KEYUP:
                if game_state == STATE_PLAYING and event.key in (pygame.K_w, pygame.K_s):
                    player1.stop()
                elif game_state == STATE_PLAYING and event.key in (pygame.K_UP, pygame.K_DOWN):
                    player2.stop()

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if game_state == STATE_MAIN_MENU:
                    if start_button.collidepoint(event.pos):
                        begin_match()
                    elif exit_button.collidepoint(event.pos):
                        running = False

                elif game_state == STATE_INGAME_MENU:
                    if continue_button.collidepoint(event.pos):
                        game_state = STATE_PLAYING
                    elif back_to_menu_button.collidepoint(event.pos):
                        player1.stop()
                        player2.stop()
                        game_state = STATE_MAIN_MENU

                elif game_state == STATE_PAUSED:
                    if continue_button.collidepoint(event.pos):
                        game_state = STATE_PLAYING
                    elif back_to_menu_button.collidepoint(event.pos):
                        player1.stop()
                        player2.stop()
                        game_state = STATE_MAIN_MENU

                elif game_state == STATE_GAME_OVER:
                    if game_over_start_button.collidepoint(event.pos):
                        begin_match()
                    elif game_over_exit_button.collidepoint(event.pos):
                        running = False

        shrink_left_active = now_ticks < shrink_left_until
        shrink_right_active = now_ticks < shrink_right_until
        update_paddle_sizes(
            score1,
            score2,
            player1,
            player2,
            shrink_left_active=shrink_left_active,
            shrink_right_active=shrink_right_active,
            sudden_death_active=sudden_death_active,
        )

        screen.blit(background, (0, 0))

        if game_state == STATE_MAIN_MENU:
            draw_center_text(screen, "THE PONG GAME", title_font, title_y)
            draw_button(screen, start_button, "START", menu_font, mouse_pos)
            draw_button(screen, exit_button, "AFSLUITEN", menu_font, mouse_pos)

        elif game_state == STATE_GAME_OVER:
            draw_center_text(screen, "WINNAAR", title_font, title_y)
            draw_center_text(screen, winner_name, menu_font, title_y + 80, winner_color)
            draw_center_text(screen, "WINT!", menu_font, title_y + 135, winner_color)
            draw_button(screen, game_over_start_button, "START", menu_font, mouse_pos)
            draw_button(screen, game_over_exit_button, "AFSLUITEN", menu_font, mouse_pos)

        elif game_state == STATE_COUNTDOWN:
            draw_center_line(screen)
            playersprites.draw(screen)

            score_text = score_font.render(f"{score1}    {score2}", True, WHITE)
            score_rect = score_text.get_rect(center=(screen.get_width() // 2, 30))
            screen.blit(score_text, score_rect)

            elapsed = pygame.time.get_ticks() - countdown_start_ticks
            countdown_index = elapsed // countdown_step_ms

            if countdown_index >= len(countdown_steps):
                game_state = STATE_PLAYING
            else:
                draw_center_text(
                    screen,
                    countdown_steps[countdown_index],
                    title_font,
                    screen.get_height() // 2,
                )

        else:
            draw_center_line(screen)
            if game_state == STATE_PLAYING:
                if powerup_rect is None and now_ticks >= next_powerup_spawn_at:
                    spawn_powerup()

                ball.update(player1, player2)
                decoy_ball.update(player1, player2)
                playersprites.update()

                if powerup_rect is not None and ball.rect.colliderect(powerup_rect):
                    if powerup_type == POWERUP_DECOY:
                        decoy_ball.activate(ball.rect.center)
                    elif powerup_type == POWERUP_SHRINK:
                        owner = get_powerup_owner(ball)
                        if owner == "left":
                            shrink_left_until = now_ticks + SHRINK_POWERUP_DURATION_MS
                        else:
                            shrink_right_until = now_ticks + SHRINK_POWERUP_DURATION_MS

                    powerup_rect = None
                    powerup_type = None
                    schedule_next_powerup(now_ticks)

                if ball.rect.left <= 0:
                    score2 += 1
                    decoy_ball.deactivate()
                    if score2 >= WIN_SCORE:
                        winner_name = "BLAUW"
                        winner_color = BLUE
                        player1.stop()
                        player2.stop()
                        game_state = STATE_GAME_OVER
                        powerup_rect = None
                        powerup_type = None
                        ball.reset(direction=random.choice([-1, 1]))
                        ball.rect.center = (screen.get_width() // 2, screen.get_height() // 2)
                    else:
                        ball.reset(direction=-1)
                elif ball.rect.right >= screen.get_width():
                    score1 += 1
                    decoy_ball.deactivate()
                    if score1 >= WIN_SCORE:
                        winner_name = "ROOD"
                        winner_color = RED
                        player1.stop()
                        player2.stop()
                        game_state = STATE_GAME_OVER
                        powerup_rect = None
                        powerup_type = None
                        ball.reset(direction=random.choice([-1, 1]))
                        ball.rect.center = (screen.get_width() // 2, screen.get_height() // 2)
                    else:
                        ball.reset(direction=1)

                if not sudden_death_active and score1 == SUDDEN_DEATH_SCORE and score2 == SUDDEN_DEATH_SCORE:
                    sudden_death_active = True
                    sudden_death_text_until = now_ticks + 3000
                    angle, speed = ball.vector
                    ball.vector = (angle, min(MAX_SPEED, speed + 2))

            ballsprite.draw(screen)
            if decoy_ball.active:
                screen.blit(decoy_ball.image, decoy_ball.rect)
            playersprites.draw(screen)
            draw_powerup(screen, powerup_rect, powerup_type, powerup_font)

            score_text = score_font.render(f"{score1}    {score2}", True, WHITE)
            score_rect = score_text.get_rect(center=(screen.get_width() // 2, 30))
            screen.blit(score_text, score_rect)

            if decoy_ball.active:
                draw_center_text(
                    screen,
                    f"DECOY HITS LEFT: {DECOY_HITS_TO_LIVE - decoy_ball.paddle_hits}",
                    info_font,
                    62,
                    YELLOW,
                )

            if sudden_death_active:
                sudden_color = RED if now_ticks <= sudden_death_text_until else WHITE
                draw_center_text(screen, "SUDDEN DEATH", info_font, 92, sudden_color)

            if game_state == STATE_PAUSED:
                draw_center_text(screen, "PAUZE", title_font, title_y)
                draw_center_text(screen, "Druk P om door te gaan", info_font, title_y + 70)
                draw_button(screen, continue_button, "DOORGAAN", menu_font, mouse_pos)
                draw_button(screen, back_to_menu_button, "AFSLUITEN", menu_font, mouse_pos)

            elif game_state == STATE_INGAME_MENU:
                draw_center_text(screen, "MENU", title_font, title_y)
                draw_button(screen, continue_button, "DOORGAAN", menu_font, mouse_pos)
                draw_button(screen, back_to_menu_button, "AFSLUITEN", menu_font, mouse_pos)

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()