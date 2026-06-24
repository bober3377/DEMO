"""
Главное приложение «Мастер пол» — подсистема работы с партнёрами.

Реализует:
- вывод списка партнёров из базы данных (с расчётом скидки);
- добавление и редактирование данных партнёра;
- просмотр истории реализации продукции партнёром.

Интерфейс оформлен согласно руководству по стилю (Приложение 2):
шрифт Segoe UI, основной фон #FFFFFF, дополнительный #F4E8D3,
акцент #67BA80, логотип и иконка из ресурсов.

==================================================================
ЧТО МЕНЯТЬ ПОД ДРУГОЕ ЗАДАНИЕ (краткая карта файла):
- COLOR_BG / COLOR_SECONDARY / COLOR_ACCENT / FONT_NAME
                  -> цвета и шрифт из руководства по стилю задания
- resources/logo.png, resources/app.ico
                  -> замени файлы (имена оставь те же)
- PartnerApp._build_card   -> что показывать в карточке партнёра
- PartnerForm._build_form  -> переменная fields: поля формы
- PartnerForm._validate    -> правила проверки ввода
- SalesHistory             -> столбцы окна истории
Подробный разбор — в файле ШПАРГАЛКА.md
==================================================================
"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

import database as db

# Цвета из руководства по стилю.
COLOR_BG = "#FFFFFF"
COLOR_SECONDARY = "#F4E8D3"
COLOR_ACCENT = "#67BA80"
FONT_NAME = "Segoe UI"

RESOURCES_DIR = os.path.join(os.path.dirname(__file__), "resources")
LOGO_PATH = os.path.join(RESOURCES_DIR, "logo.png")
ICON_PATH = os.path.join(RESOURCES_DIR, "app.ico")


class PartnerApp(tk.Tk):
    """Главное окно — список партнёров."""

    def __init__(self):
        super().__init__()
        self.title("Мастер пол — Партнёры")
        self.configure(bg=COLOR_BG)
        self.geometry("700x650")
        self._set_icon()

        self.all_partners = []  # полный список из базы (для поиска/фильтра)

        self._build_header()
        self._build_toolbar()   # панель поиска, фильтра, сортировки
        self._build_partner_list()
        self.load_partners()

    def _set_icon(self):
        """Устанавливает иконку приложения, если это возможно."""
        try:
            self.iconbitmap(ICON_PATH)
        except Exception:
            pass  # На некоторых платформах .ico не поддерживается.

    def _build_header(self):
        """Шапка с логотипом компании и кнопкой добавления."""
        header = tk.Frame(self, bg=COLOR_BG)
        header.pack(fill="x", padx=20, pady=15)

        # Логотип компании из ресурсов (не искажаем пропорции).
        try:
            self.logo_img = tk.PhotoImage(file=LOGO_PATH)
            # Уменьшаем для шапки, сохраняя пропорции.
            factor = max(1, self.logo_img.width() // 64)
            self.logo_img = self.logo_img.subsample(factor, factor)
            tk.Label(header, image=self.logo_img, bg=COLOR_BG).pack(side="left")
        except Exception:
            pass

        tk.Label(header, text="Партнёры компании", bg=COLOR_BG,
                 font=(FONT_NAME, 16, "bold")).pack(side="left", padx=15)

        add_btn = tk.Button(header, text="Добавить партнёра",
                            bg=COLOR_ACCENT, fg="white",
                            font=(FONT_NAME, 10), relief="flat",
                            padx=12, pady=6, cursor="hand2",
                            command=self.open_add_form)
        add_btn.pack(side="right")

    def _build_toolbar(self):
        """Панель с поиском, фильтром по типу и сортировкой.

        Эти механики часто добавляют на экзамене. Все они работают
        с уже загруженным списком self.all_partners — без новых
        запросов к базе. Любое изменение вызывает self.refresh().
        """
        toolbar = tk.Frame(self, bg=COLOR_BG)
        toolbar.pack(fill="x", padx=20, pady=(0, 10))

        # --- Поиск по наименованию ---
        tk.Label(toolbar, text="Поиск:", bg=COLOR_BG,
                 font=(FONT_NAME, 10)).pack(side="left")
        self.search_var = tk.StringVar()
        search_entry = tk.Entry(toolbar, textvariable=self.search_var,
                                font=(FONT_NAME, 10), width=20)
        search_entry.pack(side="left", padx=(5, 15))
        # trace_add вызывает refresh при каждом изменении текста.
        self.search_var.trace_add("write", lambda *a: self.refresh())

        # --- Фильтр по типу партнёра (выпадающий список) ---
        tk.Label(toolbar, text="Тип:", bg=COLOR_BG,
                 font=(FONT_NAME, 10)).pack(side="left")
        self.filter_var = tk.StringVar(value="Все типы")
        self.filter_combo = ttk.Combobox(
            toolbar, textvariable=self.filter_var, state="readonly",
            font=(FONT_NAME, 10), width=12, values=["Все типы"])
        self.filter_combo.pack(side="left", padx=(5, 15))
        self.filter_combo.bind("<<ComboboxSelected>>",
                               lambda e: self.refresh())

        # --- Сортировка (выпадающий список) ---
        tk.Label(toolbar, text="Сортировка:", bg=COLOR_BG,
                 font=(FONT_NAME, 10)).pack(side="left")
        self.sort_var = tk.StringVar(value="По имени")
        sort_combo = ttk.Combobox(
            toolbar, textvariable=self.sort_var, state="readonly",
            font=(FONT_NAME, 10), width=14,
            values=["По имени", "По рейтингу", "По скидке"])
        sort_combo.pack(side="left", padx=5)
        sort_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh())

    def _build_partner_list(self):
        """Прокручиваемая область со списком карточек партнёров."""
        container = tk.Frame(self, bg=COLOR_BG)
        container.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        canvas = tk.Canvas(container, bg=COLOR_BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical",
                                  command=canvas.yview)
        self.list_frame = tk.Frame(canvas, bg=COLOR_BG)

        self.list_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.list_frame, anchor="nw",
                             width=640)
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def load_partners(self):
        """Загружает партнёров из базы данных и отображает карточки."""
        try:
            self.all_partners = db.get_partners()  # сохраняем полный список
        except Exception as error:
            messagebox.showerror(
                "Ошибка подключения",
                "Не удалось загрузить данные из базы.\n"
                "Проверьте настройки подключения в database.py.\n\n"
                f"Подробности: {error}")
            return

        # Заполняем варианты фильтра по типу из реальных данных.
        types = sorted({p["type"] for p in self.all_partners})
        self.filter_combo["values"] = ["Все типы"] + types

        # Показываем список с учётом текущих поиска/фильтра/сортировки.
        self.refresh()

    def _render(self, partners):
        """Перерисовывает карточки для переданного списка партнёров."""
        # Очищаем старые карточки перед обновлением.
        for widget in self.list_frame.winfo_children():
            widget.destroy()
        for partner in partners:
            self._build_card(partner)

    def refresh(self):
        """Применяет поиск, фильтр и сортировку, затем перерисовывает.

        Работает с копией полного списка self.all_partners.
        Условия применяются по цепочке, поэтому все механики
        работают вместе и не мешают друг другу.
        """
        data = list(self.all_partners)

        # 1. Поиск по наименованию (если поле не пустое).
        text = self.search_var.get().lower().strip()
        if text:
            data = [p for p in data if text in p["name"].lower()]

        # 2. Фильтр по типу партнёра.
        selected = self.filter_var.get()
        if selected and selected != "Все типы":
            data = [p for p in data if p["type"] == selected]

        # 3. Сортировка по выбранному полю.
        choice = self.sort_var.get()
        if choice == "По рейтингу":
            data.sort(key=lambda p: p["rating"], reverse=True)
        elif choice == "По скидке":
            data.sort(key=lambda p: p["discount"], reverse=True)
        else:
            data.sort(key=lambda p: p["name"])

        self._render(data)

    def _build_card(self, partner):
        """Создаёт карточку партнёра по макету из задания."""
        card = tk.Frame(self.list_frame, bg=COLOR_BG,
                        highlightbackground="#CCCCCC",
                        highlightthickness=1)
        card.pack(fill="x", pady=6, ipady=8, ipadx=10)
        card.bind("<Button-1>",
                  lambda e, pid=partner["id"]: self.open_edit_form(pid))

        # Левая часть: тип, наименование, директор, телефон, рейтинг.
        left = tk.Frame(card, bg=COLOR_BG)
        left.pack(side="left", fill="x", expand=True, padx=5)

        title = f"{partner['type']} | {partner['name']}"
        tk.Label(left, text=title, bg=COLOR_BG,
                 font=(FONT_NAME, 13, "bold")).pack(anchor="w")
        tk.Label(left, text=partner["director"], bg=COLOR_BG,
                 font=(FONT_NAME, 9)).pack(anchor="w")
        tk.Label(left, text=partner["phone"], bg=COLOR_BG,
                 font=(FONT_NAME, 9)).pack(anchor="w")
        tk.Label(left, text=f"Рейтинг: {partner['rating']}", bg=COLOR_BG,
                 font=(FONT_NAME, 9)).pack(anchor="w")

        # Правая часть: скидка партнёра, кнопки истории и удаления.
        right = tk.Frame(card, bg=COLOR_BG)
        right.pack(side="right", padx=15)
        tk.Label(right, text=f"{partner['discount']}%", bg=COLOR_BG,
                 font=(FONT_NAME, 14, "bold")).pack()
        tk.Button(right, text="История", bg=COLOR_SECONDARY,
                  font=(FONT_NAME, 8), relief="flat", cursor="hand2",
                  command=lambda pid=partner["id"], nm=partner["name"]:
                      self.open_history(pid, nm)).pack(pady=(4, 0))
        tk.Button(right, text="Удалить", bg="#E5736A", fg="white",
                  font=(FONT_NAME, 8), relief="flat", cursor="hand2",
                  command=lambda pid=partner["id"], nm=partner["name"]:
                      self.delete_partner(pid, nm)).pack(pady=(4, 0))

        # Клик по дочерним элементам тоже открывает редактирование.
        for child in left.winfo_children():
            child.bind("<Button-1>",
                       lambda e, pid=partner["id"]: self.open_edit_form(pid))

    def open_add_form(self):
        """Открывает форму добавления нового партнёра."""
        PartnerForm(self, partner_id=None)

    def open_edit_form(self, partner_id):
        """Открывает форму редактирования партнёра."""
        PartnerForm(self, partner_id=partner_id)

    def open_history(self, partner_id, partner_name):
        """Открывает окно истории реализации продукции партнёром."""
        SalesHistory(self, partner_id, partner_name)

    def delete_partner(self, partner_id, partner_name):
        """Удаляет партнёра после подтверждения пользователя."""
        # Спрашиваем подтверждение — удаление необратимо.
        confirm = messagebox.askyesno(
            "Подтверждение удаления",
            f"Удалить партнёра «{partner_name}»?\n\n"
            "Вместе с ним будет удалена история его продаж.\n"
            "Это действие нельзя отменить.")
        if not confirm:
            return

        try:
            db.delete_partner(partner_id)
        except Exception as error:
            messagebox.showerror(
                "Ошибка удаления",
                f"Не удалось удалить партнёра.\n\nПодробности: {error}")
            return

        messagebox.showinfo("Готово", "Партнёр удалён.")
        # Перезагружаем список из базы.
        self.load_partners()


class SalesHistory(tk.Toplevel):
    """Окно истории реализации продукции партнёром (Модуль 4)."""

    def __init__(self, master, partner_id, partner_name):
        super().__init__(master)
        self.configure(bg=COLOR_BG)
        self.geometry("520x420")
        self.title(f"История продаж — {partner_name}")
        try:
            self.iconbitmap(ICON_PATH)
        except Exception:
            pass

        tk.Label(self, text=f"История реализации: {partner_name}",
                 bg=COLOR_BG, font=(FONT_NAME, 13, "bold")).pack(
                     anchor="w", padx=20, pady=15)

        # Таблица: продукция, количество, дата продажи.
        columns = ("product", "quantity", "date")
        tree = ttk.Treeview(self, columns=columns, show="headings")
        tree.heading("product", text="Продукция")
        tree.heading("quantity", text="Количество")
        tree.heading("date", text="Дата продажи")
        tree.column("product", width=260)
        tree.column("quantity", width=100, anchor="center")
        tree.column("date", width=110, anchor="center")
        tree.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        try:
            sales = db.get_partner_sales(partner_id)
            for product, quantity, sale_date in sales:
                tree.insert("", "end",
                            values=(product, quantity, sale_date))
        except Exception as error:
            messagebox.showerror(
                "Ошибка", f"Не удалось загрузить историю.\n\n{error}")


class PartnerForm(tk.Toplevel):
    """Форма добавления/редактирования партнёра в отдельном окне."""

    def __init__(self, master, partner_id=None):
        super().__init__(master)
        self.master_app = master
        self.partner_id = partner_id
        self.configure(bg=COLOR_BG)
        self.geometry("450x560")

        is_edit = partner_id is not None
        self.title("Редактирование партнёра" if is_edit
                   else "Добавление партнёра")
        try:
            self.iconbitmap(ICON_PATH)
        except Exception:
            pass

        self._build_form()
        if is_edit:
            self._load_data()

    def _build_form(self):
        """Создаёт поля формы."""
        frame = tk.Frame(self, bg=COLOR_BG)
        frame.pack(fill="both", expand=True, padx=25, pady=20)

        self.entries = {}
        fields = [
            ("name", "Наименование"),
            ("rating", "Рейтинг"),
            ("director", "ФИО директора"),
            ("email", "Email"),
            ("phone", "Телефон"),
            ("address", "Адрес"),
            ("inn", "ИНН"),
        ]

        # Тип партнёра — выпадающий список.
        tk.Label(frame, text="Тип партнёра", bg=COLOR_BG,
                 font=(FONT_NAME, 10)).pack(anchor="w", pady=(0, 2))
        self.type_var = tk.StringVar()
        try:
            types = db.get_partner_types()
        except Exception:
            types = ["ЗАО", "ООО", "ПАО", "ОАО"]
        self.type_combo = ttk.Combobox(frame, textvariable=self.type_var,
                                       values=types, font=(FONT_NAME, 10))
        self.type_combo.pack(fill="x", pady=(0, 10))

        for key, label in fields:
            tk.Label(frame, text=label, bg=COLOR_BG,
                     font=(FONT_NAME, 10)).pack(anchor="w", pady=(0, 2))
            entry = tk.Entry(frame, font=(FONT_NAME, 10))
            entry.pack(fill="x", pady=(0, 10))
            self.entries[key] = entry

        save_btn = tk.Button(frame, text="Сохранить", bg=COLOR_ACCENT,
                             fg="white", font=(FONT_NAME, 11), relief="flat",
                             padx=15, pady=8, cursor="hand2",
                             command=self.save)
        save_btn.pack(pady=15)

    def _load_data(self):
        """Подгружает данные партнёра в поля при редактировании."""
        try:
            data = db.get_partner(self.partner_id)
        except Exception as error:
            messagebox.showerror("Ошибка", f"Не удалось загрузить: {error}")
            self.destroy()
            return

        if data is None:
            messagebox.showerror("Ошибка", "Партнёр не найден.")
            self.destroy()
            return

        self.type_var.set(data["type"] or "")
        for key, entry in self.entries.items():
            value = data.get(key)
            entry.delete(0, tk.END)
            entry.insert(0, "" if value is None else str(value))

    def _validate(self):
        """Проверяет введённые данные. Возвращает словарь или None."""
        name = self.entries["name"].get().strip()
        if not name:
            messagebox.showwarning(
                "Проверка данных",
                "Укажите наименование партнёра.\n"
                "Поле «Наименование» не может быть пустым.")
            return None

        if not self.type_var.get().strip():
            messagebox.showwarning(
                "Проверка данных", "Выберите тип партнёра из списка.")
            return None

        # Рейтинг должен быть целым неотрицательным числом.
        rating_text = self.entries["rating"].get().strip()
        try:
            rating = int(rating_text)
            if rating < 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning(
                "Проверка данных",
                "Рейтинг должен быть целым неотрицательным числом.\n"
                "Исправьте значение в поле «Рейтинг».")
            return None

        return {
            "type": self.type_var.get().strip(),
            "name": name,
            "director": self.entries["director"].get().strip(),
            "email": self.entries["email"].get().strip(),
            "phone": self.entries["phone"].get().strip(),
            "address": self.entries["address"].get().strip(),
            "inn": self.entries["inn"].get().strip(),
            "rating": rating,
        }

    def save(self):
        """Сохраняет данные партнёра (добавление или обновление)."""
        data = self._validate()
        if data is None:
            return

        try:
            if self.partner_id is None:
                db.add_partner(data)
                messagebox.showinfo("Готово", "Партнёр успешно добавлен.")
            else:
                db.update_partner(self.partner_id, data)
                messagebox.showinfo("Готово", "Данные партнёра обновлены.")
        except Exception as error:
            messagebox.showerror(
                "Ошибка сохранения",
                f"Не удалось сохранить данные.\n\nПодробности: {error}")
            return

        # Обновляем список на главной форме.
        self.master_app.load_partners()
        self.destroy()


if __name__ == "__main__":
    app = PartnerApp()
    app.mainloop()
