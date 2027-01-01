"""Доработки интерфейса Nexus.

Подключение: в САМОМ КОНЦЕ ui.py добавьте
    from .ui_mods import install
    install(globals())
"""
from PySide6.QtCore import Qt, QEvent, QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QFrame, QGraphicsOpacityEffect, QScrollArea, QTabWidget, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QMenu, QPushButton, QVBoxLayout, QWidget)


def install(ui):
    W, S, T = ui["NexusWindow"], ui["SettingsDialog"], ui["JarvisTheme"]
    old = {n: getattr(W, n) for n in (
        "__init__", "handle_menu", "_show_side_menu", "handle_settings", "reload_chat_ui",
        "process_user_input", "handle_send", "_apply_styles", "_rename_chat_key",
        "_image_gen_html", "_stop_agent_or_generation")}

    # ---------- запуск ----------
    def init(self):
        self._nav, self._pos, self._img_mode, self._img_job = [], -1, False, None
        old["__init__"](self)
        build_sidebar(self)
        build_titlebar(self)
        self.computer_use_btn.hide()
        if self.settings.get("computer_use"):
            self.toggle_computer_use(True)
        self.refresh_chat_list(select_chat=self.current_chat)
        self._refresh_projects_list()
        self.reload_chat_ui()

    # ---------- левая панель ----------
    def nav_button(text, callback):
        button = QPushButton(text, objectName="navButton")
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(lambda _=False: callback())
        return button

    def build_sidebar(self):
        side = self.sidebar_widget.layout()
        # «Проекты» переносим выше списка чатов
        for offset, item in enumerate([side.takeAt(5) for _ in range(3)]):
            if item.layout():
                side.insertLayout(3 + offset, item.layout())
            else:
                side.insertWidget(3 + offset, item.widget())
        self.new_chat_btn.setText("✎   Новый чат")
        for i, (text, cb) in enumerate((("▥   Библиотека", lambda: show_library(self)),
                                        ("✐   Нарисовать", lambda: self.handle_image_gen()),
                                        ("＠   Плагины", lambda: show_plugins(self))), 1):
            side.insertWidget(side.indexOf(self.new_chat_btn) + i, nav_button(text, cb))
        self.more_btn = nav_button("⁘   Ещё", self.handle_menu)
        side.insertWidget(side.indexOf(self.new_chat_btn) + 4, self.more_btn)
        for label in self.sidebar_widget.findChildren(QLabel):
            if label.text() == "Чаты":
                label.setText("Недавние")
        # вместо кнопки меню — поиск
        self.search_input.hide()
        self.menu_btn.hide()
        search = nav_button("⌕", lambda: (self.search_input.setVisible(self.search_input.isHidden()),
                                          self.search_input.setFocus()))
        search.setFixedWidth(36)
        self.menu_btn.parentWidget().layout().itemAt(0).layout().addWidget(search)
        self._search_btn = search
        side.setStretchFactor(self.history_list, 1)
        side.setStretchFactor(self.projects_list, 0)
        self.projects_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.projects_list.customContextMenuRequested.connect(lambda p: project_menu(self, p))

    def handle_menu(self):
        old["handle_menu"](self)
        self.more_btn.show()  # «Ещё» остаётся, повторный клик закрывает панель

    def show_side_menu(self, menu):
        for action in menu.actions():
            sub = action.menu()
            for child in (sub.actions() if sub else []):
                if child.text() == "Computer Use":
                    sub.removeAction(child)
        old["_show_side_menu"](self, menu)

    def refresh_chats(self, select_chat=None):
        self.history_list.clear()
        names = [c for c in reversed(list(self.chats_history))
                 if self.show_archived or c not in self.archived_chats]
        names.sort(key=lambda c: c not in self.pinned_chats)
        in_projects = {c for p in getattr(self, "projects", {}).values() for c in p.get("chats", [])}
        target = select_chat or self.current_chat
        if target not in names:
            target = names[0] if names else None
        for name in names:
            item = QListWidgetItem()
            self._set_chat_item_display(item, name)
            self.history_list.addItem(item)
            if name == target:
                self.history_list.setCurrentItem(item)
            item.setHidden(name in in_projects)
        self.current_chat = target

    def refresh_projects(self):
        self.projects_list.clear()
        show_old = getattr(self, "_show_old_projects", False)
        archived = sum(bool(d.get("archived")) for d in self.projects.values())
        ordered = sorted(self.projects.items(),
                         key=lambda p: (bool(p[1].get("archived")), not p[1].get("pinned"), p[0].lower()))
        divider = False
        for project, data in ordered + ([] if show_old or not archived else [(None, None)]):
            if archived and not divider and (project is None or data.get("archived")):
                self.projects_list.addItem(QListWidgetItem(f"{'▾' if show_old else '▸'} Архив ({archived})"))
                divider = True
            if project is None or (data.get("archived") and not show_old):
                if not divider:
                    continue
                break
            head = QListWidgetItem(("📌 " if data.get("pinned") else "") + project)
            head.setData(Qt.UserRole, project)
            self.projects_list.addItem(head)
            for chat in data.get("chats", []):
                if chat in self.chats_history:
                    item = QListWidgetItem(f"        {chat}")
                    item.setData(Qt.UserRole, project)
                    item.setData(Qt.UserRole + 1, chat)
                    self.projects_list.addItem(item)
        self.projects_list.setFixedHeight(min(self.projects_list.count() * 38 + 8, 220))
        self.projects_list.setVisible(bool(self.projects))
        self.projects_empty.setVisible(not self.projects)

    def project_clicked(self, item):
        if not item.data(Qt.UserRole):
            self._show_old_projects = not getattr(self, "_show_old_projects", False)
            self._refresh_projects_list()
            return
        self.current_project = item.data(Qt.UserRole)
        chat = item.data(Qt.UserRole + 1)
        if chat:
            self.current_chat = chat
            self.reload_chat_ui()

    def project_menu(self, pos):
        item = self.projects_list.itemAt(pos)
        if not item or not item.data(Qt.UserRole):
            return
        name, chat = item.data(Qt.UserRole), item.data(Qt.UserRole + 1)
        data = self.projects[name]
        chats = data.setdefault("chats", [])
        menu = QMenu(self)
        if chat:
            actions = {"download_chat": "Скачать чат (.txt)", "remove": "Убрать из проекта"}
        else:
            actions = {"add": "Добавить текущий чат", "share": "Поделиться (копировать текст)",
                       "download": "Скачать (.txt)", "rename": "Переименовать",
                       "pin": "Открепить" if data.get("pinned") else "Закрепить",
                       "archive": "Разархивировать" if data.get("archived") else "Архивировать",
                       "delete": "Удалить проект"}
        keys = {menu.addAction(label): key for key, label in actions.items()}
        action = keys.get(menu.exec(self.projects_list.mapToGlobal(pos)))
        if not action:
            return

        def project_text():
            parts = [self.chat_as_text(c) for c in chats if c in self.chats_history]
            return f"Проект: {name}\n\n" + "\n\n".join(parts)

        if action == "download_chat":
            self.download_text(chat, self.chat_as_text(chat))
            return
        if action == "share":
            ui["QApplication"].clipboard().setText(project_text())
            ui["QMessageBox"].information(self, "Поделиться", "Текст проекта скопирован. Вставьте его куда нужно.")
            return
        if action == "download":
            self.download_text(name, project_text())
            return
        if action == "remove":
            chats.remove(chat)
        elif action == "add":
            if self.current_chat not in chats:
                chats.append(self.current_chat)
        elif action == "pin":
            data["pinned"] = not data.get("pinned")
        elif action == "archive":
            data["archived"] = not data.get("archived")
        elif action == "rename":
            new, ok = ui["QInputDialog"].getText(self, "Переименовать проект", "Новое название:", text=name)
            new = new.strip()
            if not ok or not new or new in self.projects:
                return
            self.projects[new] = self.projects.pop(name)
            if getattr(self, "current_project", None) == name:
                self.current_project = new
        elif action == "delete":
            box = ui["QMessageBox"]
            if box.question(self, "Удалить проект",
                            f"Удалить проект «{name}»? Чаты останутся в общем списке.") != box.Yes:
                return
            del self.projects[name]
            if getattr(self, "current_project", None) == name:
                self.current_project = None
        self._persist_projects()
        self._refresh_projects_list()
        self.refresh_chat_list()

    def rename_key(self, a, b):
        for p in getattr(self, "projects", {}).values():
            p["chats"] = [b if c == a else c for c in p.get("chats", [])]
        self._nav = [b if c == a else c for c in self._nav]
        old["_rename_chat_key"](self, a, b)
        self._persist_projects()
        self._refresh_projects_list()

    def show_library(self):
        dialog = ui["NexusDialog"](self)
        dialog.setWindowTitle("Библиотека")
        dialog.resize(640, 480)
        files = QListWidget()
        for chat, messages in self.chats_display_text.items():
            for _role, text in messages:
                path = None
                if str(text).startswith(ui["IMAGE_GEN_PREFIX"]):
                    path = ui["parse_image_gen_marker"](text)[0]
                elif str(text).startswith(ui["FILE_ATTACHMENT_PREFIX"]):
                    encoded = text[len(ui["FILE_ATTACHMENT_PREFIX"]):].partition("::")[0]
                    path = ui["_decode_file_attachment_path"](encoded)
                if path:
                    item = QListWidgetItem(f"{ui['os'].path.basename(path)}   ({chat})")
                    item.setData(Qt.UserRole, path)
                    files.addItem(item)
        if not files.count():
            files.addItem("Пока пусто: здесь появятся картинки и файлы из чатов.")
        files.itemDoubleClicked.connect(
            lambda i: i.data(Qt.UserRole) and self.open_file_attachment(i.data(Qt.UserRole)))
        QVBoxLayout(dialog).addWidget(files)
        dialog.exec()

    def show_plugins(self):
        dialog = ui["PluginSettingsDialog"](
            self.settings.get("plugins"), self, theme=self.settings.get("theme", "Тёмная"))
        if dialog.exec():
            self.settings["plugins"] = dialog.get_plugins()
            self._persist_chat_state()

    # ---------- картинки прямо в чате ----------
    def handle_image_gen(self, initial_prompt=""):
        prompt = initial_prompt if isinstance(initial_prompt, str) else ""
        prompt = prompt or self.input_field.text().strip()
        if prompt:
            generate(self, prompt)
        else:
            self._img_mode = True
            self.input_field.setPlaceholderText("Что нарисовать?")
            self.input_field.setFocus()

    def process_input(self, text):
        text = (text or "").strip()
        attached = self.attached_files or self.attached_image_path
        if text and not attached and (self._img_mode or ui["is_image_gen_request"](text)):
            generate(self, text)
        else:
            old["process_user_input"](self, text)

    def set_busy(self, busy):
        self.is_generating = busy
        self.input_field.setEnabled(not busy)
        self.voice_btn.setEnabled(not busy)
        self.set_status("THINKING" if busy else "ONLINE")

    def generate(self, prompt):
        if self.is_generating:
            return
        chat = self.current_chat
        self._img_mode = False
        self.input_field.clear()
        self.input_field.setPlaceholderText("Задайте вопрос…")
        self.chats_display_text[chat] += [("user", prompt), ("assistant", "* думает, рисую…*")]
        self.chats_history[chat].append({"role": "user", "content": prompt})
        set_busy(self, True)
        self.reload_chat_ui()
        key = ui["resolve_ai_config"](self.settings).get("api_key", "")
        worker = ui["ImageGenWorker"](
            prompt=prompt, settings={**self.settings, "api_key": key},
            size=ui["IMAGE_GEN_SIZES"][0], quality=ui["IMAGE_GEN_QUALITIES"][0],
            style=ui["IMAGE_GEN_STYLES"][0], parent=self)
        self._img_job = (worker, chat)
        worker.finished.connect(lambda ok, path, err: done(self, worker, prompt, ok, path, err))
        worker.start()

    def done(self, worker, prompt, ok, path, err):
        if not self._img_job or self._img_job[0] is not worker:
            return  # отменено
        finish(self, ui["make_image_gen_marker"](path, prompt) if ok and path
               else f"Не удалось создать изображение: {err}",
               "[Изображение создано]" if ok else f"[Ошибка изображения: {err}]")

    def finish(self, shown, stored):
        chat = self._img_job[1]
        self._img_job = None
        if chat in self.chats_display_text:  # чат могли удалить
            self.chats_display_text[chat][-1] = ("assistant", shown)
            self.chats_history[chat].append({"role": "assistant", "content": stored})
        set_busy(self, False)
        self.reload_chat_ui()
        self._persist_chat_state()

    def handle_send(self):
        if self._img_job:
            finish(self, "Генерация остановлена.", "Генерация остановлена.")
        else:
            old["handle_send"](self)

    def image_html(self, marker):
        return old["_image_gen_html"](self, marker).replace(
            '<img src="data:', '<img width="420" src="data:')

    # ---------- Computer Use в настройках ----------
    s_init, s_get = S.__init__, S.get_settings

    def settings_init(self, current, parent=None):
        s_init(self, current, parent)
        self.computer_check = QCheckBox("Computer Use (тихий режим агента)")
        self.computer_check.setChecked(bool(current.get("computer_use")))
        self._content_layout.addWidget(self.computer_check)
        split_into_tabs(self)

    def split_into_tabs(dialog):
        """Раскладывает настройки по вкладкам; граница раздела — его заголовок."""
        where = {"Кружок быстрого доступа": "Вид", "Оформление": "Вид", "Голос": "Голос",
                 "ИИ-провайдер и модель": "ИИ", "Доступ и приватность": "Доступ",
                 "Профиль": "Профиль"}
        tabs, pages = QTabWidget(), {}
        for name in ("ИИ", "Доступ", "Вид", "Голос", "Профиль"):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            page = QWidget(objectName="settingsContent")
            layout = pages[name] = QVBoxLayout(page)
            layout.setContentsMargins(14, 14, 14, 16)
            layout.setSpacing(10)
            layout.setAlignment(Qt.AlignTop)
            page.setMaximumWidth(700)
            scroll.setAlignment(Qt.AlignHCenter)
            scroll.setWidget(page)
            tabs.addTab(scroll, name)
        source, current = dialog._content_layout, "ИИ"
        while source.count():
            item = source.takeAt(0)
            widget = item.widget()
            if widget is dialog.computer_check:
                current = "Доступ"
            elif isinstance(widget, QLabel) and widget.objectName() == "sectionTitle":
                current = where.get(widget.text(), current)
            if widget:
                pages[current].addWidget(widget)
            elif item.layout():
                item.layout().setParent(None)
                pages[current].addLayout(item.layout())
        tabs.setStyleSheet(
            "QTabWidget::pane { border: none; }"
            "QTabBar::tab { background: transparent; border: none; border-radius: 8px;"
            " padding: 8px 18px; margin: 0 4px 6px 0; }"
            "QTabBar::tab:selected { background: rgba(128,128,128,0.28); font-weight: 600; }"
            "QTabBar::tab:hover { background: rgba(128,128,128,0.16); }")
        outer = dialog.layout()
        old_scroll = outer.itemAt(0).widget()
        # Узкая колонка по центру даже в широком окне.
        tabs.setStyleSheet(tabs.styleSheet() + "QTabWidget::tab-bar { alignment: center; }")
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        # Боковые поля равной ширины: слева название, справа крестик и «Сохранить».
        sides = []
        for stretch_index in range(2):
            side = QWidget()
            side.setMinimumWidth(170)
            sides.append((side, QVBoxLayout(side)))
        title = QLabel("Настройки Nexus")
        title.setStyleSheet("font-size: 17px; font-weight: 600;")
        sides[0][1].addWidget(title, 0, Qt.AlignTop | Qt.AlignLeft)
        close = QPushButton("×")
        close.setStyleSheet("background: transparent; border: none; font-size: 22px; padding: 0 8px;")
        close.setAutoDefault(False)
        close.clicked.connect(dialog.reject)
        sides[1][1].addWidget(close, 0, Qt.AlignRight)
        sides[1][1].addStretch()
        buttons = outer.itemAt(outer.count() - 1).layout()
        save = next((buttons.itemAt(i).widget() for i in range(buttons.count())
                     if isinstance(buttons.itemAt(i).widget(), QPushButton)), None) if buttons else None
        if save:
            sides[1][1].addWidget(save, 0, Qt.AlignLeft)
            sides[1][1].addSpacing(24)
            outer.removeItem(buttons)
        row_layout.addWidget(sides[0][0], 1)
        row_layout.addWidget(tabs, 100)
        row_layout.addWidget(sides[1][0], 1)
        outer.replaceWidget(old_scroll, row)
        outer.setContentsMargins(8, 4, 8, 4)
        old_scroll.hide()
        old_scroll.deleteLater()

    def settings_get(self):
        return {**s_get(self), "computer_use": self.computer_check.isChecked()}

    def handle_settings(self):
        self.settings["computer_use"] = self.computer_use_enabled
        old["handle_settings"](self)
        if self.settings.get("computer_use", False) != self.computer_use_enabled:
            self.toggle_computer_use(self.settings.get("computer_use", False))

    def stop_agent(self):
        old["_stop_agent_or_generation"](self)
        self.settings["computer_use"] = self.computer_use_enabled

    # ---------- своя верхняя строка окна ----------
    def build_titlebar(self):
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setContentsMargins(4, 4, 4, 4)  # края для изменения размера
        self.setMouseTracking(True)
        bar = self._titlebar = TitleBar()
        bar.setObjectName("titleBar")
        bar.setAttribute(Qt.WA_StyledBackground)
        row = QHBoxLayout(bar)
        row.setContentsMargins(4, 0, 0, 0)
        row.setSpacing(2)

        def button(text, callback=None, menu=None):
            b = QPushButton(text)
            b.setFlat(True)
            b.setFixedHeight(36)
            if callback:
                b.clicked.connect(lambda _=False: callback())
            if menu:
                b.clicked.connect(lambda _=False: menu.exec(b.mapToGlobal(b.rect().bottomLeft())))
            row.addWidget(b)
            return b

        row.addWidget(self.sidebar_toggle_btn)
        button("‹", lambda: go(self, -1))
        button("›", lambda: go(self, 1))
        field = self.input_field
        menus = {
            "Файл": (("Новый чат", self.create_new_chat), ("Импорт чата", self.import_chat_markdown),
                     ("Экспорт чата", lambda: self.share_chat(self.current_chat)),
                     ("Настройки", self.handle_settings), ("Выход", self.close)),
            "Правка": (("Отменить", field.undo), ("Вырезать", field.cut), ("Копировать", field.copy),
                       ("Вставить", field.paste), ("Выделить всё", field.selectAll)),
            "Вид": (("Боковая панель", self.toggle_sidebar), ("Развернуть окно", lambda: maximize(self))),
            "Справка": (("Как подключить API", self.show_api_guide),
                        ("Каталог плагинов", self.show_plugin_catalog)),
        }
        for title, items in menus.items():
            menu = QMenu(self)
            for text, cb in items:
                menu.addAction(text).triggered.connect(lambda _=False, f=cb: f())
            button(title, menu=menu)
        row.addStretch(1)
        for text, cb in (("—", self.showMinimized), ("❐", lambda: maximize(self)), ("✕", self.close)):
            button(text, cb).setFixedWidth(48)
        self.setMenuWidget(bar)
        bar.setCursor(Qt.ArrowCursor)
        self.centralWidget().setCursor(Qt.ArrowCursor)  # чтобы курсор рамки не «залипал»
        style_bar(self)

    class TitleBar(QWidget):
        def mousePressEvent(self, event):
            if event.button() == Qt.LeftButton:
                self.window().windowHandle().startSystemMove()

        def mouseDoubleClickEvent(self, event):
            maximize(self.window())

    def maximize(window):
        window.showNormal() if window.isMaximized() else window.showMaximized()

    def style_bar(self):
        bar = getattr(self, "_titlebar", None)
        if bar:
            bar.setStyleSheet(
                f"#titleBar {{ background: {T.BG_PANEL}; }}"
                f"QPushButton {{ background: transparent; border: none; color: {T.TEXT_MID}; padding: 0 12px; }}"
                f"QPushButton:hover {{ background: {T.BG_FIELD}; }}")

    def apply_styles(self):
        old["_apply_styles"](self)
        style_bar(self)

    def edges(self, pos):
        found = Qt.Edges()
        if pos.x() < 6: found |= Qt.LeftEdge
        if pos.x() > self.width() - 6: found |= Qt.RightEdge
        if pos.y() < 6: found |= Qt.TopEdge
        if pos.y() > self.height() - 6: found |= Qt.BottomEdge
        return found

    def mouse_press(self, event):
        e = edges(self, event.position())
        if e and event.button() == Qt.LeftButton and not self.isMaximized():
            self.windowHandle().startSystemResize(e)

    def mouse_move(self, event):
        e = edges(self, event.position())
        horizontal = bool(e & (Qt.LeftEdge | Qt.RightEdge))
        vertical = bool(e & (Qt.TopEdge | Qt.BottomEdge))
        if horizontal and vertical:
            diagonal = e in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge)
            self.setCursor(Qt.SizeFDiagCursor if diagonal else Qt.SizeBDiagCursor)
        elif horizontal or vertical:
            self.setCursor(Qt.SizeHorCursor if horizontal else Qt.SizeVerCursor)
        else:
            self.unsetCursor()

    # ---------- назад / вперёд ----------
    def reload_ui(self):
        old["reload_chat_ui"](self)
        if self.current_chat and (self._pos < 0 or self._nav[self._pos] != self.current_chat):
            self._nav = self._nav[:self._pos + 1] + [self.current_chat]
            self._pos = len(self._nav) - 1

    def go(self, step):
        i = self._pos + step
        while 0 <= i < len(self._nav):
            if self._nav[i] in self.chats_history:
                self._pos, self.current_chat = i, self._nav[i]
                self.refresh_chat_list(select_chat=self.current_chat)
                self.reload_chat_ui()
                return
            i += step

    for name, func in {
        "__init__": init, "handle_menu": handle_menu, "_show_side_menu": show_side_menu,
        "refresh_chat_list": refresh_chats, "_refresh_projects_list": refresh_projects,
        "_on_project_clicked": project_clicked, "_rename_chat_key": rename_key,
        "handle_image_gen": handle_image_gen, "process_user_input": process_input,
        "handle_send": handle_send, "_image_gen_html": image_html,
        "handle_settings": handle_settings, "_stop_agent_or_generation": stop_agent,
        "_apply_styles": apply_styles, "reload_chat_ui": reload_ui,
        "mousePressEvent": mouse_press, "mouseMoveEvent": mouse_move,
    }.items():
        setattr(W, name, func)
    S.__init__, S.get_settings = settings_init, settings_get
    polish(ui)


