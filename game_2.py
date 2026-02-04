import arcade
import math
import random
import sqlite3

# КОНСТАНТЫ
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 500
SCREEN_TITLE = "Platformer Adventure"

CAMERA_ZOOM = 1.0
GRAVITY = 0.6
PLAYER_JUMP_SPEED = 11
PLAYER_MOVEMENT_SPEED = 5
UPDATES_PER_FRAME = 5

BG_COLOR = (245, 170, 66)
WALL_COLOR = (210, 130, 40)
PORTAL_COLOR = (200, 200, 200)


class GameDatabase:
    """Класс для управления сохранением прогресса в БД SQLite."""
    def __init__(self, db_name="savegame.db"):
        self.db_name = db_name
        self.init_db()

    def init_db(self):
        """Создает таблицу, если она не существует."""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS progress (
                    id INTEGER PRIMARY KEY,
                    level INTEGER DEFAULT 1,
                    deaths INTEGER DEFAULT 0,
                    total_time REAL DEFAULT 0.0
                )
            """)
            cursor.execute("INSERT OR IGNORE INTO progress (id, level, deaths, total_time) VALUES (1, 1, 0, 0.0)")
            conn.commit()

    def load_progress(self):
        """Загружает данные игрока: (level, deaths, total_time)."""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT level, deaths, total_time FROM progress WHERE id = 1")
            return cursor.fetchone()

    def save_progress(self, level, deaths, total_time):
        """Сохраняет текущий прогресс."""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE progress 
                SET level = ?, deaths = ?, total_time = ? 
                WHERE id = 1
            """, (level, deaths, total_time))
            conn.commit()

    def reset_progress(self):
        """Сброс игры (новая игра)."""
        self.save_progress(1, 0, 0.0)


db = GameDatabase()

class Particle(arcade.Sprite):
    def __init__(self, x, y, color):
        super().__init__(scale=random.uniform(0.5, 1.5))
        self.texture = arcade.make_circle_texture(10, color)
        self.center_x = x
        self.center_y = y
        
        speed = random.uniform(2, 6)
        angle = random.uniform(0, 360)
        self.change_x = math.cos(math.radians(angle)) * speed
        self.change_y = math.sin(math.radians(angle)) * speed
        
        self.fade_rate = random.randint(5, 10)
        self.shrink_rate = 0.05

    def update(self, delta_time: float = 1/60):
        # Движение
        self.center_x += self.change_x
        self.center_y += self.change_y
        
        # Затухание
        if self.alpha > self.fade_rate:
            self.alpha -= self.fade_rate
        else:
            self.remove_from_sprite_lists()
            return 
        current_scale = self.scale[0]
        new_scale = current_scale - self.shrink_rate
        
        if new_scale <= 0:
            self.remove_from_sprite_lists()
        else:
            self.scale = new_scale


class PlayerCharacter(arcade.Sprite):
    """Класс игрока с логикой переключения анимаций."""

    def __init__(self):
        # Загрузка текстур для разных состояний
        self.idle_tex = arcade.load_texture("player_idle.png")
        self.jump_tex = arcade.load_texture("player_jump.png")

        # Список кадров для анимации ходьбы
        self.walk_textures = []
        for i in range(1, 5):
            try:
                texture = arcade.load_texture(f"player_walk{i}.png")
                self.walk_textures.append(texture)
            except Exception as e:
                print(f"Предупреждение: не удалось загрузить кадр {i}: {e}")
                self.walk_textures.append(self.idle_tex)

        super().__init__(self.idle_tex, scale=1)

        self.cur_frame = 0
        self.character_face_direction = 1

    def update_animation(self, delta_time: float = 1 / 60):
        if self.change_x > 0:
            self.scale_x = 1
        elif self.change_x < 0:
            self.scale_x = -1

        if self.change_y != 0:
            self.texture = self.jump_tex
            return

        if self.change_x == 0:
            self.texture = self.idle_tex
            self.cur_frame = 0
            return

        # Циклическая анимация ходьбы
        animation_speed = 6
        self.cur_frame += 1

        if self.cur_frame > 4 * animation_speed - 1:
            self.cur_frame = 0

        frame_index = self.cur_frame // animation_speed
        self.texture = self.walk_textures[frame_index]


