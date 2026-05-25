import sys
import random
import psycopg2
from passlib.hash import bcrypt as passlib_bcrypt
from PIL import Image
from PyQt5.QtWidgets import (QApplication, QWidget, QDialog, QLabel, QLineEdit,
                             QPushButton, QVBoxLayout, QHBoxLayout, QRadioButton,
                             QButtonGroup, QMessageBox, QListWidget)
from PyQt5.QtGui import QPixmap, QImage
from PyQt5.QtCore import Qt

DB_CONFIG = {
    "dbname": "system",
    "user": "postgres",
    "password": "1234",
    "host": "localhost",
    "port": "5432"
}


def execute_query(query, params=(), fetchone=False, fetchall=False, commit=False):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    try:
        cur.execute(query, params)
        if commit:
            conn.commit()
        if fetchone:
            return cur.fetchone()
        if fetchall:
            return cur.fetchall()
    finally:
        cur.close()
        conn.close()


def hash_password(password):
    return passlib_bcrypt.hash(password)


def check_password(password, hashed):
    try:
        return passlib_bcrypt.verify(password, hashed)
    except Exception:
        return False


class PuzzleCaptcha(QDialog):
    def __init__(self, parent, on_success, user_id=None):
        super().__init__(parent)
        self.on_success = on_success
        self.user_id = user_id
        self.attempts = 0
        self.current_order = list(range(4))

        self.setWindowTitle("Капча")
        self.setFixedSize(600, 750)
        self.setWindowModality(Qt.WindowModal)

        layout = QVBoxLayout()

        lbl = QLabel("Соберите фото", self)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("font-size: 14px; font-weight: bold;")
        layout.addWidget(lbl)

        self.grid_layout = QVBoxLayout()
        self.row1_layout = QHBoxLayout()
        self.row2_layout = QHBoxLayout()

        self.labels = [QLabel(self) for _ in range(4)]
        for label in self.labels:
            label.setFixedSize(270, 270)
            label.setStyleSheet("border: 1px solid #333;")

        self.row1_layout.addWidget(self.labels[0])
        self.row1_layout.addWidget(self.labels[1])
        self.row2_layout.addWidget(self.labels[2])
        self.row2_layout.addWidget(self.labels[3])

        self.grid_layout.addLayout(self.row1_layout)
        self.grid_layout.addLayout(self.row2_layout)
        self.grid_layout.setAlignment(Qt.AlignCenter)
        layout.addLayout(self.grid_layout)

        btn_frame = QHBoxLayout()
        self.btn_shuffle = QPushButton("Перемешать", self)
        self.btn_shuffle.setFixedWidth(130)
        self.btn_shuffle.clicked.connect(self.shuffle_pieces)

        self.btn_check = QPushButton("Проверить", self)
        self.btn_check.setFixedWidth(130)
        self.btn_check.clicked.connect(self.check_puzzle)

        btn_frame.addWidget(self.btn_shuffle)
        btn_frame.addWidget(self.btn_check)
        btn_frame.setAlignment(Qt.AlignCenter)
        layout.addLayout(btn_frame)

        self.setLayout(layout)
        self.load_and_split_image()
        self.force_shuffle()

    def load_and_split_image(self):
        original = Image.open("cap.jpg").convert("RGB").resize((540, 540), Image.Resampling.LANCZOS)
        self.pixmaps = []
        for i in range(4):
            row, col = divmod(i, 2)
            piece = original.crop((col * 270, row * 270, (col + 1) * 270, (row + 1) * 270))

            data = piece.tobytes("raw", "RGB")
            qimg = QImage(data, 270, 270, QImage.Format_RGB888)
            self.pixmaps.append(QPixmap.fromImage(qimg))

    def draw_current_state(self):
        for i, piece_idx in enumerate(self.current_order):
            self.labels[i].setPixmap(self.pixmaps[piece_idx])

    def force_shuffle(self):
        self.current_order = list(range(4))
        while self.current_order == list(range(4)):
            random.shuffle(self.current_order)
        self.draw_current_state()

    def shuffle_pieces(self):
        if random.random() < 0.35:
            self.current_order = list(range(4))
        else:
            self.current_order = list(range(4))
            random.shuffle(self.current_order)
        self.draw_current_state()

    def block_user_in_db(self):
        if self.user_id:
            try:
                execute_query("UPDATE users SET is_blocked = TRUE WHERE user_id = %s", (self.user_id,), commit=True)
            except Exception as e:
                print(f"Ошибка при блокировке: {e}")

    def check_puzzle(self):
        if self.current_order == list(range(4)):
            self.accept()
            self.on_success()
        else:
            self.attempts += 1
            remaining = 3 - self.attempts
            if remaining <= 0:
                self.block_user_in_db()
                QMessageBox.critical(self, "Блокировка", "Вы трижды ошиблись. Аккаунт заблокирован.")
                self.reject()
            else:
                QMessageBox.warning(self, "Неверно", f"Картинка не собрана.\nОсталось попыток проверки: {remaining}")
                self.force_shuffle()