# ---------- значки, сворачивание разделов, анимации ----------
def make_icon(name, color):
    pm = QPixmap(48, 48)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)  # рисуем в сетке 24x24
    p.setPen(QPen(QColor(color), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

    def line(*xy):
        p.drawPolyline([QPointF(*xy[i:i + 2]) for i in range(0, len(xy), 2)])

    def box(x, y, w, h, r=2):
        p.drawRoundedRect(QRectF(x, y, w, h), r, r)

    if name == "new":
        line(11, 4, 6, 4, 4, 6, 4, 18, 6, 20, 18, 20, 20, 18, 20, 13)
        line(9, 15, 10, 11, 18, 3, 21, 6, 13, 14, 9, 15)
    elif name == "library":
        box(4, 4, 4, 16, 1)
        box(10, 4, 4, 16, 1)
        line(16, 5, 20, 19)
    elif name == "draw":
        line(4, 20, 5, 15, 16, 4, 20, 8, 9, 19, 4, 20)
        line(13.5, 6.5, 17.5, 10.5)
    elif name == "plugins":
        p.drawEllipse(QPointF(12, 12), 3.5, 3.5)
        p.drawArc(QRectF(3.5, 3.5, 17, 17), -40 * 16, 320 * 16)
        line(15.5, 8.5, 15.5, 13.5, 17, 15.5, 19.5, 15)
    elif name == "more":
        for x in (7.5, 16.5):
            for y in (7.5, 16.5):
                p.drawEllipse(QPointF(x, y), 2.8, 2.8)
    elif name == "search":
        p.drawEllipse(QPointF(10.5, 10.5), 6, 6)
        line(15, 15, 20, 20)
    elif name == "folder":
        line(3, 18, 3, 6, 9, 6, 11, 8.5, 21, 8.5, 21, 18, 3, 18)
    elif name == "down":
        line(8, 10, 12, 14, 16, 10)
    elif name == "right":
        line(10, 8, 14, 12, 10, 16)
    elif name == "min":
        line(5, 12, 19, 12)
    elif name == "max":
        box(5, 5, 14, 14)
    elif name == "restore":
        box(5, 8, 11, 11)
        line(8.5, 5, 16.5, 5, 19, 7.5, 19, 15.5)
    elif name == "close":
        line(5, 5, 19, 19)
        line(19, 5, 5, 19)
    p.end()
    return QIcon(pm)


def polish(ui):
    W, T = ui["NexusWindow"], ui["JarvisTheme"]
    old = {n: getattr(W, n) for n in ("__init__", "_apply_styles", "_refresh_projects_list",
                                      "_show_side_menu", "handle_settings", "changeEvent")}

    def animate(widget, start, end, prop=b"maximumHeight", done=None, ms=220):
        running = getattr(widget, "_anim", None)
        if running:
            running.stop()
        anim = widget._anim = QPropertyAnimation(widget, prop, widget)
        anim.setDuration(ms)
        anim.setEasingCurve(QEasingCurve.InOutCubic)
        anim.setStartValue(start)
        anim.setEndValue(end)
        if done:
            anim.finished.connect(done)
        anim.start()

    def parts(self, key):
        if key == "recent":
            return [self.history_list]
        return [self.projects_list] if self.projects else [self.projects_empty]

    def full_height(self, widget):
        if widget is self.projects_list:
            return min(widget.count() * 38 + 8, 220)
        return 30

    def settle(self, widget):
        """Возвращает обычные размеры после анимации."""
        if widget is self.history_list:
            widget.setMinimumHeight(120)
            widget.setMaximumHeight(16777215)
        elif widget is self.projects_list:
            widget.setFixedHeight(full_height(self, widget))
        else:
            widget.setMaximumHeight(16777215)

    def toggle(self, key):
        collapse = key not in self._collapsed
        self._collapsed ^= {key}
        self.settings["collapsed"] = list(self._collapsed)
        self._toggles[key].setIcon(make_icon("right" if collapse else "down", T.TEXT_DIM))
        for w in parts(self, key):
            if collapse:
                start = w.height()
                w.setMinimumHeight(0)
                animate(w, start, 0, done=w.hide)
            else:
                target = full_height(self, w)
                if w is self.history_list:
                    side = self.sidebar_widget.layout()
                    target = max(120, side.itemAt(side.count() - 1).geometry().height())
                w.setMinimumHeight(0)
                w.setMaximumHeight(0)
                w.show()
                animate(w, 0, target, done=lambda w=w: settle(self, w))
        self._persist_chat_state()

    def refresh_projects(self):
        old["_refresh_projects_list"](self)
        for i in range(self.projects_list.count()):
            item = self.projects_list.item(i)
            if item.data(Qt.UserRole) and not item.data(Qt.UserRole + 1):
                item.setIcon(make_icon("folder", T.TEXT_BRIGHT))
        if "projects" in getattr(self, "_collapsed", ()):
            self.projects_list.hide()
            self.projects_empty.hide()

    def paint_icons(self):
        if not hasattr(self, "_toggles"):
            return
        for button, name in self._icons:
            button.setIcon(make_icon(name, T.TEXT_BRIGHT))
        for key, button in self._toggles.items():
            button.setIcon(make_icon("right" if key in self._collapsed else "down", T.TEXT_DIM))
            button.setStyleSheet(
                f"QPushButton {{ background: transparent; border: none; text-align: left;"
                f" color: {T.TEXT_DIM}; font-weight: 600; font-size: 12px; padding: 4px 0; }}"
                f"QPushButton:hover {{ color: {T.TEXT_BRIGHT}; }}")
        self._close_btn.setStyleSheet("QPushButton:hover { background: #c42b1c; }")

    def init(self):
        self._collapsed = set()
        old["__init__"](self)
        self._icons, self._toggles = [], {}
        names = {"Новый чат": "new", "Библиотека": "library", "Плагины": "plugins",
                 "Нарисовать": "draw",
                 "Ещё": "more", "⌕": "search"}
        for button in self.sidebar_widget.findChildren(QPushButton):
            for label, name in names.items():
                if button.text().endswith(label):
                    button.setText("" if name == "search" else "  " + label)
                    button.setIconSize(QSize(20, 20))
                    self._icons.append((button, name))
                    break
        # кнопки окна в стиле Windows 11
        for button in self._titlebar.findChildren(QPushButton):
            name = {"—": "min", "❐": "restore" if self.isMaximized() else "max",
                    "✕": "close"}.get(button.text())
            if name:
                button.setText("")
                button.setIconSize(QSize(18, 18))
                self._icons.append((button, name))
                if name == "close":
                    self._close_btn = button
                elif name != "min":
                    self._max_btn = button
        # заголовки разделов становятся кнопками
        side = self.sidebar_widget.layout()
        for i in range(side.count()):
            row = side.itemAt(i).layout()
            label = row.itemAt(0).widget() if row else None
            key = {"Проекты": "projects", "Недавние": "recent"}.get(
                label.text() if isinstance(label, QLabel) else "")
            if key:
                label.hide()
                button = QPushButton(label.text())
                button.setLayoutDirection(Qt.RightToLeft)  # стрелка справа от текста
                button.setCursor(Qt.PointingHandCursor)
                button.clicked.connect(lambda _=False, k=key: toggle(self, k))
                row.insertWidget(0, button)
                self._toggles[key] = button
        side.setStretchFactor(self.history_list, 100)
        side.addStretch(1)
        for key in self.settings.get("collapsed", []):
            if key in self._toggles:
                self._collapsed.add(key)
                for w in parts(self, key):
                    w.hide()
        paint_icons(self)
        self._refresh_projects_list()

    def apply_styles(self):
        old["_apply_styles"](self)
        paint_icons(self)

    def show_side_menu(self, menu):
        old["_show_side_menu"](self, menu)
        tree = self._side_menu
        self.sidebar_widget.layout().setStretchFactor(tree, 100)
        effect = QGraphicsOpacityEffect(tree)
        tree.setGraphicsEffect(effect)
        animate(effect, 0.0, 1.0, b"opacity", lambda: tree.setGraphicsEffect(None))

    def handle_settings(self):
        old["handle_settings"](self)
        self.settings["collapsed"] = list(self._collapsed)

    def change_event(self, event):
        old["changeEvent"](self, event)
        button = getattr(self, "_max_btn", None)
        if button and event.type() == QEvent.WindowStateChange:
            button.setIcon(make_icon("restore" if self.isMaximized() else "max", T.TEXT_BRIGHT))
            self._icons = [(b, ("restore" if self.isMaximized() else "max") if b is button else n)
                           for b, n in self._icons]

    for name, func in {"__init__": init, "_apply_styles": apply_styles,
                       "_refresh_projects_list": refresh_projects, "_show_side_menu": show_side_menu,
                       "handle_settings": handle_settings, "changeEvent": change_event}.items():
        setattr(W, name, func)
