"""Система учёта студентов (Python 3.8+, Tkinter, SQLite). Запуск: python student_system.py

Цель: учёт студентов и их успеваемости.
Функции: добавление, изменение, удаление студентов и оценок, поиск, фильтр по группе,
сортировка, статистика, экспорт в CSV.
Архитектура: класс Database (данные) и класс App (интерфейс).
База: students(id, full_name, group_name, course) 1:N grades(id, student_id, subject, score).
Горячие клавиши: Ctrl+N - новая карточка, Ctrl+S - сохранить, Ctrl+F - поиск.
"""
import csv
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

BG, CARD, DARK, TEXT, MUTED, ACCENT = "#f1f5f9", "#ffffff", "#1e293b", "#0f172a", "#64748b", "#2563eb"
FONT = "Segoe UI"


class Database:
    def __init__(self, path="students.db"):
        self.conn = sqlite3.connect(path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS students(
                id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL,
                group_name TEXT NOT NULL, course INTEGER NOT NULL CHECK(course BETWEEN 1 AND 6));
            CREATE TABLE IF NOT EXISTS grades(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                subject TEXT NOT NULL, score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 100));
        """)

    def run(self, sql, args=()):
        with self.conn:
            return self.conn.execute(sql, args).lastrowid

    def save_student(self, sid, name, group, course):
        if sid is None:
            return self.run("INSERT INTO students(full_name, group_name, course) VALUES(?,?,?)",
                            (name, group, course))
        self.run("UPDATE students SET full_name=?, group_name=?, course=? WHERE id=?",
                 (name, group, course, sid))
        return sid

    def students(self, search="", group=None):
        rows = self.conn.execute("""
            SELECT s.id, s.full_name, s.group_name, s.course, ROUND(AVG(g.score), 1)
            FROM students s LEFT JOIN grades g ON g.student_id = s.id
            GROUP BY s.id ORDER BY s.full_name""").fetchall()
        q = search.casefold()
        return [r for r in rows if (group is None or r[2] == group)
                and (q in r[1].casefold() or q in r[2].casefold())]

    def grades(self, sid):
        return self.conn.execute("SELECT id, subject, score FROM grades WHERE student_id=? "
                                 "ORDER BY subject", (sid,)).fetchall()


class App(tk.Tk):
    COLUMNS = ("ФИО", "Группа", "Курс", "Средний балл")

    def __init__(self):
        super().__init__()
        self.title("Система учёта студентов")
        self.geometry("1150x680")
        self.minsize(1000, 620)
        self.configure(bg=BG)
        self.db = Database()
        self.sid = None
        self.sort_col, self.reverse = 0, False
        self.setup_style()
        self.build_header()
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        self.build_side(body)
        self.build_table(body)
        self.status = tk.Label(self, bg=BG, fg=MUTED, anchor="w", font=(FONT, 9))
        self.status.pack(fill="x", padx=16, pady=(0, 8))
        self.bind("<Control-n>", lambda e: self.clear())
        self.bind("<Control-s>", lambda e: self.save())
        self.bind("<Control-f>", lambda e: self.search_entry.focus_set())
        self.refresh()

    def setup_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", font=(FONT, 10))
        s.configure("Treeview", rowheight=32, background=CARD, fieldbackground=CARD,
                    foreground=TEXT, borderwidth=0)
        s.configure("Treeview.Heading", font=(FONT, 10, "bold"), background="#e2e8f0", padding=8)
        s.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", "white")])

    def button(self, parent, text, command, color=ACCENT):
        return tk.Button(parent, text=text, command=command, bg=color, fg="white",
                         activebackground=DARK, activeforeground="white", relief="flat",
                         font=(FONT, 10, "bold"), padx=12, pady=6, cursor="hand2")

    def build_header(self):
        header = tk.Frame(self, bg=DARK)
        header.pack(fill="x")
        tk.Label(header, text="🎓 Учёт студентов", bg=DARK, fg="white",
                 font=(FONT, 18, "bold")).pack(side="left", padx=16, pady=14)
        self.button(header, "Экспорт в CSV", self.export).pack(side="right", padx=16)
        cards = tk.Frame(self, bg=BG)
        cards.pack(fill="x", padx=10, pady=12)
        self.stats = []
        for title in ("Студентов", "Групп", "Средний балл", "Отличников (от 90)"):
            card = tk.Frame(cards, bg=CARD, padx=16, pady=8)
            card.pack(side="left", fill="x", expand=True, padx=6)
            tk.Label(card, text=title, bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w")
            value = tk.Label(card, bg=CARD, fg=ACCENT, font=(FONT, 20, "bold"))
            value.pack(anchor="w")
            self.stats.append(value)

    def field(self, parent, label):
        tk.Label(parent, text=label, bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w")
        entry = ttk.Entry(parent, font=(FONT, 10))
        entry.pack(fill="x", pady=(0, 4))
        return entry

    def build_side(self, body):
        side = tk.Frame(body, bg=CARD, padx=14, pady=10, width=310)
        side.pack(side="right", fill="y", padx=(12, 0))
        side.pack_propagate(False)
        self.card_title = tk.Label(side, bg=CARD, fg=TEXT, font=(FONT, 13, "bold"))
        self.card_title.pack(anchor="w")
        self.name = self.field(side, "ФИО")
        self.group = self.field(side, "Группа")
        self.course = self.field(side, "Курс (1–6)")
        row = tk.Frame(side, bg=CARD)
        row.pack(fill="x", pady=4)
        self.button(row, "Сохранить", self.save).pack(side="left")
        self.button(row, "Новый", self.clear, MUTED).pack(side="left", padx=4)
        self.button(row, "Удалить", self.delete, "#dc2626").pack(side="right")
        ttk.Separator(side).pack(fill="x", pady=6)
        self.subject = self.field(side, "Предмет")
        self.score = self.field(side, "Балл (0–100)")
        self.score.bind("<Return>", lambda e: self.add_grade())
        row = tk.Frame(side, bg=CARD)
        row.pack(fill="x", pady=4)
        self.button(row, "Добавить оценку", self.add_grade, "#16a34a").pack(side="left")
        self.button(row, "Убрать", self.delete_grade, MUTED).pack(side="right")
        self.marks = ttk.Treeview(side, columns=("s", "m"), show="headings", height=3)
        self.marks.heading("s", text="Предмет")
        self.marks.heading("m", text="Балл")
        self.marks.column("s", width=200)
        self.marks.column("m", width=60, anchor="center")
        self.marks.pack(fill="both", expand=True)

    def build_table(self, body):
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        bar = tk.Frame(left, bg=BG)
        bar.pack(fill="x", pady=(0, 8))
        tk.Label(bar, text="Поиск:", bg=BG, fg=MUTED).pack(side="left")
        self.search = tk.StringVar()
        self.search_entry = ttk.Entry(bar, textvariable=self.search, width=30)
        self.search_entry.pack(side="left", padx=6)
        self.filter = ttk.Combobox(bar, state="readonly", width=16)
        self.filter.pack(side="right")
        tk.Label(bar, text="Группа:", bg=BG, fg=MUTED).pack(side="right", padx=6)
        self.search.trace_add("write", lambda *_: self.refresh())
        self.filter.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        self.table = ttk.Treeview(left, columns=self.COLUMNS, show="headings", selectmode="browse")
        for i, (col, width) in enumerate(zip(self.COLUMNS, (280, 100, 60, 120))):
            self.table.heading(col, text=col, command=lambda i=i: self.sort(i))
            self.table.column(col, width=width, anchor="w" if i == 0 else "center")
        self.table.tag_configure("odd", background="#f8fafc")
        scroll = ttk.Scrollbar(left, command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", self.on_select)

    def refresh(self):
        everyone = self.db.students()
        groups = sorted({r[2] for r in everyone})
        self.filter["values"] = ["Все группы"] + groups
        if self.filter.get() not in groups:
            self.filter.set("Все группы")
        group = self.filter.get() if self.filter.get() in groups else None
        rows = self.db.students(self.search.get(), group)
        key = self.sort_col + 1
        rows.sort(key=lambda r: r[key].casefold() if isinstance(r[key], str)
                  else (-1 if r[key] is None else r[key]), reverse=self.reverse)
        self.table.delete(*self.table.get_children())
        for n, r in enumerate(rows):
            avg = "—" if r[4] is None else r[4]
            self.table.insert("", "end", iid=str(r[0]), values=(r[1], r[2], r[3], avg),
                              tags=("odd",) if n % 2 else ())
        marked = [r[4] for r in everyone if r[4] is not None]
        values = (len(everyone), len(groups),
                  round(sum(marked) / len(marked), 1) if marked else "—",
                  sum(m >= 90 for m in marked))
        for label, value in zip(self.stats, values):
            label["text"] = value
        self.status["text"] = f"Показано: {len(rows)} из {len(everyone)}"
        if self.sid is not None and self.table.exists(str(self.sid)):
            self.table.selection_set(str(self.sid))
        self.show_card()

    def sort(self, col):
        self.reverse = not self.reverse if col == self.sort_col else False
        self.sort_col = col
        self.refresh()

    def show_card(self):
        self.card_title["text"] = "Новый студент" if self.sid is None else "Карточка студента"
        self.marks.delete(*self.marks.get_children())
        if self.sid is not None:
            for gid, subject, score in self.db.grades(self.sid):
                self.marks.insert("", "end", iid=str(gid), values=(subject, score))

    def fill(self, *values):
        for entry, value in zip((self.name, self.group, self.course), values):
            entry.delete(0, "end")
            entry.insert(0, value)

    def on_select(self, _event):
        selected = self.table.selection()
        # повторное выделение после обновления не должно стирать набранный текст
        if selected and int(selected[0]) != self.sid:
            self.sid = int(selected[0])
            self.fill(*self.table.item(selected[0], "values")[:3])
            self.show_card()

    def clear(self):
        self.sid = None
        self.table.selection_set(())
        self.fill("", "", "")
        self.show_card()
        self.name.focus_set()

    def save(self):
        name, group, course = (e.get().strip() for e in (self.name, self.group, self.course))
        if not name or not group or course not in list("123456"):
            messagebox.showerror("Ошибка", "Заполните ФИО, группу и курс (1–6)")
            return
        self.sid = self.db.save_student(self.sid, name, group, int(course))
        self.refresh()
        self.status["text"] = f"Сохранено: {name}"

    def delete(self):
        if self.sid is None:
            messagebox.showwarning("Внимание", "Выберите студента")
        elif messagebox.askyesno("Удаление", "Удалить студента и все его оценки?"):
            self.db.run("DELETE FROM students WHERE id=?", (self.sid,))
            self.clear()
            self.refresh()

    def add_grade(self):
        subject, score = self.subject.get().strip(), self.score.get().strip()
        if self.sid is None:
            messagebox.showwarning("Внимание", "Сначала выберите или сохраните студента")
        elif not subject or not score.isdecimal() or int(score) > 100:
            messagebox.showerror("Ошибка", "Укажите предмет и балл от 0 до 100")
        else:
            self.db.run("INSERT INTO grades(student_id, subject, score) VALUES(?,?,?)",
                        (self.sid, subject, int(score)))
            self.score.delete(0, "end")
            self.refresh()

    def delete_grade(self):
        selected = self.marks.selection()
        if not selected:
            messagebox.showwarning("Внимание", "Выберите оценку в списке")
        elif messagebox.askyesno("Удаление", "Убрать выбранную оценку?"):
            self.db.run("DELETE FROM grades WHERE id=?", (int(selected[0]),))
            self.refresh()

    def export(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(("ID",) + self.COLUMNS)
                writer.writerows(self.db.students())
        except OSError as error:
            messagebox.showerror("Ошибка", f"Не удалось сохранить файл: {error}")


if __name__ == "__main__":
    App().mainloop()