class MenuView(arcade.View):
    """Экран главного меню."""

    def on_show_view(self):
        arcade.set_background_color(BG_COLOR)
        self.time_elapsed = 0.0
        # Загружаем данные, чтобы показать в меню
        self.level, self.deaths, self.total_time = db.load_progress()

    def on_draw(self):
        self.clear()
        screen_w = self.window.width
        screen_h = self.window.height

        arcade.draw_text("PLATFORMER ADVENTURE", 0, screen_h // 2 + 50,
                         arcade.color.BLACK, 50, width=screen_w, align="center", anchor_y="center", bold=True)

        # Показываем текущий прогресс
        info_text = f"Level: {self.level} | Deaths: {self.deaths}"
        arcade.draw_text(info_text, 0, screen_h // 2,
                         arcade.color.DARK_BLUE, 20, width=screen_w, align="center", anchor_y="center")

        opacity = int(255 * (0.5 * math.sin(self.time_elapsed * 5) + 0.5))
        arcade.draw_text("PRESS ENTER TO CONTINUE", 0, screen_h // 2 - 60,
                         (0, 0, 0, opacity), 20, width=screen_w, align="center", anchor_y="center")
        
        arcade.draw_text("PRESS 'R' TO RESET (NEW GAME)", 0, screen_h // 2 - 100,
                         arcade.color.RED_DEVIL, 14, width=screen_w, align="center", anchor_y="center")

    def on_update(self, delta_time):
        self.time_elapsed += delta_time

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ENTER:
            # Передаем сохраненные данные
            game_view = GameView()
            game_view.setup(self.level, self.deaths, self.total_time)
            self.window.show_view(game_view)
            
        elif key == arcade.key.R:
            # Обнуляем БД и запускаем 1 уровень
            db.reset_progress()
            game_view = GameView()
            game_view.setup(level=1, deaths=0, total_time=0.0)
            self.window.show_view(game_view)


class EndView(arcade.View):
    """Финальный экран с результатами."""

    def __init__(self, deaths, total_time):
        super().__init__()
        self.deaths = deaths
        self.total_time = total_time
        self.time_elapsed = 0.0

    def on_show_view(self):
        # Сбрасываем прогресс в БД
        arcade.set_background_color(BG_COLOR)
        db.reset_progress()

    def on_draw(self):
        self.clear()

        screen_w = self.window.width
        screen_h = self.window.height

        # Заголовок
        arcade.draw_text("VICTORY!", 0, screen_h // 2 + 80,
                         arcade.color.BLACK, 50, width=screen_w, align="center", anchor_y="center", bold=True)

        minutes = int(self.total_time) // 60
        seconds = int(self.total_time) % 60
        time_str = f"{minutes:02d}:{seconds:02d}"

        # Статистика
        stats_text = f"Total Time: {time_str}\nTotal Deaths: {self.deaths}"
        arcade.draw_text(stats_text, 0, screen_h // 2,
                         arcade.color.DARK_BLUE, 20, width=screen_w, align="center", anchor_y="center", multiline=True)

        # подсказка
        opacity = int(255 * (0.5 * math.sin(self.time_elapsed * 5) + 0.5))
        arcade.draw_text("PRESS ENTER TO RESTART", 0, screen_h // 2 - 100,
                         (0, 0, 0, opacity), 16, width=screen_w, align="center", anchor_y="center")

    def on_update(self, delta_time):
        self.time_elapsed += delta_time

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ENTER:
            self.window.show_view(MenuView())


