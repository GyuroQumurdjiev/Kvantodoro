import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import time, sys, os, json
from datetime import datetime, date, timedelta
import matplotlib.pyplot as plt
import calendar
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.ticker as ticker  # Add this import
from tkinter import filedialog  # add this
import os

SETTINGS_FILE = "pomodoro_settings.json"


try:
    import winsound

    def play_notification():
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            winsound.Beep(1000, 400)
        except Exception:
            pass

except Exception:

    def play_notification():
        pass


def resource_path(rel):
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, rel)
    return os.path.join(os.path.abspath("."), rel)


HISTORY_FILE = "pomodoro_history.json"
GOALS_FILE = "pomodoro_goals.json"
SETTINGS_FILE = "pomodoro_settings.json"


class PomodoroApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Pomodoro")

        # Green Theme Colors
        self.bg_color = "#E8F5E9"
        self.fg_color = "#2E7D32"
        self.accent_color = "#4CAF50"
        self.secondary_color = "#2C3E50"
        self.button_color = "#4CAF50"
        self.button_hover = "#1B5E20"
        self.border_color = "#4CAF50"
        self.white_color = "#ffffff"
        self.aqua_dark_color = "#9bdcdb"
        self.aqua_light_color = "#adf5f4"

        # Configure main window background
        self.configure(bg=self.bg_color)

        # Set window dimensions and position
        window_width = 900
        window_height = 600
        screen_width = self.winfo_screenwidth()

        # Calculate position (top-right corner)
        x_position = int(screen_width * 0.65) - window_width
        y_position = 250

        self.geometry(f"{window_width}x{window_height}+{x_position}+{y_position}")
        self.resizable(False, False)

        self.tasks = self._load_tasks()
        self.current_task = None

        # Create default task if no tasks exist
        if not self.tasks:
            default_task = {
                "name": "General Work",
                "pomodoros": 0,
                "created": datetime.now().isoformat(),
            }
            self.tasks.append(default_task)
            self._save_tasks()
            self.current_task = default_task

        try:
            self.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass

        self.work_min = 25
        self.short_break_min = 5
        self.long_break_min = 15
        self.cycles_before_long = 4

        self.state = "Work"
        self.cycles_done = 0
        self.running = False
        self.remaining = self.work_min * 60
        self.total_current = self.work_min * 60
        self._job = None

        self.history = self._load_history()
        self.monthly_goal, self.yearly_goal = self._load_goals()
        self.sound_enabled = True
        self.sound_start_work = ""     # path to file
        self.sound_finish_work = ""    # path to file
        self.sound_finish_break = ""   # path to file

        self._load_sound_settings()
        self._init_audio_backend()

        # -------------------------------------------------
        # 3. UI creation
        # -------------------------------------------------

        
        # Pending assignment flag (for requirement 1)
        # -------------------------------------------------
        # 2. **FLAGS MUST EXIST BEFORE _update_ui()**
        # -------------------------------------------------
        self.pending_pomodoro = False
        self.assignment_buttons_shown = False
        self._pending_task_index = None  # NEW: store selection until confirmed

        # -------------------------------------------------
        # 3. UI creation
        # -------------------------------------------------
        try:
            self.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass

        self._create_styles()
        self._build_ui()  # creates the two buttons
        self._update_ui()  # ← now safe to call
        self._refresh_goal_status()
        self._refresh_goal_progress()

    # -------------------------------------------------
    # Sound creation
    # -------------------------------------------------
    def _load_sound_settings(self):
        # defaults already set in __init__
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r") as f:
                    data = json.load(f)
                self.sound_enabled = bool(data.get("sound_enabled", True))
                self.sound_start_work = data.get("sound_start_work", "") or ""
                self.sound_finish_work = data.get("sound_finish_work", "") or ""
                self.sound_finish_break = data.get("sound_finish_break", "") or ""
            except Exception:
                pass

    def _save_sound_settings(self):
        try:
            with open(SETTINGS_FILE, "w") as f:
                json.dump({
                    "sound_enabled": bool(self.sound_enabled),
                    "sound_start_work": self.sound_start_work,
                    "sound_finish_work": self.sound_finish_work,
                    "sound_finish_break": self.sound_finish_break,
                }, f, indent=2)
        except Exception:
            pass

    def _init_audio_backend(self):
        # Prefer pygame if available (mp3 + wav). Otherwise use winsound (wav only).
        self._audio_backend = "winsound"
        self._pygame = None
        try:
            import pygame
            pygame.mixer.init()
            self._pygame = pygame
            self._audio_backend = "pygame"
        except Exception:
            self._audio_backend = "winsound"

    def _play_sound_file(self, path):
        if not self.sound_enabled:
            return
        if not path or not os.path.exists(path):
            play_notification()  # fallback beep
            return

        ext = os.path.splitext(path)[1].lower()

        # pygame can do mp3/wav
        if self._audio_backend == "pygame" and self._pygame is not None:
            try:
                s = self._pygame.mixer.Sound(path)
                s.play()
                return
            except Exception:
                pass

        # winsound can do wav only
        if ext == ".wav":
            try:
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
                return
            except Exception:
                pass

        # if mp3 but no pygame (or any failure)
        play_notification()

    def _notify_event(self, event_name):
        # event_name: "start_work" | "finish_work" | "finish_break"
        if event_name == "start_work":
            self._play_sound_file(self.sound_start_work)
        elif event_name == "finish_work":
            self._play_sound_file(self.sound_finish_work)
        elif event_name == "finish_break":
            self._play_sound_file(self.sound_finish_break)

    
    
    
    def _load_tasks(self):
        """Load tasks from JSON file"""
        TASKS_FILE = "pomodoro_tasks.json"
        if os.path.exists(TASKS_FILE):
            try:
                with open(TASKS_FILE, "r") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def _save_tasks(self):
        """Save tasks to JSON file"""
        TASKS_FILE = "pomodoro_tasks.json"
        try:
            with open(TASKS_FILE, "w") as f:
                json.dump(self.tasks, f, indent=2)
        except Exception:
            pass

    def _add_task(self):
        """Add a new task"""
        task_name = simpledialog.askstring("New Task", "Enter task name:")
        if task_name and task_name.strip():
            task = {
                "name": task_name.strip(),
                "pomodoros": 0,
                "created": datetime.now().isoformat(),
            }
            self.tasks.append(task)
            self._save_tasks()
            self._update_task_list()

    def _remove_task(self):
        """Remove selected task"""
        selection = self.task_listbox.curselection()
        if selection:
            index = selection[0]
            self.tasks.pop(index)
            self._save_tasks()
            self._update_task_list()
            if not self.tasks:
                self.current_task = None
                self.current_task_var.set("No task selected")

    def _on_task_select(self, event=None):
        """Handle task selection"""
        selection = self.task_listbox.curselection()
        if not selection:
            return

        idx = selection[0]

        if self.pending_pomodoro:
            # During assignment: DON'T change current_task yet
            self._pending_task_index = idx
            tname = self.tasks[idx]["name"]
            self.current_task_var.set(f"Assign to: {tname}")
            self._highlight_task_selection(True)
            return

        # Normal mode: selecting changes current task
        self.current_task = self.tasks[idx]
        self.current_task_var.set(f"Current: {self.current_task['name']}")

    def _update_task_list(self):
        """Update the task listbox"""
        self.task_listbox.delete(0, tk.END)
        for task in self.tasks:
            self.task_listbox.insert(tk.END, f"{task['name']} ({task['pomodoros']}🍅)")

    def _ask_for_task_assignment(self):
        """(Deprecated) Keep for manual use but not used for pomodoro completion"""
        # We won't use popups for completion now (requirement 1)
        return None

    def _add_progress_ticks(self, parent, height, labels=(25, 50, 75), pad=4):
        """
        Draws tick marks + labels next to a vertical progressbar.
        height must match the progressbar 'length'.
        """
        c = tk.Canvas(parent, width=28, height=height, bg=self.bg_color, highlightthickness=0)
        c.pack(side="left", padx=(pad, 0))

        for pct in labels:
            # y=0 is top, so invert
            y = int(height * (1 - pct / 100.0))
            c.create_line(0, y, 8, y)              # tick mark
            c.create_text(12, y, text=f"{pct}%", anchor="w",
                        font=("Garamond", 10), fill=self.fg_color)
        return c

    
    def _create_styles(self):
        """Create custom ttk styles"""
        style = ttk.Style()

        style.configure("Red.TFrame", background=self.bg_color)
        style.configure(
            "Red.TLabel",
            background=self.bg_color,
            foreground=self.fg_color,
            font=("Garamond", 16, "bold"),
        )
        style.configure(
            "Red.TButton",
            background=self.button_color,
            foreground=self.fg_color,
            borderwidth=2,
            relief="flat",
            font=("Garamond", 16, "bold"),
            focuscolor="none",
        )

        style.map(
            "Red.TButton",
            background=[("active", self.button_hover), ("pressed", self.accent_color)],
            foreground=[("active", "white"), ("pressed", "white")],
            relief=[("active", "raised"), ("pressed", "sunken")],
        )
        style.configure("Vertical.TProgressbar", thickness=22)
        
        style.configure(
            "Timer.TButton",
            font=("Garamond", 16, "bold"),
            padding=(12, 8)  # (left/right, top/bottom) -> controls "height"
        )
        style.map(
            "Timer.TButton",
            background=[("active", self.button_hover), ("pressed", self.accent_color)],
            foreground=[("active", "white"), ("pressed", "white")],
        )


    def _add_custom_borders(self):
        """Add custom borders"""
        top_border = tk.Frame(self, height=2, bg=self.border_color)
        top_border.pack(fill="x", side="top")

        bottom_border = tk.Frame(self, height=2, bg=self.border_color)
        bottom_border.pack(fill="x", side="bottom")

    def add_manual_pomodoros(self):
        def save_manual():
            try:
                count = int(spin_count.get())
                for _ in range(count):
                    # Ask for task assignment for each manual pomodoro
                    assigned_task = None
                    if self.tasks:
                        # default to first task if nothing selected
                        assigned_task = self.tasks[0]
                    else:
                        assigned_task = {
                            "name": "General Work",
                            "pomodoros": 0,
                            "created": datetime.now().isoformat(),
                        }
                        self.tasks.append(assigned_task)
                        self._save_tasks()
                    if assigned_task:
                        self.current_task = assigned_task
                        self._log_history("Manual")
                        self.current_task_var.set(
                            f"Current: {self.current_task['name']}"
                        )
                    else:
                        continue  # Skip if user cancels

                self._save_history()
                messagebox.showinfo("Success", f"Added {count} Pomodoros manually.")
                win.destroy()
            except ValueError:
                messagebox.showerror("Invalid", "Enter a valid number.")

        win = tk.Toplevel(self)
        win.title("Add Manual Pomodoros")
        win.transient(self)
        win.grab_set()

        ttk.Label(win, text="How many Pomodoros?").grid(row=0, column=0, padx=8, pady=8)
        spin_count = tk.Spinbox(win, from_=1, to=100, width=6)
        spin_count.grid(row=0, column=1, padx=8, pady=8)

        ttk.Button(win, text="Save", command=save_manual).grid(
            row=1, column=0, columnspan=2, pady=8
        )

    def open_goals(self):
        def apply_goals():
            try:
                m = int(sp_month.get())
                y = int(sp_year.get())
                if m < 0 or y < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid", "Enter non-negative integers.")
                return

            self.monthly_goal = m
            self.yearly_goal = y
            self._save_goals()
            self._refresh_goal_status()
            self._refresh_goal_progress()
            self.status_var.set(f"Goals updated — Month: {m}, Year: {y}")
            goals_win.destroy()

        goals_win = tk.Toplevel(self)
        goals_win.title("Goals")
        goals_win.transient(self)
        goals_win.grab_set()

        # Optional: position it centered on the main window
        goals_win.update_idletasks()
        w, h = 320, 170
        x = self.winfo_x() + (self.winfo_width() // 2) - (w // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (h // 2)
        goals_win.geometry(f"{w}x{h}+{x}+{y}")

        ttk.Label(goals_win, text="Monthly goal (Pomodoros):").grid(row=0, column=0, sticky="w", padx=10, pady=(12, 6))
        sp_month = tk.Spinbox(goals_win, from_=0, to=10000, width=8)
        sp_month.delete(0, "end")
        sp_month.insert(0, str(self.monthly_goal))
        sp_month.grid(row=0, column=1, padx=10, pady=(12, 6))

        ttk.Label(goals_win, text="Yearly goal (Pomodoros):").grid(row=1, column=0, sticky="w", padx=10, pady=6)
        sp_year = tk.Spinbox(goals_win, from_=0, to=200000, width=8)
        sp_year.delete(0, "end")
        sp_year.insert(0, str(self.yearly_goal))
        sp_year.grid(row=1, column=1, padx=10, pady=6)

        ttk.Button(goals_win, text="Apply", command=apply_goals).grid(row=2, column=0, columnspan=2, pady=(10, 12))
        self._refresh_goal_progress()

    
    def _build_ui(self):
        # Create main container with task sidebar
        main_container = ttk.Frame(self)
        main_container.pack(fill="both", expand=True)

        # Left sidebar for tasks
        task_frame = ttk.Frame(
            main_container, width=250, height=450, style="Red.TFrame"
        )  # Controls the sidebar with TASKS
        task_frame.pack(side="left", padx=(5, 10))
        task_frame.pack_propagate(False)

        # Right side for main timer
        timer_frame = ttk.Frame(main_container, style="Red.TFrame")
        timer_frame.pack(side="right", fill="both", expand=True)

        # --- TASK SIDEBAR ---
        ttk.Label(
            task_frame, text="Tasks", style="Red.TLabel", font=("Garamond", 34, "bold")
        ).pack(pady=(0, 5))

        # Task listbox
        self.task_listbox = tk.Listbox(
            task_frame,
            bg=self.aqua_dark_color,
            fg=self.fg_color,
            selectbackground=self.aqua_light_color,
            selectforeground="#00c816",
            font=("Garamond", 16),  # Set font directly here
            relief="flat",
            highlightthickness=1,
        )
        self.task_listbox.pack(fill="both", expand=True, padx=10, pady=5)
        self.task_listbox.bind("<<ListboxSelect>>", self._on_task_select)

        # Task controls frame
        self.task_controls = ttk.Frame(task_frame, style="Red.TFrame")
        self.task_controls.pack(fill="x", pady=5)

        # … previous UI code up to the task-controls frame …
        # New lines 01.01.26
        # --- TASK CONTROLS (row 1: Add / Remove) ---
        ttk.Button(
            self.task_controls,
            text="+ Add",
            command=self._add_task,
            style="Red.TButton",
            width=10,
        ).pack(side="left", padx=10)
        ttk.Button(
            self.task_controls,
            text="− Remove",
            command=self._remove_task,
            style="Red.TButton",
            width=10,
        ).pack(side="left", padx=10)
        
        # --- ASSIGNMENT CONTROLS (row 2: Select / Cancel) ---
        self.assignment_controls = ttk.Frame(task_frame, style="Red.TFrame")
        self.assignment_controls.pack(fill="x", pady=(6, 0), padx=10)

        self.btn_select_task = ttk.Button(
            self.assignment_controls,
            text="Select",
            command=self._confirm_task_selection,
            style="Red.TButton",
        )
        self.btn_cancel_assignment = ttk.Button(
            self.assignment_controls,
            text="Cancel",
            command=self._cancel_assignment,
            style="Red.TButton",
        )

        # pack them in row 2
        self.btn_select_task.pack(side="left", padx=(0, 8))
        self.btn_cancel_assignment.pack(side="left")

        # hide row 2 initially
        self.assignment_controls.pack_forget()
        self.assignment_buttons_shown = False
        # New lines 01.01.26

        # --- TASK CONTROLS (Add / Remove) ---
        ttk.Button(
            self.task_controls,
            text="+ Add",
            command=self._add_task,
            style="Red.TButton",
            width=10,
        ).pack(side="left", padx=10)
        ttk.Button(
            self.task_controls,
            text="− Remove",
            command=self._remove_task,
            style="Red.TButton",
            width=10,
        ).pack(side="left", padx=10)

        # -------------------------------------------------
        # 1. CREATE THE ASSIGNMENT BUTTONS
        # -------------------------------------------------
        self.btn_select_task = ttk.Button(
            self.task_controls,
            text="Select",
            command=self._confirm_task_selection,
            style="Red.TButton",
        )
        self.btn_cancel_assignment = ttk.Button(
            self.task_controls,
            text="Cancel",
            command=self._cancel_assignment,
            style="Red.TButton",
        )

        # -------------------------------------------------
        # 2. PACK THEM ONCE (so Tk knows their size)
        # -------------------------------------------------
        self.btn_select_task.pack(side="left", padx=6)
        self.btn_cancel_assignment.pack(side="left", padx=6)

        # -------------------------------------------------
        # 3. HIDE THEM IMMEDIATELY
        # -------------------------------------------------
        self.btn_select_task.pack_forget()
        self.btn_cancel_assignment.pack_forget()
        self.assignment_buttons_shown = False  # flag = hidden

        # Current task display
        self.current_task_var = tk.StringVar(value="No task selected")
        ttk.Label(
            task_frame, textvariable=self.current_task_var, style="Red.TLabel"
        ).pack(pady=5)

        # --- MAIN TIMER ---
        # State label
        self.label_state = ttk.Label(
            timer_frame,
            text=self.state,
            font=("Garamond", 34, "bold"),
            style="Red.TLabel",
        )
        self.label_state.pack(pady=(15, 5))  # was (60,0)

        # Timer container
        self.timer_container = tk.Frame(timer_frame, bg=self.bg_color)
        self.timer_container.pack(pady=(5, 0))  # don't use negative pady

        self.timebar_width = 614
        self.timebar_height = 72

        # Border frame + single canvas
        self.time_border = tk.Frame(self.timer_container, bg=self.border_color, padx=2, pady=2)
        self.time_border.pack()

        self.time_canvas = tk.Canvas(
            self.time_border,
            width=self.timebar_width,
            height=self.timebar_height,
            bg=self.bg_color,
            highlightthickness=0,
        )
        self.time_canvas.pack()

        # Label on top of canvas
        self.time_var = tk.StringVar(value=self._format_time(self.remaining))
        self.label_time = tk.Label(
            self.timer_container,
            textvariable=self.time_var,
            font=("Garamond", 36, "bold"),
            bg=self.bg_color,
            fg=self.accent_color,
            highlightthickness=0,
        )
        self.label_time.place(in_=self.time_canvas, relx=0.5, rely=0.5, anchor="c")

        # Button frame (container for 2 rows)
        button_frame = ttk.Frame(timer_frame, style="Red.TFrame")
        button_frame.pack(pady=(0, 20))

       # Button frame (container for 2 rows x 3 cols)
        button_frame = ttk.Frame(timer_frame, style="Red.TFrame")
        button_frame.pack(pady=(0, 20), fill="x")

        # Make all 3 columns same width, and both rows same height
        for c in range(3):
            button_frame.grid_columnconfigure(c, weight=1, uniform="btn", minsize=140)
        for r in range(2):
            button_frame.grid_rowconfigure(r, weight=1, uniform="btnr", minsize=44)

        BTN = dict(style="Timer.TButton")  # use a dedicated style (defined below)

        self.btn_start = ttk.Button(button_frame, text="Start", command=self.start_pause, **BTN)
        self.btn_reset = ttk.Button(button_frame, text="Reset", command=self.reset, **BTN)
        self.btn_goals = ttk.Button(button_frame, text="Goals", command=self.open_goals, **BTN)

        self.btn_cancel_break = ttk.Button(button_frame, text="Cancel Break", command=self.cancel_break, **BTN)
        self.btn_settings = ttk.Button(button_frame, text="Settings", command=self.open_settings, **BTN)
        self.btn_history = ttk.Button(button_frame, text="History", command=self.open_history, **BTN)

        # Row 0
        self.btn_start.grid(row=0, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.btn_reset.grid(row=0, column=1, sticky="nsew", padx=8, pady=(0, 8))
        self.btn_goals.grid(row=0, column=2, sticky="nsew", padx=8, pady=(0, 8))

        # Row 1
        self.btn_cancel_break.grid(row=1, column=0, sticky="nsew", padx=8, pady=0)
        self.btn_settings.grid(row=1, column=1, sticky="nsew", padx=8, pady=0)
        self.btn_history.grid(row=1, column=2, sticky="nsew", padx=8, pady=0)


        # # Status label
        # self.status_var = tk.StringVar(value=f"Cycles: {self.cycles_done}")
        # self.label_status = tk.Label(
        #     timer_frame,
        #     textvariable=self.status_var,
        #     font=("Garamond", 18),
        #     bg=self.bg_color,
        #     fg=self.fg_color,
        #     highlightthickness=0,
        # )
        # self.label_status.pack(pady=(10, 0))

        # Manual button
        # Manual button
        self.btn_manual = ttk.Button(
            timer_frame,
            text="Add Manual Pomodoro",
            command=self.add_manual_pomodoros,
            style="Red.TButton",
        )
        self.btn_manual.pack(pady=(15, 0))

        # --- Goals progress (under Add Manual Pomodoro) ---
        goals_frame = ttk.Frame(timer_frame, style="Red.TFrame")
        goals_frame.pack(pady=(10, 0))

        # Variables for progress (0..100)
        self.month_prog = tk.DoubleVar(value=0.0)
        self.year_prog  = tk.DoubleVar(value=0.0)

        # Optional: text labels under each bar
        self.month_prog_text = tk.StringVar(value="Month: 0/0")
        self.year_prog_text  = tk.StringVar(value="Year: 0/0")

        # Month
        col1 = ttk.Frame(goals_frame, style="Red.TFrame")
        col1.pack(side="left", padx=18)

        bar_len = 110
        
        # ttk.Label(col1, text="Month", style="Red.TLabel", font=("Garamond", 16, "bold")).pack()
        # Month title label (store it)
        self.lbl_month_title = ttk.Label(
            col1, text="Month", style="Red.TLabel", font=("Garamond", 14, "bold")
        )
        self.lbl_month_title.pack()
        
        rowm = ttk.Frame(col1, style="Red.TFrame")
        rowm.pack(pady=(6, 4))

        self.pb_month = ttk.Progressbar(
            rowm, orient="vertical", mode="determinate",
            maximum=100, variable=self.month_prog, length=bar_len,
            style="Vertical.TProgressbar"
        )
        self.pb_month.pack(side="left")

        self._add_progress_ticks(rowm, height=bar_len)   # <-- adds 25/50/75%

        tk.Label(col1, textvariable=self.month_prog_text,
                font=("Garamond", 12), bg=self.bg_color, fg=self.fg_color).pack()

        # Year
        col2 = ttk.Frame(goals_frame, style="Red.TFrame")
        col2.pack(side="left", padx=18)

        # ttk.Label(col2, text="Year", style="Red.TLabel", font=("Garamond", 16, "bold")).pack()
        # Year title label (store it)
        self.lbl_year_title = ttk.Label(
            col2, text="Year", style="Red.TLabel", font=("Garamond", 14, "bold")
        )
        self.lbl_year_title.pack()

        rowy = ttk.Frame(col2, style="Red.TFrame")
        rowy.pack(pady=(6, 4))

        self.pb_year = ttk.Progressbar(
            rowy, orient="vertical", mode="determinate",
            maximum=100, variable=self.year_prog, length=bar_len,
            style="Vertical.TProgressbar"
        )
        self.pb_year.pack(side="left")

        self._add_progress_ticks(rowy, height=bar_len)   # <-- adds 25/50/75%

        tk.Label(col2, textvariable=self.year_prog_text,
                font=("Garamond", 12), bg=self.bg_color, fg=self.fg_color).pack()

        
        # mgoal = int(getattr(self, "monthly_goal", 0) or 0)
        # ygoal = int(getattr(self, "yearly_goal", 0) or 0)

        # # percent (0..100). If goal==0, show 0% and "set goal"
        # mperc = 0.0 if mgoal <= 0 else min(100.0, 100.0 * mcount / mgoal)
        # yperc = 0.0 if ygoal <= 0 else min(100.0, 100.0 * ycount / ygoal)

        # self.month_prog.set(mperc)
        # self.year_prog.set(yperc)

        # self.month_prog_text.set(f"{mcount}/{mgoal}" if mgoal > 0 else f"{mcount} (set goal)")
        # self.year_prog_text.set(f"{ycount}/{ygoal}" if ygoal > 0 else f"{ycount} (set goal)")

        
        
        # Status / Goals message (NOW under manual button)
        self.status_var = tk.StringVar(value="")
        self.label_status = tk.Label(
            timer_frame,
            textvariable=self.status_var,
            font=("Garamond", 16),
            bg=self.bg_color,
            fg=self.fg_color,
            highlightthickness=0,
        )
        self.label_status.pack(pady=(8, 0))


        # Update task list
        self._update_task_list()

        # Add custom borders
        self._add_custom_borders()

    def _format_time(self, seconds):
        m, s = divmod(seconds, 60)
        return f"{m:02d}:{s:02d}"

    def _update_ui(self):
        self.label_state.config(text=self.state)
        self.time_var.set(self._format_time(self.remaining))
        # self.status_var.set(f"Cycles: {self.cycles_done}")
        self.btn_start.config(text="Pause" if self.running else "Start")

        # Update time-bar background fill
        try:
            total = max(1, self.total_current)
            elapsed = total - self.remaining
            ratio = min(max(elapsed / total, 0.0), 1.0)
            fill_w = int(ratio * self.timebar_width)

            # clear and draw background and fill
            self.time_canvas.delete("all")
            # grey background bar
            self.time_canvas.create_rectangle(
                0,
                0,
                self.timebar_width,
                self.timebar_height,
                fill="#e6f2e6",
                outline="",
            )
            # colored fill that grows left-to-right
            fill_color = self.accent_color if "Work" in self.state else "#81d4fa"
            self.time_canvas.create_rectangle(
                0, 0, fill_w, self.timebar_height, fill=fill_color, outline=""
            )
            # re-place the time label
            self.label_time.lift()
        except Exception:
            pass

        # -------------------------------------------------
        # -------------------------------------------------
        # SHOW / HIDE ASSIGNMENT BUTTONS
        # -------------------------------------------------
        if self.pending_pomodoro:
            if not self.assignment_buttons_shown:
                self.assignment_controls.pack(fill="x", pady=(6, 0), padx=10)
                self.assignment_buttons_shown = True
            self._highlight_task_selection(True)
        else:
            if self.assignment_buttons_shown:
                self.assignment_controls.pack_forget()
                self.assignment_buttons_shown = False
            self._highlight_task_selection(False)

        # ---- cancel-break button enable/disable ----
        if "Break" in self.state:
            self.btn_cancel_break.state(["!disabled"])
        else:
            self.btn_cancel_break.state(["disabled"])

    def _highlight_task_selection(self, enable=True):
        # Visual highlight for the listbox when assignment pending
        if enable:
            self.task_listbox.config(
                highlightbackground=self.accent_color, highlightthickness=4
            )
        else:
            self.task_listbox.config(highlightbackground="gray", highlightthickness=1)

    def start_pause(self):
        if self.running:
            self._pause()
        else:
            self._start()

    def _start(self):
        if self.pending_pomodoro:
            # prevent starting while assignment pending
            messagebox.showinfo(
                "Assign first",
                "Please assign the completed Pomodoro to a task (or cancel) before continuing.",
            )
            return
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        #
        # play only when starting a NEW work session (not resume)
        if self.state == "Work" and self.remaining == self.work_min * 60:
            self._notify_event("start_work")
        self.running = True
        self._tick()

    def _pause(self):
        self.running = False
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        self._update_ui()

    def reset(self):
        self.running = False
        if self._job:
            self.after_cancel(self._job)
        self.cycles_done = 0
        self.state = "Work"
        self.remaining = self.work_min * 60
        self.total_current = self.work_min * 60
        self._job = None
        self.pending_pomodoro = False
        self._update_ui()

    def _count_pomodoros_month(self, y, m):
        c = 0
        for h in self.history:
            if h.get("label") in ("Pomodoro", "Manual"):
                try:
                    dt = datetime.fromisoformat(h["time"])
                except Exception:
                    continue
                if dt.year == y and dt.month == m:
                    c += 1
        return c


    def _count_pomodoros_year(self, y):
        c = 0
        for h in self.history:
            if h.get("label") in ("Pomodoro", "Manual"):
                try:
                    dt = datetime.fromisoformat(h["time"])
                except Exception:
                    continue
                if dt.year == y:
                    c += 1
        return c


    def _refresh_goal_status(self):
        # Don’t overwrite assignment prompts
        if getattr(self, "pending_pomodoro", False):
            return

        now = datetime.now()
        mcount = self._count_pomodoros_month(now.year, now.month)
        ycount = self._count_pomodoros_year(now.year)

        mgoal = int(getattr(self, "monthly_goal", 0) or 0)
        ygoal = int(getattr(self, "yearly_goal", 0) or 0)

        if mgoal > 0:
            month_txt = f"Month: {mcount}/{mgoal}"
        else:
            month_txt = f"Month: {mcount} (set goal)"

        if ygoal > 0:
            year_txt = f"Year: {ycount}/{ygoal}"
        else:
            year_txt = f"Year: {ycount} (set goal)"

        self.status_var.set(f"Goals — {month_txt} | {year_txt}")


    def _refresh_goal_progress(self):
        # UI not built yet? (safety)
        if not hasattr(self, "month_prog") or not hasattr(self, "year_prog"):
            return

        now = datetime.now()
        mcount = self._count_pomodoros_month(now.year, now.month)
        ycount = self._count_pomodoros_year(now.year)

        mgoal = int(getattr(self, "monthly_goal", 0) or 0)
        ygoal = int(getattr(self, "yearly_goal", 0) or 0)

        mperc = 0.0 if mgoal <= 0 else min(100.0, 100.0 * mcount / mgoal)
        yperc = 0.0 if ygoal <= 0 else min(100.0, 100.0 * ycount / ygoal)

        self.month_prog.set(mperc)
        self.year_prog.set(yperc)

        self.month_prog_text.set(f"{mcount}/{mgoal}" if mgoal > 0 else f"{mcount} (set goal)")
        self.year_prog_text.set(f"{ycount}/{ygoal}" if ygoal > 0 else f"{ycount} (set goal)")
        
        # Update titles with current month number and year
        if hasattr(self, "lbl_month_title"):
            self.lbl_month_title.config(text=f"Month ({now.month:02d})")   # 01..12
        if hasattr(self, "lbl_year_title"):
            self.lbl_year_title.config(text=f"Year ({now.year})")

        

    
    def cancel_break(self):
        """Cancel the ongoing break and return to Work state (requirement 3)"""
        if "Break" in self.state:
            # Stop timer and switch to work
            if self._job:
                self.after_cancel(self._job)
                self._job = None
            self.running = False
            self.state = "Work"
            self.remaining = self.work_min * 60
            self.total_current = self.work_min * 60
            self._update_ui()
        else:
            messagebox.showinfo("No break", "There is no break to cancel.")

    def _tick(self):
        if not self.running:
            return
        if self.remaining > 0:
            self.remaining -= 1
            self._update_ui()
            self._job = self.after(1000, self._tick)
        else:
            self._notify_event("finish_work" if self.state == "Work" else "finish_break")
            self._session_complete()

    def _session_complete(self):
        if self.state == "Work":
            # STOP and wait for assignment (do NOT increment cycles yet)
            self.running = False
            if self._job:
                self.after_cancel(self._job)
                self._job = None

            self.pending_pomodoro = True
            self._pending_task_index = None  # reset pending selection

            self.status_var.set("Pomodoro finished — select a task and press Select.")
            self._update_ui()
            return

        # ---- break finished -> go back to work, but WAIT for user to press Start ----
        self.running = False
        if self._job:
            self.after_cancel(self._job)
            self._job = None

        self.state = "Work"
        self.remaining = self.work_min * 60
        self.total_current = self.work_min * 60

        self.status_var.set("Break finished — press Start for next Pomodoro.")
        self._update_ui()
        # IMPORTANT: no popup, and no self._start()


    def _confirm_task_selection(self):
        # Choose task ONLY when user confirms
        idx = self._pending_task_index

        if idx is None:
            sel = self.task_listbox.curselection()
            if sel:
                idx = sel[0]

        if idx is not None and 0 <= idx < len(self.tasks):
            assigned_task = self.tasks[idx]
        else:
            # fallback: keep current if exists, else first, else create default
            if self.current_task:
                assigned_task = self.current_task
            elif self.tasks:
                assigned_task = self.tasks[0]
            else:
                assigned_task = {
                    "name": "General Work",
                    "pomodoros": 0,
                    "created": datetime.now().isoformat(),
                }
                self.tasks.append(assigned_task)
                self._save_tasks()

        # Commit current task
        self.current_task = assigned_task
        self.current_task_var.set(f"Current: {self.current_task['name']}")

        # Log pomodoro -> increments task counter inside _log_history()
        self._log_history("Pomodoro")
        self._refresh_goal_status()
        
        # NOW increment cycles (only after assignment!)
        self.cycles_done += 1

        # Decide next break AFTER increment
        if self.cycles_done % self.cycles_before_long == 0:
            self.state = "Long Break"
            self.remaining = self.long_break_min * 60
        else:
            self.state = "Short Break"
            self.remaining = self.short_break_min * 60

        self.total_current = self.remaining

        # Clear pending state
        self.pending_pomodoro = False
        self._pending_task_index = None

        self._save_tasks()
        self._update_task_list()
        self._update_ui()

        self._start()

    # Start the next session (break) only after assignment
    # self._start()

    def _cancel_assignment(self):
        self.pending_pomodoro = False
        self._pending_task_index = None

        # go back to Work without counting the pomodoro
        self.state = "Work"
        self.remaining = self.work_min * 60
        self.total_current = self.remaining

        self.current_task_var.set(
            f"Current: {self.current_task['name']}"
            if self.current_task
            else "No task selected"
        )
        self._update_ui()

    def open_settings(self):
        def apply_settings():
            try:
                w = int(sp_work.get())
                s = int(sp_short.get())
                l = int(sp_long.get())
                c = int(sp_cycles.get())
            except ValueError:
                messagebox.showerror("Invalid", "Enter integers.")
                return
            (
                self.work_min,
                self.short_break_min,
                self.long_break_min,
                self.cycles_before_long,
            ) = (w, s, l, c)
            self.reset()
            self._refresh_goal_status()
            settings_win.destroy()
            #sound part
            self.sound_enabled = sound_enabled_var.get()
            self._save_sound_settings()

        settings_win = tk.Toplevel(self)
        settings_win.title("Settings")
        settings_win.transient(self)
        settings_win.update_idletasks()
        w, h = 620, 320  # pick a size that fits your widgets
        x = self.winfo_x() + (self.winfo_width() // 2) - (w // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (h // 2)
        settings_win.geometry(f"{w}x{h}+{x}+{y}")
        settings_win.grab_set()

        ttk.Label(settings_win, text="Work (min):").grid(row=0, column=0)
        sp_work = tk.Spinbox(settings_win, from_=1, to=180, width=6)
        sp_work.delete(0, "end")
        sp_work.insert(0, str(self.work_min))
        sp_work.grid(row=0, column=1)

        ttk.Label(settings_win, text="Short break (min):").grid(row=1, column=0)
        sp_short = tk.Spinbox(settings_win, from_=1, to=60, width=6)
        sp_short.delete(0, "end")
        sp_short.insert(0, str(self.short_break_min))
        sp_short.grid(row=1, column=1)

        ttk.Label(settings_win, text="Long break (min):").grid(row=2, column=0)
        sp_long = tk.Spinbox(settings_win, from_=1, to=180, width=6)
        sp_long.delete(0, "end")
        sp_long.insert(0, str(self.long_break_min))
        sp_long.grid(row=2, column=1)

        ttk.Label(settings_win, text="Cycles before long break:").grid(row=3, column=0)
        sp_cycles = tk.Spinbox(settings_win, from_=1, to=10, width=6)
        sp_cycles.delete(0, "end")
        sp_cycles.insert(0, str(self.cycles_before_long))
        sp_cycles.grid(row=3, column=1)

        ttk.Button(settings_win, text="Apply", command=apply_settings).grid(
            row=4, column=0, columnspan=2, pady=8
        )
        ####Sound settings####
        # --- SOUND SETTINGS ---
        ttk.Separator(settings_win).grid(row=5, column=0, columnspan=3, sticky="ew", pady=(10, 8))

        sound_enabled_var = tk.BooleanVar(value=self.sound_enabled)

        ttk.Checkbutton(settings_win, text="Enable sounds", variable=sound_enabled_var)\
        .grid(row=6, column=0, columnspan=3, sticky="w")

        def pick_file(var_setter):
            path = filedialog.askopenfilename(
                title="Choose sound file",
                filetypes=[("Audio files", "*.wav *.mp3"), ("WAV", "*.wav"), ("MP3", "*.mp3"), ("All files", "*.*")]
            )
            if path:
                var_setter(path)

        def make_sound_row(r, label, initial_path, setter, test_event):
            ttk.Label(settings_win, text=label).grid(row=r, column=0, sticky="w")

            path_var = tk.StringVar(value=initial_path)
            ent = ttk.Entry(settings_win, textvariable=path_var, width=34)
            ent.grid(row=r, column=1, padx=6)

            def browse():
                pick_file(lambda p: (path_var.set(p), setter(p)))

            def clear():
                path_var.set("")
                setter("")

            def test():
                # use temp values without saving
                self.sound_enabled = sound_enabled_var.get()
                self._notify_event(test_event)

            ttk.Button(settings_win, text="Browse", command=browse).grid(row=r, column=2, padx=4)
            ttk.Button(settings_win, text="Clear", command=clear).grid(row=r, column=3, padx=4)
            ttk.Button(settings_win, text="Test", command=test).grid(row=r, column=4, padx=4)

        # rows (adjust row numbers if needed)
        make_sound_row(7, "Start Work:",  self.sound_start_work,  lambda p: setattr(self, "sound_start_work", p),  "start_work")
        make_sound_row(8, "Finish Work:", self.sound_finish_work, lambda p: setattr(self, "sound_finish_work", p), "finish_work")
        make_sound_row(9, "Finish Break:", self.sound_finish_break, lambda p: setattr(self, "sound_finish_break", p), "finish_break")


    def _load_goals(self):
        # defaults
        monthly = 0
        yearly = 0
        if os.path.exists(GOALS_FILE):
            try:
                with open(GOALS_FILE, "r") as f:
                    data = json.load(f)
                monthly = int(data.get("monthly_goal", monthly))
                yearly = int(data.get("yearly_goal", yearly))
            except Exception:
                pass
        return monthly, yearly

    def _save_goals(self):
        try:
            with open(GOALS_FILE, "w") as f:
                json.dump(
                    {"monthly_goal": int(self.monthly_goal), "yearly_goal": int(self.yearly_goal)},
                    f,
                    indent=2
                )
        except Exception:
            pass
    
    def _load_history(self):
        if os.path.exists(HISTORY_FILE):  # FIXED: Use HISTORY_FILE constant
            try:
                with open(HISTORY_FILE, "r") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def _save_history(self):
        try:
            with open(HISTORY_FILE, "w") as f:
                json.dump(self.history, f, indent=2)
        except Exception:
            pass

    def _log_history(self, label):
        """Update to include task tracking - ensure task is always set"""
        # Make sure we have a current task
        if not self.current_task and self.tasks:
            self.current_task = self.tasks[0]  # Use first task as default

        entry = {
            "time": datetime.now().isoformat(timespec="minutes"),
            "label": label,
            "task": self.current_task["name"] if self.current_task else "Unassigned",
        }
        self.history.append(entry)

        # Update task pomodoro count
        if self.current_task and label == "Pomodoro":
            self.current_task["pomodoros"] += 1
            self._save_tasks()
            self._update_task_list()

        # === FIXED: This line should be INSIDE the method ===
        self._save_history()
        self._refresh_goal_progress()
    
    def open_history(self):
        import numpy as np
        from matplotlib.gridspec import GridSpec
        import calendar as _calendar
        import matplotlib.ticker as mticker
        from matplotlib.figure import Figure
        from calendar import monthrange

        win = tk.Toplevel(self)
        win.title("History")
        win.geometry("1600x800")

        # --------------------------
        # Parse history timestamps once
        # --------------------------
        parsed = []
        for h in self.history:
            if h.get("label") in ("Pomodoro", "Manual"):
                try:
                    dt = datetime.fromisoformat(h["time"])
                    parsed.append((dt, h))
                except Exception:
                    pass

        if not parsed:
            ttk.Label(win, text="No history data yet.").pack(padx=20, pady=20)
            return

        years_desc = sorted({dt.year for dt, _ in parsed}, reverse=True)
        latest_year = years_desc[0]

        tabs = ttk.Notebook(win)
        tabs.pack(fill="both", expand=True)

        # ---------------------------------
        # Helper: build the 2x2 charts grid
        # ---------------------------------
        def build_charts(parent, ref_dt, year_scope):
            frame_chart = ttk.Frame(parent)
            frame_chart.pack(fill="both", expand=True)

            # --- Controls row ABOVE the graph ---
            controls = ttk.Frame(frame_chart)
            controls.pack(fill="x", padx=10, pady=(6, 2))
            ttk.Label(controls, text="Month:").pack(side="left")

            # months available in this year
            months_in_scope = sorted({
                (dt.year, dt.month)
                for dt, h in parsed
                if h.get("label") in ("Pomodoro", "Manual") and dt.year == year_scope
            })

            if not months_in_scope:
                months_in_scope = [(year_scope, ref_dt.month)]

            # default = latest month in that year
            default_y, default_m = max(months_in_scope)

            # dropdown labels (latest first)
            month_options = []
            label_to_pair = {}
            for y, m in sorted(months_in_scope, reverse=True):
                label = f"{_calendar.month_abbr[m]} {y}"
                month_options.append(label)
                label_to_pair[label] = (y, m)

            month_var = tk.StringVar(value=f"{_calendar.month_abbr[default_m]} {default_y}")

            month_dd = ttk.Combobox(
                controls,
                textvariable=month_var,
                values=month_options,
                state="readonly",
                width=10
            )
            month_dd.pack(side="left", padx=(8, 0))
            # Weeks available in this year
            ttk.Label(controls, text="   Week:").pack(side="left", padx=(36, 0))

            # Collect ISO weeks that actually have pomodoros in this year scope
            weeks_in_scope = sorted({
                (dt.isocalendar()[0], dt.isocalendar()[1])  # (iso_year, iso_week)
                for dt, h in parsed
                if h.get("label") in ("Pomodoro", "Manual")
                and dt.isocalendar()[0] == year_scope       # keep weeks belonging to this year tab
            }, reverse=True)

            # Fallback if empty
            if not weeks_in_scope:
                iso_y, iso_w, _ = ref_dt.isocalendar()
                weeks_in_scope = [(iso_y, iso_w)]

            default_iso_y, default_iso_w = weeks_in_scope[0]

            week_options = []
            week_label_to_pair = {}

            for iso_y, iso_w in weeks_in_scope:
                firstday = date.fromisocalendar(iso_y, iso_w, 1)  # Monday
                lastday  = date.fromisocalendar(iso_y, iso_w, 7)  # Sunday

                lbl = f"W{iso_w:02d} {firstday.strftime('%d %b')}–{lastday.strftime('%d %b')}"
                week_options.append(lbl)
                week_label_to_pair[lbl] = (iso_y, iso_w)


            week_var = tk.StringVar(value=f"W{default_iso_w:02d}")

            week_dd = ttk.Combobox(
                controls,
                textvariable=week_var,
                values=week_options,
                state="readonly",
                width=20
            )
            week_dd.pack(side="left", padx=(8, 0))
        
            # ---- Figure / axes ----
            fig = Figure(figsize=(12, 10))
            gs = GridSpec(2, 2, figure=fig, wspace=0.3, hspace=0.4)
            ax1 = fig.add_subplot(gs[0, 0])  # Weekly
            ax2 = fig.add_subplot(gs[0, 1])  # Monthly
            ax3 = fig.add_subplot(gs[1, 0])  # Yearly
            ax4 = fig.add_subplot(gs[1, 1])  # Tasks

            # Use ref_dt to define "current" week for this tab
            today = ref_dt
            iso_year, iso_week, _ = today.isocalendar()

            # ---------------------------
            # Weekly (ISO week of ref_dt)
            # ---------------------------
            def draw_week(iso_y, iso_w):
                ax1.clear()

                weekday_labels = [_calendar.day_abbr[i] for i in range(7)]
                weekly_counts = {lbl: 0 for lbl in weekday_labels}

                # Count pomodoros for the selected ISO week
                for dt, h in parsed:
                    if h.get("label") in ("Pomodoro", "Manual"):
                        y, w, _ = dt.isocalendar()
                        if y == iso_y and w == iso_w:
                            lbl = dt.strftime("%a")
                            if lbl in weekly_counts:
                                weekly_counts[lbl] += 1

                labels_w = list(weekly_counts.keys())
                values_w = [weekly_counts[l] for l in labels_w]
                this_week_total = sum(values_w)
                x_w = range(len(labels_w))
                monday = date.fromisocalendar(iso_y, iso_w, 1)
                sunday = date.fromisocalendar(iso_y, iso_w, 7)
                
                bars_w = ax1.bar(x_w, values_w, tick_label=labels_w, color="#3498DB")
                ax1.set_ylim(0, max(5, max(values_w) + 2))
                ax1.set_title(
                    f"Week {iso_w:02d} ({iso_y})  {monday.strftime('%d %b')}–{sunday.strftime('%d %b')} Weekly total: {this_week_total:}",
                    loc="left"
                )
                ax1.set_ylabel("Pomodoros")
                ax1.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))

                for xi, bar in zip(x_w, bars_w):
                    hh = bar.get_height()
                    if hh > 0:
                        ax1.text(xi, hh, f"{int(hh)}", ha="center", va="bottom", fontsize=9)

                # ---- Averages based ONLY on active days (days with pomodoros) ----
                this_week_active_days = max(1, sum(1 for v in values_w if v > 0))
                this_week_avg = this_week_total / this_week_active_days

                # previous ISO week (relative to selected week)
                monday = datetime.fromisocalendar(iso_y, iso_w, 1)
                prev_monday = monday - timedelta(days=7)
                py, pw, _ = prev_monday.isocalendar()

                prev_counts = [0]*7
                # count prev week by date (active days)
                prev_dates = set()
                prev_total = 0
                for dt, h in parsed:
                    if h.get("label") in ("Pomodoro", "Manual"):
                        y, w, _ = dt.isocalendar()
                        if (y, w) == (py, pw):
                            prev_total += 1
                            prev_dates.add(dt.date())
                prev_active_days = max(1, len(prev_dates))
                prev_avg = prev_total / prev_active_days

                ax1.text(
                    0.988, .98,
                    f"Prev week avg: {prev_avg:.2f}/day\n"
                    f"This week avg: {this_week_avg:.2f}/day",
                    transform=ax1.transAxes,
                    ha="right", va="top", fontsize=9,
                    bbox=dict(facecolor="white", alpha=0.6),
                    clip_on=False
                )
            # initial weekly draw 
            draw_week(default_iso_y, default_iso_w)


            # ---------------------------
            # Monthly (dropdown-controlled)
            # ---------------------------
            def draw_month(year, month):
                ax2.clear()

                _, num_days = monthrange(year, month)
                monthly_data = {d: 0 for d in range(1, num_days + 1)}

                for dt, h in parsed:
                    if h.get("label") in ("Pomodoro", "Manual"):
                        if dt.year == year and dt.month == month:
                            monthly_data[dt.day] += 1

                days = list(monthly_data.keys())
                counts = [monthly_data[d] for d in days]
                x_m = np.arange(len(days))

                bars_m = ax2.bar(x_m, counts, tick_label=days, color="#4CAF50")

                # 7-day SMA
                if any(counts) and len(counts) >= 7:
                    sma7 = np.convolve(counts, np.ones(7) / 7, mode="valid")
                    ax2.plot(range(6, len(days)), sma7, color="red", linewidth=2, label="7-day avg")
                    ax2.legend()

                # numbers above bars
                for xi, bar in zip(x_m, bars_m):
                    hh = bar.get_height()
                    if hh > 0:
                        ax2.text(xi, hh, f"{int(hh)}", ha="center", va="bottom", fontsize=8)

                # headroom so top text doesn't overlap
                ymax = max(counts) if counts else 0
                this_month_total = sum(counts)
                ax2.set_ylim(0, max(5, int(ymax * 1.25) + 1))
                ax2.set_title(f"{_calendar.month_name[month]} ({year}) This month total: {this_month_total}", loc="left")
                ax2.set_xlabel("Day")
                ax2.tick_params(axis="x", labelsize=8)
                ax2.set_ylabel("Pomodoros")
                ax2.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))

                
               # ax2.text(
                #    0.988, 1.028, f"This month total: {this_month_total}",
                #    transform=ax2.transAxes,
                #    ha="right", va="bottom", fontsize=9,
                 #   bbox=dict(facecolor="white", alpha=0.6),
                 #   clip_on=False
                #)

            # initial monthly draw = latest month in scope
            draw_month(default_y, default_m)

            # ---------------------------
            # Yearly (months of year_scope + YTD)
            # ---------------------------
            months = {_calendar.month_abbr[i]: 0 for i in range(1, 13)}
            for dt, h in parsed:
                if h.get("label") in ("Pomodoro", "Manual") and dt.year == year_scope:
                    months[dt.strftime("%b")] += 1

            labels_y = list(months.keys())
            counts_y = [months[m] for m in labels_y]
            x_y = np.arange(len(labels_y))
            bars_y = ax3.bar(x_y, counts_y, tick_label=labels_y, color="#FF6B6B")

            if any(counts_y) and len(counts_y) >= 3:
                sma3 = np.convolve(counts_y, np.ones(3) / 3, mode="valid")
                ax3.plot(range(2, len(labels_y)), sma3, color="blue", linewidth=2, label="3-mo avg")
                ax3.legend()

            for xi, bar in zip(x_y, bars_y):
                hh = bar.get_height()
                if hh > 0:
                    ax3.text(xi, hh, f"{int(hh)}", ha="center", va="bottom", fontsize=8)

            months_elapsed = max(1, default_m)
            ytd_total = sum(counts_y[:months_elapsed])
            ytd_avg = ytd_total / months_elapsed
            
            ax3.set_ylim(0, max(10, max(counts_y) + 10))
            ax3.set_title(f"({year_scope}) Total Pomos: {ytd_total} Average: {ytd_avg:.2f}/mo", loc="left")
            ax3.set_ylabel("Pomodoros")
            ax3.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))

            # YTD avg based on latest month in the year (default_m)
            #try:
            #    months_elapsed = max(1, default_m)
            #    ytd_total = sum(counts_y[:months_elapsed])
            #    ytd_avg = ytd_total / months_elapsed#

            #    ax3.text(
            #        0.988, 1.028, f"Average: {ytd_avg:.2f}/mo",
            #        transform=ax3.transAxes,
            #        ha="right", va="bottom", fontsize=9,
            #        bbox=dict(facecolor="white", alpha=0.6),
            #        clip_on=False
            #    )
            #    ax3.text(
            #        0.67, 1.028, f"Total: {ytd_total}",
            #        transform=ax3.transAxes,
            #        ha="right", va="bottom", fontsize=9,
            #        bbox=dict(facecolor="white", alpha=0.6),
            #        clip_on=False
            #    )
            #except Exception:
            #    pass

            # ---------------------------
            # Tasks (scatter) — filtered by year_scope
            # ---------------------------
            task_data = {}
            for dt, h in parsed:
                if h.get("label") in ("Pomodoro", "Manual") and "task" in h and dt.year == year_scope:
                    t = h["task"]
                    task_data[t] = task_data.get(t, 0) + 1

            if task_data:
                items = sorted(task_data.items(), key=lambda kv: kv[1], reverse=True)
                labels_t = [t for t, _ in items]
                counts_t = [c for _, c in items]
                x_t = np.arange(len(labels_t))

                ax4.scatter(x_t, counts_t, color="purple", s=50)
                ax4.set_xticks(x_t)
                ax4.set_xticklabels(labels_t, rotation=45, ha="right", fontsize=9)

                ax4.set_title("Pomodoros by Task", loc="left")
                ax4.set_ylabel("Pomodoros")
            else:
                ax4.text(0.5, 0.5, "No task data", ha="center", va="center", transform=ax4.transAxes)
                ax4.set_title("Pomodoros by Task", loc="left")

            # ---- Embed canvas BELOW the controls ----
            canvas = FigureCanvasTkAgg(fig, master=frame_chart)
            canvas.draw()
            canvas.get_tk_widget().pack(fill="both", expand=True)
            
            # dropdown changes weekly graph
            def on_week_change(event=None):
                iy, iw = week_label_to_pair[week_var.get()]
                draw_week(iy, iw)
                canvas.draw()

            week_dd.bind("<<ComboboxSelected>>", on_week_change)

                
            # dropdown changes monthly graph
            def on_month_change(event=None):
                y, m = label_to_pair[month_var.get()]
                draw_month(y, m)
                canvas.draw()

            month_dd.bind("<<ComboboxSelected>>", on_month_change)
             
        # --------------------------
        # Tabs: latest year first, then descending
        # --------------------------
        # Tab 1: latest year (you can rename it to "Charts" if you want)
        tab_latest = ttk.Frame(tabs)
        tabs.add(tab_latest, text=str(latest_year))

        latest_year_dts = [dt for dt, _ in parsed if dt.year == latest_year]
        ref_dt_latest = max(latest_year_dts) if latest_year_dts else datetime(latest_year, 12, 28, 12, 0)
        build_charts(tab_latest, ref_dt_latest, year_scope=latest_year)

        # Other year tabs
        for y in years_desc[1:]:
            tab_y = ttk.Frame(tabs)
            tabs.add(tab_y, text=str(y))
            dts_in_year = [dt for dt, _ in parsed if dt.year == y]
            ref_dt_year = max(dts_in_year) if dts_in_year else datetime(y, 12, 28, 12, 0)
            build_charts(tab_y, ref_dt_year, year_scope=y)

        tabs.select(tab_latest)

    

if __name__ == "__main__":
    app = PomodoroApp()
    app.mainloop()