class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Авторизация")
        self.setFixedSize(400, 340)

        layout = QVBoxLayout()

        title = QLabel("Вход в систему", self)
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)

        lbl_login = QLabel("Логин:", self)
        layout.addWidget(lbl_login)
        self.txt_login = QLineEdit(self)
        layout.addWidget(self.txt_login)

        lbl_pass = QLabel("Пароль:", self)
        layout.addWidget(lbl_pass)
        self.txt_pass = QLineEdit(self)
        self.txt_pass.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.txt_pass)

        self.btn_login = QPushButton("Войти", self)
        self.btn_login.setStyleSheet("background-color: #4CAF50; color: white; font-size: 12px;")
        self.btn_login.clicked.connect(self.attempt_login)
        layout.addWidget(self.btn_login)

        self.setLayout(layout)

    def attempt_login(self):
        login = self.txt_login.text().strip()
        password = self.txt_pass.text().strip()

        if not login or not password:
            QMessageBox.warning(self, "Ошибка", "Введите логин и пароль")
            return

        try:
            user = execute_query("""
                SELECT user_id, password_hash, role, is_blocked, failed_attempts 
                FROM users WHERE login = %s
            """, (login,), fetchone=True)

            if not user:
                QMessageBox.critical(self, "Ошибка", "Неверный логин или пароль.")
                return

            user_id, password_hash, role, is_blocked, failed_attempts = user

            if is_blocked:
                QMessageBox.critical(self, "Блокировка", "Ваш аккаунт заблокирован. Обратитесь к администратору.")
                return

            if not check_password(password, password_hash):
                new_att = failed_attempts + 1
                blocked = new_att >= 3
                execute_query("UPDATE users SET failed_attempts=%s, is_blocked=%s WHERE user_id=%s",
                              (new_att, blocked, user_id), commit=True)
                if blocked:
                    QMessageBox.critical(self, "Блокировка", "Вы заблокированы за перебор пароля.")
                else:
                    QMessageBox.critical(self, "Ошибка", f"Неверный пароль. Попыток: {new_att}/3")
                return

            execute_query("UPDATE users SET failed_attempts = 0 WHERE user_id = %s", (user_id,), commit=True)

            if role == "Администратор":
                QMessageBox.information(self, "Успех", "Добро пожаловать, Администратор")
                self.close()
                self.admin_panel = AdminPanel()
                self.admin_panel.show()
            else:
                self.captcha = PuzzleCaptcha(self, self.finalize_login, user_id=user_id)
                self.captcha.show()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка БД", f"Нет связи с базой:\n{str(e)}")

    def finalize_login(self):
        self.close()
        QMessageBox.information(None, "Система", "Доступ разрешен. Добро пожаловать!")


class AdminPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Панель администратора")
        self.setFixedSize(620, 480)

        layout = QVBoxLayout()

        title = QLabel("Панель администратора", self)
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        btn_add = QPushButton("Добавить нового пользователя", self)
        btn_add.setStyleSheet("background-color: #2196F3; color: white;")
        btn_add.clicked.connect(self.open_add_user)
        layout.addWidget(btn_add)

        btn_list = QPushButton("Список пользователей (редактирование)", self)
        btn_list.setStyleSheet("background-color: #2196F3; color: white;")
        btn_list.clicked.connect(self.open_users_list)
        layout.addWidget(btn_list)

        btn_exit = QPushButton("Выход", self)
        btn_exit.setStyleSheet("background-color: red; color: white;")
        btn_exit.clicked.connect(self.close)
        layout.addWidget(btn_exit)

        self.setLayout(layout)

    def open_add_user(self):
        self.add_win = AddUserWindow()
        self.add_win.show()

    def open_users_list(self):
        self.list_win = UsersListWindow()
        self.list_win.show()


class AddUserWindow(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Добавление пользователя")
        self.setFixedSize(400, 320)

        layout = QVBoxLayout()

        title = QLabel("Добавление пользователя", self)
        title.setStyleSheet("font-size: 14px;")
        layout.addWidget(title)

        layout.addWidget(QLabel("Логин:", self))
        self.txt_login = QLineEdit(self)
        layout.addWidget(self.txt_login)

        layout.addWidget(QLabel("Пароль:", self))
        self.txt_pass = QLineEdit(self)
        self.txt_pass.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.txt_pass)

        layout.addWidget(QLabel("Роль:", self))
        self.rb_user = QRadioButton("Пользователь", self)
        self.rb_user.setChecked(True)
        self.rb_admin = QRadioButton("Администратор", self)

        self.role_group = QButtonGroup(self)
        self.role_group.addButton(self.rb_user)
        self.role_group.addButton(self.rb_admin)

        layout.addWidget(self.rb_user)
        layout.addWidget(self.rb_admin)

        btn_save = QPushButton("Добавить", self)
        btn_save.setStyleSheet("background-color: green; color: white;")
        btn_save.clicked.connect(self.save)
        layout.addWidget(btn_save)

        self.setLayout(layout)

    def save(self):
        login = self.txt_login.text().strip()
        password = self.txt_pass.text().strip()
        role = "Администратор" if self.rb_admin.isChecked() else "Пользователь"

        if not login or not password:
            QMessageBox.warning(self, "Ошибка", "Логин и пароль обязательны")
            return

        password_hash = hash_password(password)
        try:
            execute_query("""
                INSERT INTO users (login, password_hash, role, is_blocked, failed_attempts) 
                VALUES (%s, %s, %s, FALSE, 0)
            """, (login, password_hash, role), commit=True)
            QMessageBox.information(self, "Готово", f"Пользователь {login} добавлен")
            self.close()
        except psycopg2.IntegrityError:
            QMessageBox.critical(self, "Ошибка", "Пользователь с таким логином уже существует")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))


class UsersListWindow(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Список пользователей")
        self.setFixedSize(800, 550)

        layout = QVBoxLayout()

        title = QLabel("Список пользователей (двойной клик для редактирования)", self)
        layout.addWidget(title)

        self.listbox = QListWidget(self)
        self.listbox.itemDoubleClicked.connect(self.edit_user)
        layout.addWidget(self.listbox)

        btn_frame = QHBoxLayout()
        btn_unblock = QPushButton("Разблокировать", self)
        btn_unblock.setStyleSheet("background-color: orange;")
        btn_unblock.clicked.connect(self.unblock)

        btn_refresh = QPushButton("Обновить список", self)
        btn_refresh.clicked.connect(self.load)

        btn_frame.addWidget(btn_unblock)
        btn_frame.addWidget(btn_refresh)
        layout.addLayout(btn_frame)

        self.setLayout(layout)
        self.load()

    def load(self):
        self.listbox.clear()
        try:
            users = execute_query("SELECT user_id, login, role, is_blocked FROM users ORDER BY user_id", fetchall=True)
            for r in users:
                status = "ЗАБЛОКИРОВАН" if r[3] else "активен"
                self.listbox.addItem(f"ID:{r[0]} | Логин: {r[1]} | Роль: {r[2]} | [{status}]")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))

    def edit_user(self, item):
        text = item.text()
        user_id = int(text.split("ID:")[1].split()[0])
        self.edit_win = EditUserWindow(user_id, self.load)
        self.edit_win.show()

    def unblock(self):
        current_item = self.listbox.currentItem()
        if not current_item:
            QMessageBox.warning(self, "Внимание", "Выберите пользователя")
            return
        text = current_item.text()
        uid = int(text.split("ID:")[1].split()[0])

        try:
            execute_query("UPDATE users SET is_blocked=FALSE, failed_attempts=0 WHERE user_id=%s", (uid,), commit=True)
            QMessageBox.information(self, "Успех", "Пользователь разблокирован")
            self.load()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))