class GameView(arcade.View):
    """Основной игровой процесс."""

    def __init__(self):
        super().__init__()
        # Инициализация двух камер
        self.camera = arcade.camera.Camera2D()
        self.camera.zoom = CAMERA_ZOOM
        self.gui_camera = arcade.camera.Camera2D()
        self.particle_list = arcade.SpriteList()

        # для исчезающей стены в level 3
        self.toggle_walls = []  # Список переключаемых стен
        self.hidden_walls = []  # Список скрытых стен
        self.wall_toggle_cooldown = 0  # Задержка между переключениями

        self.respawn_timer = 0  # Таймер до возрождения
        self.is_dying = False   # Флаг, что игрок сейчас «умирает»

        # для стены в level 4
        self.moving_wall_blocks = []  # Список блоков движущейся стены
        self.moving_wall_active = False  # Флаг, движется ли стена
        self.wall_target_reached = False  # Флаг, достигла ли стена цели

        # для поднимающейся стены
        self.rise_wall = []  # Список блоков
        self.rise_wall_active = False
        self.rise_wall_target_reached = False
        self.rise_wall_rising = True  # True = поднимается, False = опускается
        self.rise_wall_timer = 0  # Таймер для задержки перед опусканием
        self.first_rise_wall = False

        # Группировка объектов в списки
        self.player_list = arcade.SpriteList()
        self.wall_list = arcade.SpriteList()
        self.ship_list = arcade.SpriteList()
        self.portal_list = arcade.SpriteList()

        self.sound_jump = arcade.load_sound("jump.ogg")
        self.sound_death = arcade.load_sound("ded.ogg")
        self.sound_win = arcade.load_sound("win.ogg")
        self.sound_walk = arcade.load_sound("walk.ogg")
        self.walk_sound_player = None

        self.walk_timer = 0

        # для фейкового портала
        self.fake_portal = []

        for lst in [self.player_list, self.wall_list, self.ship_list, self.portal_list]:
            lst.texture_filter = (arcade.gl.NEAREST, arcade.gl.NEAREST)

        self.player_sprite = None
        self.physics_engine = None
        self.traps_triggered = False
        self.current_level = 1

        self.left_pressed = False
        self.right_pressed = False

    def setup(self, level=1, deaths=0, total_time=0.0):
        """Сброс и подготовка уровня."""
        self.current_level = level
        self.death_count = deaths
        self.total_time = total_time
        self.current_level = level
        db.save_progress(self.current_level, self.death_count, self.total_time)
        self.player_list.clear()
        self.wall_list.clear()
        self.ship_list.clear()
        self.portal_list.clear()
        self.traps_triggered = False

        self.current_level = level
        self.is_dying = False
        self.respawn_timer = 0

        self.moving_wall_active = False
        self.wall_target_reached = False
        self.rise_wall_active = False
        self.rise_wall_target_reached = False

        # Создание игрока
        self.player_sprite = PlayerCharacter()
        self.player_sprite.center_x = 64
        self.player_sprite.center_y = 128
        self.player_list.append(self.player_sprite)

        # Выбор конфигурации уровня
        if level == 1:
            self.setup_level_1()
        elif level == 2:
            self.setup_level_2()
        elif level == 3:
            self.setup_level_3()
        elif level == 4:
            self.setup_level_4()
        else:
            self.window.show_view(EndView(self.death_count, self.total_time))
            return

        # Инициализация физики
        self.physics_engine = arcade.PhysicsEnginePlatformer(
            self.player_sprite, self.wall_list, gravity_constant=GRAVITY
        )

    def setup_level_1(self):
        """Генерация просторной закрытой комнаты с ловушкой."""
        self.trap_activated = False
        self.trap_section = arcade.SpriteList()
        thickness = 13
        room_w = 1200
        room_h = 800

        # Создание пола
        for i in range(thickness):
            y = 16 - (i * 32)
            for x in range(-380, room_w + 380, 32):
                wall = arcade.Sprite("wall.png")
                wall.center_x = x
                wall.center_y = y

                # Помечаем блоки в центре как часть ловушки
                if 600 < x < 750:
                    self.trap_section.append(wall)

                self.wall_list.append(wall)

        # Создание потолка и стен
        for row in range(7):
            for x in range(0, 1190, 32): self.create_wall(x, 448 - 32 * row)

        for i in range(thickness):
            x = -16 - (i * 32)
            for y in range(48, room_h - 48, 32):
                self.create_wall(x, y)

        for i in range(thickness):
            x = (room_w + 16) + (i * 32)
            for y in range(48, room_h - 48, 32):
                self.create_wall(x, y)

        self.create_portal(room_w - 100, 32)

        self.player_sprite.center_x = 100
        self.player_sprite.bottom = 32

    def setup_level_2(self):
        """Конфигурация второго уровня."""
        for x in range(0, 300, 32): self.create_wall(x, 32)
        for x in range(400, 600, 32): self.create_wall(x, 120)

        # Одиночный шип на платформе
        ship = arcade.Sprite("ship.png")
        ship.center_x = 500
        ship.center_y = 220
        ship.falling = False
        self.ship_list.append(ship)

        self.create_portal(750, 48)
        for x in range(650, 800, 32): self.create_wall(x, 32)

    def setup_level_3(self):
        ship = arcade.Sprite("ship.png")
        self.player_sprite.center_x = 150
        self.player_sprite.center_y = 1000

        # создаем боковые платформы
        for row in range(20):
            for x in range(-512, -128, 32): self.create_wall(x, 1138 - 32 * row)
            for x in range(576, 992, 32): self.create_wall(x, 1138 - 32 * row)

        # Создаем платформы
        for row in range(11):
            for x in range(-128, 320, 32): self.create_wall(x, 850 - 32 * row)
            for x in range(416, 480, 32): self.create_wall(x, 850 - 32 * row)
        for row in range(2):
            for x in range(320, 416, 32): self.create_wall(x, 562 - 32 * row)
        for row in range(6):
            for x in range(-128, 0, 32): self.create_wall(x, 1138 - 32 * row)

        # создание шипов
        for i in range(3):
            ship = arcade.Sprite("ship.png")
            ship.center_x = 320 + i * 32
            ship.center_y = 592
            self.ship_list.append(ship)

        self.toggle_walls.clear()
        for row in range(3):  # 3 ряда в высоту
            for x in range(-128, 0, 32):  # 4 блока в ширину
                wall = arcade.Sprite("wall.png")
                wall.center_x = x
                wall.center_y = 946 - (row * 32)
                wall.is_visible = True
                self.wall_list.append(wall)
                self.toggle_walls.append(wall)

        self.create_portal(-110, 866)

        # Создаем фейковый портал
        fake_portal = arcade.Sprite("portal.png")
        fake_portal.center_x = 510
        fake_portal.bottom = 552
        self.portal_list.append(fake_portal)
        self.fake_portal.append(fake_portal)

    def setup_level_4(self):
        ship = arcade.Sprite("ship.png")
        self.player_sprite.center_x = -196
        self.player_sprite.center_y = 1000

        self.rise_wall.clear()
        self.moving_wall_blocks.clear()

        for row in range(25):
            for x in range(-800, -384, 32): self.create_wall(x, 1300 - 32 * row)
            for x in range(576, 992, 32): self.create_wall(x, 1300 - 32 * row)
        for row in range(11):
            for x in range(-384, 288, 32): self.create_wall(x, 852 - 32 * row)
            for x in range(416, 576, 32): self.create_wall(x, 852 - 32 * row)
            for x in range(-384, 576, 32): self.create_wall(x, 1396 - 32 * row)

        self.rise_wall.clear()
        self.rise_wall_active = False
        self.rise_wall_target_reached = False
        self.rise_wall_rising = True
        self.first_rise_wall = False
        self.rise_wall_timer = 0

        # Создаем движущуюся стену
        for row in range(7):
            for x in range(-1000, -384, 32):
                wall = arcade.Sprite("wall.png")
                wall.center_x = x
                wall.center_y = 1045 - 32 * row
                self.wall_list.append(wall)
                self.moving_wall_blocks.append(wall)

        # создаем стену, которая поднимается
        for row in range(4):
            rise_wall = arcade.Sprite("wall.png")
            rise_wall.center_x = 416
            rise_wall.center_y = 852 - 32 * row
            self.wall_list.append(rise_wall)
            self.rise_wall.append(rise_wall)

        self.create_portal(515, 868)
        

    def make_particles(self, x, y, color=arcade.color.WHITE, count=20):
        for _ in range(count):
            particle = Particle(x, y, color)
            self.particle_list.append(particle)
        
    def create_wall(self, x, y):
        """Вспомогательный метод для быстрого создания блока стены."""
        wall = arcade.Sprite("wall.png")
        wall.center_x = x
        wall.center_y = y
        self.wall_list.append(wall)

    def make_burst(self, x, y, color, count=30):
        for _ in range(count):
            self.particle_list.append(Particle(x, y, color))

    def create_portal(self, x, bottom):
        """Вспомогательный метод для создания выхода."""
        portal = arcade.Sprite("portal.png")
        portal.center_x = x
        portal.bottom = bottom
        self.portal_list.append(portal)

    def on_draw(self):
        self.clear()

        # Включаем игровую камеру
        self.camera.use()
        arcade.set_background_color(BG_COLOR)

        # Отрисовка всех объектов уровня
        self.portal_list.draw()
        self.wall_list.draw()
        self.ship_list.draw()
        self.player_list.draw()
        self.particle_list.draw()

        # Включаем камеру
        self.gui_camera.use()
        arcade.draw_text(
            f"LEVEL {self.current_level}",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 30,
            arcade.color.BLACK,
            font_size=20,
            anchor_x="center"
        )

    def on_update(self, delta_time):
        if not self.is_dying:
            self.total_time += delta_time
        self.player_sprite.change_x = 0
        if self.left_pressed and not self.right_pressed:
            self.player_sprite.change_x = -PLAYER_MOVEMENT_SPEED
        elif self.right_pressed and not self.left_pressed:
            self.player_sprite.change_x = PLAYER_MOVEMENT_SPEED
        self.physics_engine.update()
        self.player_sprite.update_animation(delta_time)
        self.particle_list.update()
        
        if self.current_level == 1:
            # Исчезновение пола при достижении определенной координаты
            if self.player_sprite.center_x > 550 and not self.trap_activated:
                for block in self.trap_section:
                    if block in self.wall_list:
                        self.wall_list.remove(block)
                self.trap_activated = True

            # Смерть при падении
            if self.player_sprite.center_y < -200:
                self.setup(self.current_level)

        elif self.current_level == 2:
            for ship in self.ship_list:
                # Если шип уже падает, обновляем его позицию
                if ship.falling:
                    ship.center_y += ship.change_y

                    # Проверяем столкновение с землей/платформами
                    if arcade.check_for_collision_with_list(ship, self.wall_list):
                        ship.change_y = 0

                # Если шип еще не падает, проверяем дистанцию до игрока
                elif not ship.falling:
                    distance = arcade.get_distance_between_sprites(self.player_sprite, ship)

                    # Если игрок подошел достаточно близко
                    if distance < 60:
                        ship.falling = True
                        ship.change_y = -8

        elif self.current_level == 3:
            self.camera.position = (self.player_sprite.center_x, self.player_sprite.center_y - 140)

            # создаем стенку и удаляем фейковый портал
            if self.player_sprite.center_x > 470 and self.player_sprite.center_y > 850:
                for x in range(480, 576, 32): self.create_wall(x, 850)

                for portal in self.fake_portal:
                    if portal in self.portal_list:
                        self.portal_list.remove(portal)
                self.fake_portal.clear()

            if self.toggle_walls:
                # Проверяем расстояние игрока до стены
                player_x = self.player_sprite.center_x

                # Если игрок находится рядом со стеной-убираем стену
                if player_x <= -10:
                    for wall in self.toggle_walls:
                        if wall in self.wall_list:
                            self.wall_list.remove(wall)
                            self.hidden_walls.append(wall)

                # Возвращаем стену
                else:
                    for wall in self.hidden_walls:
                        if wall not in self.wall_list:
                            self.wall_list.append(wall)
                    self.hidden_walls.clear()

        elif self.current_level == 4:
            # Управление движущейся стеной
            if not self.wall_target_reached:
                if self.moving_wall_active:
                    rightmost_wall = max(self.moving_wall_blocks, key=lambda w: w.center_x)

                    if rightmost_wall.center_x >= 200:
                        self.moving_wall_speed = 0
                        self.wall_target_reached = True
                        self.moving_wall_active = False

                    elif rightmost_wall.center_x >= -300 and rightmost_wall.center_x <= -100:
                        self.moving_wall_speed = 7

                    elif rightmost_wall.center_x >= -100:
                        self.moving_wall_speed = 9

                    else:
                        self.moving_wall_speed = 4

                    if self.moving_wall_active:
                        for wall in self.moving_wall_blocks:
                            wall.center_x += self.moving_wall_speed

                elif not self.moving_wall_active:
                    if self.moving_wall_blocks:
                        nearest_wall = min(self.moving_wall_blocks,
                                           key=lambda w: abs(w.center_x - self.player_sprite.center_x))
                        distance = arcade.get_distance_between_sprites(self.player_sprite, nearest_wall)

                        if distance < 200 or distance > 260:
                            self.moving_wall_active = True

            if not self.first_rise_wall:
                if not self.rise_wall_target_reached:
                    if not self.rise_wall_active:
                        if self.player_sprite.center_x >= 255:
                            self.rise_wall_active = True

                    else:
                        if self.rise_wall_active:
                            if self.rise_wall:
                                highest_wall = max(self.rise_wall, key=lambda w: w.center_y)

                                if highest_wall.center_y >= 977:
                                    self.rise_wall_target_reached = True
                                    self.rise_wall_active = False
                                else:
                                    for wall in self.rise_wall:
                                        wall.center_y += 5
                else:
                    self.rise_wall_timer += delta_time
                    if self.rise_wall_timer >= 1.0:
                        if self.rise_wall:
                            lowest_wall = min(self.rise_wall, key=lambda w: w.center_y)

                            if lowest_wall.center_y <= 724:
                                self.rise_wall_active = False
                                self.rise_wall_target_reached = False
                                self.rise_wall_rising = True
                                self.rise_wall_timer = 0
                                self.first_rise_wall = True
                            else:
                                for wall in self.rise_wall:
                                    wall.center_y -= 5

        # Проверка столкновения с порталом (переход на след. уровень)
        if arcade.check_for_collision_with_list(self.player_sprite, self.portal_list):
            arcade.play_sound(self.sound_win)
            if self.current_level >= 4:
                end_view = EndView(self.death_count, self.total_time)
                self.window.show_view(end_view)
            else:
                next_level = self.current_level + 1
                db.save_progress(next_level, self.death_count, self.total_time)
                self.setup(next_level, self.death_count, self.total_time)

        if self.is_dying:
            self.respawn_timer -= delta_time
            if self.respawn_timer <= 0:
                self.setup(self.current_level, self.death_count, self.total_time)
            return

        is_falling_out = self.player_sprite.top < -100 and self.current_level != 3
        hit_spikes = arcade.check_for_collision_with_list(self.player_sprite, self.ship_list)
        is_dead_lvl4 = self.current_level == 4 and self.player_sprite.top < 700

        if is_falling_out or hit_spikes or is_dead_lvl4:
            self.make_burst(self.player_sprite.center_x, self.player_sprite.center_y, arcade.color.BLACK)

            arcade.play_sound(self.sound_death)

            self.is_dying = True
            self.respawn_timer = 1.2

            self.death_count += 1
            db.save_progress(self.current_level, self.death_count, self.total_time)

            self.player_sprite.remove_from_sprite_lists()
            return

        # 3. Камера
        self.target_x = self.player_sprite.center_x
        self.target_y = self.player_sprite.center_y + 40
        self.camera.position = arcade.math.lerp_2d(
            self.camera.position,
            (self.target_x, self.target_y),
            0.1
        )
            
        # следование камеры за игроком
        self.target_x = self.player_sprite.center_x
        self.target_y = self.player_sprite.center_y + 40

        self.camera.position = arcade.math.lerp_2d(
            self.camera.position,
            (self.target_x, self.target_y),
            0.1
        )

        if not self.is_dying:
            # Проверяем движется ли игрок по горизонтали
            is_moving = self.player_sprite.change_x != 0
            is_on_ground = self.physics_engine.can_jump()

            if is_moving and is_on_ground:
                self.walk_timer -= delta_time

                if self.walk_timer <= 0:
                    arcade.play_sound(self.sound_walk)
                    self.walk_timer = 0.35
            else:
                self.walk_timer = 0

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE:
            self.window.show_view(MenuView())

        # Прыжок возможен только если персонаж на земле
        if key in (arcade.key.W, arcade.key.UP, arcade.key.SPACE) and self.physics_engine.can_jump():
            self.player_sprite.change_y = PLAYER_JUMP_SPEED
            arcade.play_sound(self.sound_jump)

        elif key in (arcade.key.A, arcade.key.LEFT):
            self.left_pressed = True
        elif key in (arcade.key.D, arcade.key.RIGHT):
            self.right_pressed = True

    def on_key_release(self, key, modifiers):
        if key in (arcade.key.A, arcade.key.LEFT):
            self.left_pressed = False
        elif key in (arcade.key.D, arcade.key.RIGHT):
            self.right_pressed = False


def main():
    """Точка входа в программу."""
    window = arcade.Window(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)
    window.show_view(MenuView())
    arcade.run()

if __name__ == "__main__":
    main()