class EditUserWindow(QDialog):
    def __init__(self, user_id, refresh_callback):
        super().__init__()
        self.user_id = user_id
        self.refresh_callback = refresh_callback

        self.setWindowTitle("Редактирование пользователя")
        self.setFixedSize(420, 320)

        layout = QVBoxLayout()

        title = QLabel("Редактирование пользователя", self)
        title.setStyleSheet("font-size: 12px; font-weight: bold;")
        layout.addWidget(title)

        layout.addWidget(QLabel("Логин:", self))
        self.txt_login = QLineEdit(self)
        layout.addWidget(self.txt_login)

        layout.addWidget(QLabel("Новый пароль (оставьте пустым, если не меняете):", self))
        self.txt_pass = QLineEdit(self)
        self.txt_pass.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.txt_pass)

        layout.addWidget(QLabel("Роль:", self))
        self.rb_user = QRadioButton("Пользователь", self)
        self.rb_admin = QRadioButton("Администратор", self)

        self.role_group = QButtonGroup(self)
        self.role_group.addButton(self.rb_user)
        self.role_group.addButton(self.rb_admin)

        layout.addWidget(self.rb_user)
        layout.addWidget(self.rb_admin)

        btn_frame = QHBoxLayout()
        btn_save = QPushButton("Сохранить", self)
        btn_save.setStyleSheet("background-color: green; color: white;")
        btn_save.clicked.connect(self.save)

        btn_cancel = QPushButton("Отмена", self)
        btn_cancel.clicked.connect(self.close)

        btn_frame.addWidget(btn_save)
        btn_frame.addWidget(btn_cancel)
        layout.addLayout(btn_frame)

        self.setLayout(layout)
        self.load_user_data()

    def load_user_data(self):
        row = execute_query("SELECT login, role FROM users WHERE user_id = %s", (self.user_id,), fetchone=True)
        if row:
            self.txt_login.setText(row[0])
            if row[1] == "Администратор":
                self.rb_admin.setChecked(True)
            else:
                self.rb_user.setChecked(True)

    def save(self):
        new_login = self.txt_login.text().strip()
        new_password = self.txt_pass.text().strip()
        new_role = "Администратор" if self.rb_admin.isChecked() else "Пользователь"

        if not new_login or not new_role:
            QMessageBox.warning(self, "Ошибка", "Логин и роль обязательны")
            return

        try:
            if new_password:
                password_hash = hash_password(new_password)
                execute_query("""
                    UPDATE users 
                    SET login = %s, password_hash = %s, role = %s 
                    WHERE user_id = %s
                """, (new_login, password_hash, new_role, self.user_id), commit=True)
            else:
                execute_query("""
                    UPDATE users 
                    SET login = %s, role = %s 
                    WHERE user_id = %s
                """, (new_login, new_role, self.user_id), commit=True)

            QMessageBox.information(self, "Успех", "Данные пользователя обновлены")
            self.close()
            self.refresh_callback()
        except psycopg2.IntegrityError:
            QMessageBox.critical(self, "Ошибка", "Логин уже занят другим пользователем")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    login_win = LoginWindow()
    login_win.show()
    sys.exit(app.exec_())