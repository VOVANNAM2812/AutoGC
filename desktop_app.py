"""Vietnamese Windows desktop controller for Grow Castle automation."""

from collections import deque
from dataclasses import fields, replace
from datetime import datetime
import os
from queue import Empty, Queue
from threading import Event, Thread
from time import monotonic
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from desktop_backend import (
    ROOT, RunConfig, RunSession, discover_devices, load_profiles, save_profiles, skill_slots,
)
from ldplayer_launcher import ldplayer_index, open_ldplayer_game


BG = "#f2f5fa"
INK = "#18253c"
MUTED = "#66758b"
BLUE = "#2563eb"
NAVY = "#142139"
MODES = {"wave": "Đánh Wave", "replay": "Replay 100%", "skip10": "Skip 10", "skip20": "Skip 20", "skip30": "Skip 30",
         "dragon": "Đánh rồng", "dungeon": "Đánh dungeon"}
DRAGONS = {"Green Dragon": "green", "Black Dragon": "black", "Red Dragon": "red", "Sin": "sin",
           "Legendary Dragon": "legendary", "Bone Dragon": "bone", "Ancient Dragon": "ancient"}
DUNGEONS = {"Beginner Dungeon": "beginner", "Intermediate Dungeon": "intermediate", "Expert Dungeon": "expert"}
UPGRADES = {"Không nâng cấp": "none", "Nâng Hero": "hero", "Nâng Tháp": "tower"}
TARGETS = {"Tự chọn cửa sổ": "auto", "Tên instance": "instance", "Chỉ số instance": "index", "Serial ADB": "serial"}
EMULATORS = {"BlueStacks 5": "bluestacks", "LDPlayer 9": "ldplayer"}
SKILL_LABELS = {**{f"hero-{index}": f"Hero {index}" for index in range(1, 10)},
                "smith": "Smith", "archer-1": "Town Archer 1", "archer-2": "Town Archer 2"}


class DesktopApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AutuGC · Điều khiển tự động")
        self.root.geometry("1200x850")
        self.root.minsize(1100, 780)
        self.root.configure(bg=BG)
        self._load_branding()
        self.profiles, last, warning = load_profiles()
        config = self.profiles.get(last, RunConfig())
        # Invalid selections in edited settings fall back to known controls.
        if config.emulator not in EMULATORS.values() or config.target_kind not in TARGETS.values():
            config = RunConfig()
        if config.mode not in MODES:
            config.mode = "wave"
        if config.upgrade not in UPGRADES.values():
            config.upgrade = "none"
        self.emulator = config.emulator
        self.variables = {field.name: (tk.BooleanVar(value=getattr(config, field.name))
                                      if type(getattr(config, field.name)) is bool
                                      else tk.StringVar(value=getattr(config, field.name)))
                          for field in fields(RunConfig) if field.name != "emulator"}
        self.events = Queue()
        self.sessions = {}
        self.rows = {}
        self.devices = {}
        self.all_logs = deque(maxlen=2500)
        self.session_logs = {None: deque(maxlen=2500)}
        self.closing = False
        self.scanning = False
        self.launching = False
        self.launch_cancel = Event()
        self.follow = tk.BooleanVar(value=True)
        self.log_filter = tk.BooleanVar(value=True)
        self.log_heading = tk.StringVar(value="Nhật ký hoạt động · Ứng dụng")
        self._styles()
        self._build()
        self._load(config)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Control-s>", lambda event: self.save())
        self._log("Ứng dụng sẵn sàng. Chọn giả lập và cấu hình thao tác để bắt đầu.")
        if warning:
            self._log(warning)
        self.root.after(100, self._tick)
        self.root.after(350, self.scan)

    def _load_branding(self):
        self.brand_images = {}
        try:
            with Image.open(ROOT / "assets" / "autugc-icon.png") as source:
                for size in (256, 48, 32, 16):
                    self.brand_images[size] = ImageTk.PhotoImage(
                        source.resize((size, size), Image.Resampling.LANCZOS), master=self.root)
            self.root.iconphoto(True, *self.brand_images.values())
            if os.name == "nt":
                self.root.iconbitmap(str(ROOT / "assets" / "autugc-icon.ico"))
        except (OSError, tk.TclError):
            # Branding is optional when running from a partial source checkout.
            pass

    def _styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), background="white", foreground=INK)
        style.configure("TFrame", background="white")
        style.configure("TLabel", background="white", foreground=INK)
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("Title.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("TButton", padding=(12, 7), borderwidth=0, background="#eaf0f9")
        style.map("TButton", background=[("active", "#dce7f9")], foreground=[("disabled", "#98a4b6")])
        style.configure("Primary.TButton", background=BLUE, foreground="white", font=("Segoe UI", 10, "bold"))
        style.map("Primary.TButton", background=[("disabled", "#b5c8ee"), ("active", "#1d4ed8")],
                  foreground=[("disabled", "#f4f7ff")])
        style.configure("Stop.TButton", background="#dc2626", foreground="white", font=("Segoe UI", 10, "bold"))
        style.map("Stop.TButton", background=[("disabled", "#eeb4b4"), ("active", "#b91c1c")],
                  foreground=[("disabled", "#fff5f5")])
        style.configure("Danger.TButton", foreground="#be3347", background="#fff0f2")
        style.configure("TCheckbutton", background="white", padding=(0, 4))
        style.configure("TRadiobutton", background="white", padding=(0, 5))
        style.configure("TEntry", padding=6, fieldbackground="#f8faff", bordercolor="#d9e1ed")
        style.configure("TCombobox", padding=5, fieldbackground="#f8faff", background="#eef3fa")
        style.configure("TSpinbox", padding=5, fieldbackground="#f8faff")
        style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
        style.configure("TNotebook.Tab", padding=(18, 9), background="#e7edf6")
        style.map("TNotebook.Tab", background=[("selected", "white")], foreground=[("selected", BLUE)])
        style.configure("Treeview", rowheight=30, fieldbackground="white", borderwidth=0)
        style.configure("Treeview.Heading", background="#edf2f8", font=("Segoe UI", 9, "bold"), padding=6)
        style.map("Treeview", background=[("selected", "#dce9ff")], foreground=[("selected", "#17449b")])
        style.configure("Side.Treeview", background=NAVY, fieldbackground=NAVY, foreground="#e4ecfa", rowheight=47)
        style.map("Side.Treeview", background=[("selected", "#28456e")], foreground=[("selected", "white")])

    def _build(self):
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)
        side = tk.Frame(self.root, bg=NAVY, width=250)
        side.grid(row=0, column=0, sticky="nsew")
        side.grid_propagate(False)
        side.columnconfigure(0, weight=1)
        side.rowconfigure(5, weight=1)
        brand = tk.Frame(side, bg=NAVY)
        brand.grid(row=0, column=0, sticky="ew", padx=18, pady=(23, 0))
        self.brand_label = tk.Label(brand, image=self.brand_images.get(48, ""), bg=NAVY, borderwidth=0)
        if 48 in self.brand_images:
            self.brand_label.pack(side="left", padx=(0, 9))
        tk.Label(brand, text="AutuGC", bg=NAVY, fg="white", font=("Segoe UI", 21, "bold"),
                 anchor="w").pack(side="left")
        tk.Label(side, text="BẢNG ĐIỀU KHIỂN TỰ ĐỘNG", bg=NAVY, fg="#8ea6c9", font=("Segoe UI", 8),
                 anchor="w").grid(row=1, column=0, sticky="ew", padx=23, pady=(6, 30))
        self.emulator_choice = tk.StringVar(value=next(name for name, code in EMULATORS.items() if code == self.emulator))
        combo = ttk.Combobox(side, textvariable=self.emulator_choice, values=list(EMULATORS), state="readonly")
        combo.grid(row=2, column=0, sticky="ew", padx=18)
        combo.bind("<<ComboboxSelected>>", self._switch_emulator)
        side_actions = tk.Frame(side, bg=NAVY)
        side_actions.grid(row=3, column=0, sticky="ew", padx=18, pady=(10, 18))
        self.scan_button = ttk.Button(side_actions, text="Quét giả lập", command=self.scan)
        self.scan_button.pack(fill="x")
        self.launch_button = ttk.Button(side_actions, text="Mở LDPlayer & vào game", command=self.launch_game,
                                         state="normal" if self.emulator == "ldplayer" else "disabled")
        self.launch_button.pack(fill="x", pady=(8, 0))
        self.scan_label = tk.StringVar(value="DANH SÁCH GIẢ LẬP")
        tk.Label(side, textvariable=self.scan_label, bg=NAVY, fg="#8ea6c9", font=("Segoe UI", 8), anchor="w"
                 ).grid(row=4, column=0, sticky="ew", padx=22, pady=(0, 7))
        self.device_tree = ttk.Treeview(side, show="tree", selectmode="browse", style="Side.Treeview")
        self.device_tree.column("#0", width=210, minwidth=100)
        self.device_tree.grid(row=5, column=0, sticky="nsew", padx=12)
        self.device_tree.bind("<<TreeviewSelect>>", self._select_device)
        ttk.Button(side, text="Chọn thủ công / Tự chọn", command=self._manual).grid(
            row=6, column=0, sticky="ew", padx=18, pady=14)
        tk.Label(side, text="Mỗi giả lập có cấu hình riêng.\nCó thể chạy nhiều phiên cùng lúc.", bg=NAVY,
                 fg="#9db0cd", justify="left", anchor="w", font=("Segoe UI", 9)).grid(
                     row=7, column=0, sticky="ew", padx=22, pady=(15, 24))
        body = tk.Frame(self.root, bg=BG)
        body.grid(row=0, column=1, sticky="nsew", padx=24, pady=(20, 16))
        body.columnconfigure(0, weight=1)
        body.rowconfigure(5, weight=1)

        header = tk.Frame(body, bg=BG)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 15))
        header.columnconfigure(0, weight=1)
        tk.Label(header, text="Không gian làm việc", bg=BG, fg=INK, font=("Segoe UI", 23, "bold"), anchor="w"
                 ).grid(row=0, column=0, sticky="w")
        tk.Label(header, text="Chọn tác vụ. Bấm bắt đầu. Theo dõi tại một nơi.", bg=BG, fg=MUTED,
                 font=("Segoe UI", 10), anchor="w").grid(row=1, column=0, sticky="w", pady=(5, 0))
        self.count_text = tk.StringVar(value="0 phiên đang chạy")
        tk.Label(header, textvariable=self.count_text, bg="#e4edff", fg="#2456ad", padx=12, pady=8,
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=1, rowspan=2, sticky="e")

        self.notebook = ttk.Notebook(body)
        self.notebook.grid(row=1, column=0, sticky="ew")
        general = ttk.Frame(self.notebook, padding=(18, 12))
        boss = ttk.Frame(self.notebook, padding=(18, 12))
        self.boss_tab = boss
        advanced = ttk.Frame(self.notebook, padding=(18, 12))
        self.connection_tab = advanced
        self.notebook.add(general, text="Thiết lập thao tác")
        self.notebook.add(boss, text="Kỹ năng Boss")
        dragon = ttk.Frame(self.notebook, padding=(18, 12))
        self.dragon_tab = dragon
        self.notebook.add(dragon, text="Rồng & Dungeon")
        self.notebook.add(advanced, text="Kết nối nâng cao")
        general.columnconfigure(0, weight=1)
        general.columnconfigure(1, weight=1)
        modes = ttk.Frame(general)
        modes.grid(row=0, column=0, sticky="nw")
        ttk.Label(modes, text="01  Chế độ chơi", style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        buttons = ttk.Frame(modes)
        buttons.pack(anchor="w")
        # Dragon and dungeon runs have their own start buttons instead of a mode choice.
        for index, (code, name) in enumerate((code, name) for code, name in MODES.items()
                                               if code not in ("dragon", "dungeon")):
            ttk.Radiobutton(buttons, text=name, variable=self.variables["mode"], value=code).grid(
                row=index // 2, column=index % 2, sticky="w", padx=(0, 15))
        self.auto_replay_check = ttk.Checkbutton(
            modes, text="Replay khi thua > 3 lần liên tiếp", variable=self.variables["auto_replay_on_loss"])
        self.auto_replay_check.pack(anchor="w", pady=(4, 0))
        features = ttk.Frame(general)
        features.grid(row=0, column=1, sticky="nw", padx=(22, 0))
        ttk.Label(features, text="02  Tính năng tự động", style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        for name, label in (("ads", "Xem quảng cáo thưởng vàng"), ("captcha", "Tự xử lý CAPTCHA"),
                            ("humanize", "Thao tác có độ trễ tự nhiên")):
            ttk.Checkbutton(features, text=label, variable=self.variables[name]).pack(anchor="w")
        ttk.Separator(general).grid(row=1, column=0, columnspan=2, sticky="ew", pady=10)
        upgrades = ttk.Frame(general)
        upgrades.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Label(upgrades, text="03  Nâng cấp", style="Title.TLabel").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 6))
        self.upgrade_choice = tk.StringVar()
        upgrade = ttk.Combobox(upgrades, textvariable=self.upgrade_choice, values=list(UPGRADES), state="readonly", width=17)
        upgrade.grid(row=1, column=0, sticky="w", padx=(0, 14))
        upgrade.bind("<<ComboboxSelected>>", self._upgrade_changed)
        slot_box = ttk.Frame(upgrades)
        slot_box.grid(row=1, column=1, sticky="w", padx=(0, 14))
        ttk.Label(slot_box, text="Ô Hero").pack(side="left", padx=(0, 6))
        self.slot_input = ttk.Spinbox(slot_box, from_=1, to=12, textvariable=self.variables["hero_slot"], width=3)
        self.slot_input.pack(side="left")
        gems_box = ttk.Frame(upgrades)
        gems_box.grid(row=1, column=2, sticky="w", padx=(0, 14))
        ttk.Label(gems_box, text="Ngưỡng KC").pack(side="left", padx=(0, 6))
        self.gems_input = ttk.Entry(gems_box, textvariable=self.variables["gems"], width=5)
        self.gems_input.pack(side="left")
        levels_box = ttk.Frame(upgrades)
        levels_box.grid(row=1, column=3, sticky="w")
        ttk.Label(levels_box, text="Số cấp / đợt").pack(side="left", padx=(0, 6))
        self.levels_input = ttk.Entry(levels_box, textvariable=self.variables["levels"], width=5)
        self.levels_input.pack(side="left")
        ttk.Label(upgrades, text="Ô Hero: trái sang phải, trên xuống dưới. Để trống số cấp để dùng mặc định.",
                  style="Muted.TLabel", font=("Segoe UI", 9)).grid(row=2, column=0, columnspan=4, sticky="w", pady=(7, 0))

        ttk.Label(boss, text="Chọn skill sử dụng và skill dành cho Boss", style="Title.TLabel").pack(anchor="w")
        ttk.Label(boss, text="Bỏ chọn Dùng để tắt skill. Tích Chỉ Boss để giữ skill đến màn Boss; "
                  "có thể chọn nhiều skill cùng lúc.", style="Muted.TLabel", wraplength=760,
                  justify="left").pack(anchor="w", pady=(4, 8))
        self.skill_enabled = {slot: tk.BooleanVar(value=True) for slot in SKILL_LABELS}
        self.skill_boss = {slot: tk.BooleanVar(value=False) for slot in SKILL_LABELS}
        self.skill_enabled_checks = {}
        self.skill_boss_checks = {}
        skill_grid = ttk.Frame(boss)
        skill_grid.pack(fill="x")
        for column in range(3):
            skill_grid.columnconfigure(column, weight=1, uniform="skill")
        for index, (slot, label) in enumerate(SKILL_LABELS.items()):
            card = ttk.Frame(skill_grid, padding=(5, 1), relief="solid", borderwidth=1)
            card.grid(row=index // 3, column=index % 3, sticky="ew", padx=(0, 8), pady=(0, 5))
            enabled = ttk.Checkbutton(card, text=f"Dùng {label}", variable=self.skill_enabled[slot],
                                      command=self._skill_changed)
            enabled.pack(side="left", padx=(0, 6))
            boss_check = ttk.Checkbutton(card, text="Chỉ Boss", variable=self.skill_boss[slot])
            boss_check.pack(side="left")
            self.skill_enabled_checks[slot] = enabled
            self.skill_boss_checks[slot] = boss_check
        ttk.Separator(boss).pack(fill="x", pady=(3, 4))
        self.boss_altar_check = ttk.Checkbutton(boss, text="Dùng Altar skill khi gặp Boss",
                                               variable=self.variables["boss_altar_skill"])
        self.boss_altar_check.pack(anchor="w")
        ttk.Label(boss, text="Altar bấm một lần khi Boss xuất hiện; Smith vẫn cần HP dưới 50%.",
                  style="Muted.TLabel", wraplength=760, justify="left").pack(anchor="w", pady=(2, 0))

        ttk.Label(dragon, text="Rồng, dungeon và rã đồ", style="Title.TLabel").pack(anchor="w")
        ttk.Label(dragon, text="Bấm Bắt đầu đánh rồng hoặc Bắt đầu dungeon ở góc dưới bên phải. CAPTCHA và Nâng Hero/Tháp theo tab Thiết lập thao tác.",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 8))
        dragon_row = ttk.Frame(dragon)
        dragon_row.pack(anchor="w", pady=(0, 4))
        self.dragon_choice = tk.StringVar()
        self.dungeon_choice = tk.StringVar()
        for label, name, choice, options in (("Rồng", "dragon", self.dragon_choice, DRAGONS),
                                             ("Dungeon", "dungeon", self.dungeon_choice, DUNGEONS)):
            ttk.Label(dragon_row, text=label).pack(side="left", padx=(0, 6))
            combo = ttk.Combobox(dragon_row, textvariable=choice, values=list(options), state="readonly", width=19)
            combo.pack(side="left", padx=(0, 12))
            combo.bind("<<ComboboxSelected>>", lambda event, name=name, choice=choice, options=options:
                       self.variables[name].set(options[choice.get()]))
        for name, label, minimum in (("salvage_every", "Rã sau (lượt)", 0),
                                     ("salvage_count", "Số đồ rã", 1)):
            ttk.Label(dragon_row, text=label).pack(side="left", padx=(0, 6))
            ttk.Spinbox(dragon_row, from_=minimum, to=200, textvariable=self.variables[name], width=4).pack(
                side="left", padx=(0, 14))
        self.salvage_purple_check = ttk.Checkbutton(dragon_row, text="Rã cả đồ tím (S)",
                                                   variable=self.variables["salvage_purple"])
        self.salvage_purple_check.pack(side="left")
        ttk.Label(dragon, text="Rã đồ chỉ khi đánh rồng: bậc A (và S nếu tích) chưa mặc, kể cả món cũ, "
                  "không khôi phục được. 0 lượt = không rã.", style="Muted.TLabel", wraplength=760,
                  justify="left").pack(anchor="w", pady=(0, 8))
        self.dragon_skill_enabled = {slot: tk.BooleanVar(value=True) for slot in SKILL_LABELS}
        self.dragon_skill_boss = {slot: tk.BooleanVar(value=False) for slot in SKILL_LABELS}
        self.dragon_skill_checks = {}
        self.dragon_boss_checks = {}
        dragon_grid = ttk.Frame(dragon)
        dragon_grid.pack(fill="x")
        for index, (slot, label) in enumerate(SKILL_LABELS.items()):
            dragon_grid.columnconfigure(index % 4, weight=1, uniform="skill")
            card = ttk.Frame(dragon_grid, padding=(5, 0), relief="solid", borderwidth=1)
            card.grid(row=index // 4, column=index % 4, sticky="ew", padx=(0, 6), pady=(0, 4))
            check = ttk.Checkbutton(card, text=label, variable=self.dragon_skill_enabled[slot],
                                    command=self._skill_changed)
            check.pack(side="left")
            boss_check = ttk.Checkbutton(card, text="Chỉ Boss", variable=self.dragon_skill_boss[slot])
            boss_check.pack(side="right")
            self.dragon_skill_checks[slot] = check
            self.dragon_boss_checks[slot] = boss_check
        self.dragon_altar_check = ttk.Checkbutton(dragon, text="Dùng Altar skill lên rồng / trùm dungeon",
                                                 variable=self.variables["dragon_altar_skill"])
        self.dragon_altar_check.pack(anchor="w", pady=(6, 0))
        ttk.Label(dragon, text="Chỉ Boss: giữ skill đến khi trùm dungeon xuất hiện (rồng luôn tính là Boss). Altar bấm một lần "
                  "khi rồng/trùm xuất hiện. Smith vẫn cần HP dưới 50%.",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 0))

        advanced.columnconfigure(1, weight=1)
        ttk.Label(advanced, text="Chọn giả lập", style="Title.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        target_frame = ttk.Frame(advanced)
        target_frame.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        self.target_choice = tk.StringVar()
        target = ttk.Combobox(target_frame, textvariable=self.target_choice, values=list(TARGETS), state="readonly", width=20)
        target.pack(side="left", padx=(0, 10))
        target.bind("<<ComboboxSelected>>", self._target_changed)
        self.target_input = ttk.Entry(target_frame, textvariable=self.variables["target"])
        self.target_input.pack(side="left", fill="x", expand=True)
        for row, name, label in ((2, "adb", "ADB"), (3, "conf", "BlueStacks config"), (4, "ldconsole", "LDPlayer console")):
            ttk.Label(advanced, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=4)
            ttk.Entry(advanced, textvariable=self.variables[name]).grid(row=row, column=1, sticky="ew", pady=4)
            ttk.Button(advanced, text="Chọn tệp", command=lambda key=name: self._browse(key)).grid(row=row, column=2, padx=(8, 0), pady=4)
        ttk.Label(advanced, text="Để trống đường dẫn để dùng khả năng dò tìm hiện có của công cụ.", style="Muted.TLabel",
                  font=("Segoe UI", 9)).grid(row=5, column=0, columnspan=3, sticky="w", pady=(4, 0))

        controls = ttk.Frame(body, padding=(12, 9))
        controls.grid(row=2, column=0, sticky="ew", pady=(8, 12))
        self.preview_check = ttk.Checkbutton(controls, text="Chạy thử (không bấm)", variable=self.variables["preview"])
        self.preview_check.pack(side="left")
        ttk.Label(controls, text="Dừng sau (giây)").pack(side="left", padx=(16, 6))
        ttk.Entry(controls, textvariable=self.variables["seconds"], width=6).pack(side="left")
        ttk.Label(controls, text="0 = liên tục", style="Muted.TLabel", font=("Segoe UI", 9)).pack(side="left", padx=7)
        ttk.Button(controls, text="Lưu cấu hình", command=self.save).pack(side="right")

        session_box = ttk.Frame(body, padding=(12, 8))
        session_box.grid(row=3, column=0, sticky="ew")
        session_head = ttk.Frame(session_box)
        session_head.pack(fill="x")
        ttk.Label(session_head, text="Phiên làm việc", style="Title.TLabel").pack(side="left")
        self.stop_button = ttk.Button(session_head, text="Dừng phiên chọn", style="Danger.TButton", command=self.stop_selected)
        self.stop_button.pack(side="right")
        self.stop_all_button = ttk.Button(session_head, text="Dừng tất cả", command=self.stop_all)
        self.stop_all_button.pack(side="right", padx=8)
        session_table = ttk.Frame(session_box)
        session_table.pack(fill="x", pady=(6, 0))
        self.session_tree = ttk.Treeview(session_table, columns=("target", "mode", "state", "rounds", "salvaged", "time"), show="headings", height=2, selectmode="browse")
        for name, label, width in (("target", "Giả lập", 150), ("mode", "Chế độ", 130), ("state", "Trạng thái", 130),
                                   ("rounds", "Lượt đánh", 95), ("salvaged", "Đồ đã rã", 95), ("time", "Thời gian", 95)):
            self.session_tree.heading(name, text=label)
            self.session_tree.column(name, width=width, minwidth=70, stretch=True)
        self.session_tree.pack(side="left", fill="x", expand=True)
        scrollbar = ttk.Scrollbar(session_table, orient="vertical", command=self.session_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.session_tree.configure(yscrollcommand=scrollbar.set)
        self.session_tree.bind("<<TreeviewSelect>>", self._session_selected)
        log_head = tk.Frame(body, bg=BG)
        log_head.grid(row=4, column=0, sticky="ew", pady=(12, 6))
        tk.Label(log_head, textvariable=self.log_heading, bg=BG, fg=INK, font=("Segoe UI", 11, "bold")).pack(side="left")
        ttk.Checkbutton(log_head, text="Chỉ phiên chọn", variable=self.log_filter, command=self._render_log).pack(side="right")
        ttk.Checkbutton(log_head, text="Cuộn tự động", variable=self.follow).pack(side="right", padx=10)
        log_frame = tk.Frame(body, bg="#101b2e")
        log_frame.grid(row=5, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log_text = tk.Text(log_frame, bg="#101b2e", fg="#c7d8ef", insertbackground="white", font=("Consolas", 9),
                                wrap="word", height=5, borderwidth=0, padx=12, pady=9, state="disabled")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=scrollbar.set)
        footer = tk.Frame(body, bg=BG)
        footer.grid(row=6, column=0, sticky="ew", pady=(12, 0))
        footer.columnconfigure(0, weight=1)
        self.status = tk.StringVar(value="Sẵn sàng")
        self.target_label = tk.StringVar()
        tk.Label(footer, textvariable=self.target_label, bg=BG, fg=INK, anchor="w", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="ew")
        tk.Label(footer, textvariable=self.status, bg=BG, fg=MUTED, anchor="w", font=("Segoe UI", 9)).grid(row=1, column=0, sticky="ew")
        ttk.Button(footer, text="Mở nhật ký", command=self.open_logs).grid(row=0, column=1, rowspan=2, padx=(8, 10))
        self.start_button = ttk.Button(footer, text="Bắt đầu", width=17, style="Primary.TButton", command=self.toggle)
        self.start_button.grid(row=0, column=2, rowspan=2)
        self.dragon_button = ttk.Button(footer, text="Bắt đầu đánh rồng", width=17, style="Primary.TButton",
                                        command=lambda: self.toggle("dragon"))
        self.dragon_button.grid(row=0, column=3, rowspan=2, padx=(8, 0))
        self.dungeon_button = ttk.Button(footer, text="Bắt đầu dungeon", width=17, style="Primary.TButton",
                                         command=lambda: self.toggle("dungeon"))
        self.dungeon_button.grid(row=0, column=4, rowspan=2, padx=(8, 0))

    def _config(self):
        config = RunConfig(emulator=self.emulator, **{name: var.get() for name, var in self.variables.items()})
        # Migrate the old single selection when the current checkbox state is saved.
        config.boss_skill = ""
        config.boss_skills = ",".join(slot for slot in SKILL_LABELS if self.skill_boss[slot].get())
        config.disabled_skills = ",".join(slot for slot in SKILL_LABELS if not self.skill_enabled[slot].get())
        config.dragon_boss_skills = ",".join(slot for slot in SKILL_LABELS if self.dragon_skill_boss[slot].get())
        config.dragon_disabled_skills = ",".join(slot for slot in SKILL_LABELS
                                                 if not self.dragon_skill_enabled[slot].get())
        return config

    def _remember(self):
        config = self._config()
        self.profiles[config.key] = config
        return config

    def _load(self, config):
        self.emulator = config.emulator
        for name, variable in self.variables.items():
            variable.set(getattr(config, name))
        if config.mode in ("dragon", "dungeon"):
            self.variables["mode"].set("wave")
        self.upgrade_choice.set(next(name for name, code in UPGRADES.items() if code == config.upgrade))
        self.target_choice.set(next(name for name, code in TARGETS.items() if code == config.target_kind))
        selected = set(skill_slots(config.boss_skills)) | {config.boss_skill}
        disabled = set(skill_slots(config.disabled_skills))
        self.dragon_choice.set(next(name for name, code in DRAGONS.items() if code == config.dragon))
        self.dungeon_choice.set(next(name for name, code in DUNGEONS.items() if code == config.dungeon))
        dragon_selected = set(skill_slots(config.dragon_boss_skills))
        dragon_disabled = set(skill_slots(config.dragon_disabled_skills))
        for slot in SKILL_LABELS:
            self.skill_enabled[slot].set(slot not in disabled)
            self.skill_boss[slot].set(slot in selected)
            self.dragon_skill_enabled[slot].set(slot not in dragon_disabled)
            self.dragon_skill_boss[slot].set(slot in dragon_selected)
        self._skill_changed()
        self._upgrade_changed()
        self._target_changed()

    def _upgrade_changed(self, event=None):
        value = UPGRADES[self.upgrade_choice.get()]
        self.variables["upgrade"].set(value)
        self.slot_input.configure(state="normal" if value == "hero" else "disabled")
        for widget in (self.gems_input, self.levels_input):
            widget.configure(state="normal" if value != "none" else "disabled")

    def _skill_changed(self):
        for enabled, checks in ((self.skill_enabled, self.skill_boss_checks),
                                (self.dragon_skill_enabled, self.dragon_boss_checks)):
            for slot, checkbox in checks.items():
                checkbox.configure(state="normal" if enabled[slot].get() else "disabled")

    def _target_changed(self, event=None):
        value = TARGETS[self.target_choice.get()]
        self.variables["target_kind"].set(value)
        self.target_input.configure(state="disabled" if value == "auto" else "normal")
        if value == "auto":
            self.variables["target"].set("")

    def _browse(self, name):
        path = filedialog.askopenfilename(parent=self.root, title=f"Chọn tệp {name}",
                                         filetypes=[("Tất cả tệp", "*.*")])
        if path:
            self.variables[name].set(path)

    def _switch_emulator(self, event=None):
        self._remember()
        selected = EMULATORS[self.emulator_choice.get()]
        config = self.profiles.get(f"{selected}|auto|", RunConfig(emulator=selected))
        self._load(config)
        self.device_tree.delete(*self.device_tree.get_children())
        self.devices.clear()
        self.scan_label.set("HÃY QUÉT ĐỂ CẬP NHẬT DANH SÁCH")
        self.scan()

    def _select_device(self, event=None):
        selection = self.device_tree.selection()
        if not selection or selection[0] not in self.devices:
            return
        old = self._remember()
        device = self.devices[selection[0]]
        config = RunConfig(emulator=self.emulator, target_kind=device.kind, target=device.target,
                           adb=old.adb, conf=old.conf, ldconsole=old.ldconsole)
        self._load(self.profiles.get(config.key, config))
        self.status.set(f"Đã chọn {device.name} · {device.state}")
        matching = [s for s in self.sessions.values() if s.key == config.key]
        matched = next((s for s in reversed(matching) if s.running), matching[-1] if matching else None)
        if matched is not None and str(matched.process.pid) in self.rows:
            row = str(matched.process.pid)
            self.session_tree.selection_set(row)
            self.session_tree.see(row)
        else:
            self.session_tree.selection_remove(*self.session_tree.selection())
        self._render_log()

    def _manual(self):
        old = self._remember()
        self.device_tree.selection_remove(*self.device_tree.selection())
        config = RunConfig(emulator=self.emulator, adb=old.adb, conf=old.conf, ldconsole=old.ldconsole)
        self._load(self.profiles.get(config.key, config))
        self.notebook.select(self.connection_tab)

    def scan(self):
        if self.closing or self.scanning:
            return
        config = self._config()
        self.scanning = True
        self.scan_button.configure(state="disabled", text="Đang quét…")
        self.status.set("Đang đọc danh sách giả lập…")

        def work():
            try:
                result = discover_devices(config)
                self.events.put(("devices", config.emulator, result))
            except Exception as exc:
                self.events.put(("scan_error", config.emulator, str(exc)))
        Thread(target=work, daemon=True).start()

    def save(self):
        try:
            config = self._remember()
            config.arguments()
            save_profiles(self.profiles, config.key)
            self.status.set("Đã lưu cấu hình của giả lập đang chọn.")
        except (ValueError, OSError) as exc:
            messagebox.showerror("Không lưu được cấu hình", str(exc), parent=self.root)

    def launch_game(self):
        if self.closing or self.launching:
            return
        try:
            config = self._remember()
            index = ldplayer_index(config)
            if any(session.running and session.config.emulator == "ldplayer"
                   and ldplayer_index(session.config) == index for session in self.sessions.values()):
                raise ValueError("Hãy dừng phiên auto của giả lập này trước khi mở game.")
        except ValueError as exc:
            messagebox.showerror("Không mở được game", str(exc), parent=self.root)
            return
        self.launching = True
        self.launch_cancel.clear()
        self.launch_button.configure(state="disabled", text="Đang mở game…")
        self._update_start_buttons()
        self.status.set(f"Đang chuẩn bị LDPlayer instance {index}…")

        def work():
            def report(message):
                self.events.put(("launch_progress", config, message))
            try:
                opened = open_ldplayer_game(config, report, cancel=self.launch_cancel)
                self.events.put(("launch_done", config, opened))
            except Exception as exc:
                self.events.put(("launch_error", config, str(exc)))
        Thread(target=work, daemon=True).start()

    def _current_session(self):
        key = self._config().key
        return next((s for s in self.sessions.values() if s.running and s.key == key), None)

    def toggle(self, mode=None):
        """Start this button's task on the chosen emulator, or stop it if it is already running."""
        session = self._current_session()
        if session is None:
            self.start(mode)
        else:
            self._stop(session)
        self._update_start_buttons()

    def _update_start_buttons(self):
        session = self._current_session()
        running = session and (session.config.mode if session.config.mode in ("dragon", "dungeon") else "wave")
        for button, label, mode in ((self.start_button, "Bắt đầu", "wave"),
                                    (self.dragon_button, "Bắt đầu đánh rồng", "dragon"),
                                    (self.dungeon_button, "Bắt đầu dungeon", "dungeon")):
            if running == mode:
                button.configure(style="Stop.TButton", text="Đang dừng…" if session.stopping else "Dừng",
                                 state="disabled" if session.stopping else "normal")
            else:
                button.configure(style="Primary.TButton", text=label,
                                 state="disabled" if session or self.closing or self.launching else "normal")

    def start(self, mode=None):
        if self.closing or self.launching:
            return
        try:
            config = self._remember()
            if mode:
                config = replace(config, mode=mode)
            config.arguments()
            # Auto-selection could resolve to a target already owned by another
            # session. Require an explicit target when combining sessions.
            active = [session for session in self.sessions.values() if session.running]
            if any(s.key == config.key for s in active):
                raise ValueError("Giả lập này đã có phiên đang chạy. Hãy dừng phiên đó trước.")
            if active and (config.target_kind == "auto" or any(s.config.target_kind == "auto" for s in active)):
                raise ValueError("Để chạy nhiều phiên, hãy chọn rõ từng giả lập thay vì Tự chọn cửa sổ.")
            session = RunSession(config, self.events)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Không bắt đầu được", str(exc), parent=self.root)
            return
        self.sessions[session.process.pid] = session
        row = str(session.process.pid)
        self.rows[row] = session
        self.session_logs.setdefault(session.process.pid, deque(maxlen=2500))
        self.session_tree.insert("", "end", iid=row, values=(config.target or "Tự chọn", MODES[config.mode],
                                                            "Chạy thử" if config.preview else "Đang chạy",
                                                            *{"dragon": (0, 0), "dungeon": (0, "–")}.get(config.mode, ("–", "–")), "00:00:00"))
        self.session_tree.selection_set(row)
        self.session_tree.see(row)
        self._render_log()
        self._log(f"Bắt đầu {'chạy thử' if config.preview else 'thao tác thật'} · {MODES[config.mode]} · Nhật ký: {session.log_path.name}", session)
        self.status.set("Chạy thử: chỉ quan sát, không bấm." if config.preview else "Đang gửi thao tác đến giả lập đã chọn.")
        try:
            save_profiles(self.profiles, config.key)
        except OSError as exc:
            self._log(f"Phiên đã chạy nhưng không lưu được cấu hình: {exc}", session)

    def _selected_session(self):
        selected = self.session_tree.selection()
        return self.rows.get(selected[0]) if selected else None

    def _session_selected(self, event=None):
        if self.log_filter.get():
            self._render_log()

    def stop_selected(self):
        self._stop(self._selected_session())

    def _stop(self, session):
        if session and session.running and not session.stopping:
            session.stop()
            self._log("Đã gửi yêu cầu dừng phiên.", session)

    def stop_all(self):
        for session in list(self.sessions.values()):
            self._stop(session)

    def _log(self, message, session=None):
        label = session.config.target or "Tự chọn" if session else "Ứng dụng"
        line = f"{datetime.now():%H:%M:%S}  [{label}] {message}"
        self.all_logs.append(line)
        key = session.process.pid if session else None
        bucket = self.session_logs.setdefault(key, deque(maxlen=2500))
        bucket.append(line)
        if not self.log_filter.get() or session is self._selected_session():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", line + "\n")
            count = int(self.log_text.index("end-1c").split(".")[0])
            if count > 2501:
                self.log_text.delete("1.0", f"{count - 2500}.0")
            self.log_text.configure(state="disabled")
            if self.follow.get():
                self.log_text.see("end")

    def _count_dragon(self, line, session):
        # Count lines, not their numbers: the worker restarts at 1 after recovering LDPlayer.
        message = line.partition("s  ")[2]
        column = ("rounds" if message.startswith(("Dragon round ", "Dungeon round "))
                  else "salvaged" if message.startswith("Salvaged item ") else None)
        if column:
            row = str(session.process.pid)
            self.session_tree.set(row, column, int(self.session_tree.set(row, column)) + 1)

    def _render_log(self):
        selected = self._selected_session()
        if self.log_filter.get():
            lines = self.session_logs.get(selected.process.pid if selected else None, ())
            label = (selected.config.target or "Tự chọn") if selected else "Ứng dụng"
            self.log_heading.set(f"Nhật ký hoạt động · {label}")
        else:
            lines = self.all_logs
            self.log_heading.set("Nhật ký hoạt động · Tất cả phiên")
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        if lines:
            self.log_text.insert("end", "\n".join(lines) + "\n")
        self.log_text.configure(state="disabled")
        if self.follow.get():
            self.log_text.see("end")

    def open_logs(self):
        session = self._selected_session()
        folder = session.log_path.parent if session else ROOT / "logs"
        folder.mkdir(exist_ok=True)
        try:
            os.startfile(str(folder))
        except OSError as exc:
            messagebox.showerror("Không mở được nhật ký", str(exc), parent=self.root)

    def _tick(self):
        for _ in range(250):
            try:
                kind, source, value = self.events.get_nowait()
            except Empty:
                break
            if kind == "log":
                self._log(value, source)
                self._count_dragon(value, source)
            elif kind == "launch_progress":
                self._log(value)
                self.status.set(value)
            elif kind in ("launch_done", "launch_error"):
                self.launching = False
                if kind == "launch_error":
                    self._log(f"Không mở được game: {value}")
                    self.status.set("Không mở được game. Xem nhật ký để biết nguyên nhân.")
                    if not self.closing:
                        messagebox.showerror("Không mở được game", value, parent=self.root)
                elif value is not None:
                    self.status.set(f"Đã mở Grow Castle trên LDPlayer {value}. Bấm Bắt đầu khi game tải xong.")
                    self.scan()
            elif kind == "exit":
                state = "Đã dừng" if source.stopping else ("Hoàn tất" if value == 0 else "Lỗi")
                self.session_tree.set(str(source.process.pid), "state", state)
                self._log(f"{state} · mã thoát {value}", source)
                if value and not source.stopping:
                    self.status.set("Phiên gặp lỗi. Xem nhật ký để biết nguyên nhân.")
            elif kind in ("devices", "scan_error"):
                self.scanning = False
                self.scan_button.configure(state="normal", text="Quét giả lập")
                if source != self.emulator:
                    self.scan()
                    continue
                if kind == "scan_error":
                    self._log(value)
                    self.status.set("Quét chưa thành công. Xem nhật ký hoặc chọn kết nối thủ công.")
                    continue
                self.device_tree.delete(*self.device_tree.get_children())
                self.devices.clear()
                for index, device in enumerate(value):
                    row = str(index)
                    self.devices[row] = device
                    self.device_tree.insert("", "end", iid=row, text=f"{device.name}\n{device.target} · {device.state}")
                self.scan_label.set(f"{len(value)} GIẢ LẬP ĐƯỢC TÌM THẤY")
                self.status.set(f"Đã tìm thấy {len(value)} giả lập. Chọn một mục ở bên trái." if value
                                else "Chưa thấy giả lập. Mở giả lập rồi quét lại, hoặc chọn thủ công.")
                self._log(f"Quét xong: {len(value)} giả lập.")
        active = [session for session in self.sessions.values() if session.running]
        for session in active:
            elapsed = int(monotonic() - session.started)
            self.session_tree.set(str(session.process.pid), "time", f"{elapsed // 3600:02}:{elapsed // 60 % 60:02}:{elapsed % 60:02}")
            if session.stopping:
                self.session_tree.set(str(session.process.pid), "state", "Đang dừng…")
        self.count_text.set(f"{len(active)} phiên đang chạy")
        selected = self._selected_session()
        self.stop_button.configure(state="normal" if selected and selected.running and not selected.stopping else "disabled")
        self.stop_all_button.configure(state="normal" if active and not self.closing else "disabled")
        config = self._config()
        self.target_label.set(f"{self.emulator_choice.get()} · {config.target or 'Tự chọn cửa sổ'}")
        self._update_start_buttons()
        self.launch_button.configure(state="normal" if self.emulator == "ldplayer" and not self.launching
                                     and not self.closing else "disabled",
                                     text="Đang mở game…" if self.launching else "Mở LDPlayer & vào game")
        if self.closing and not active:
            self.root.destroy()
            return
        self.root.after(100, self._tick)

    def close(self):
        if self.closing:
            return
        active = any(session.running for session in self.sessions.values())
        if active and not messagebox.askyesno("Đóng ứng dụng", "Dừng các phiên đang chạy và đóng ứng dụng?", parent=self.root):
            return
        config = self._remember()
        try:
            save_profiles(self.profiles, config.key)
        except OSError as exc:
            self._log(f"Không lưu được cấu hình khi đóng: {exc}")
        self.launch_cancel.set()
        if not active:
            self.root.destroy()
            return
        self.closing = True
        self.status.set("Đang dừng các phiên trước khi đóng…")
        self.stop_all()


def main():
    if os.name == "nt":
        import ctypes
        # Give the taskbar a separate app identity rather than grouping with Python.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AutuGC.Desktop")
    root = tk.Tk()
    try:
        DesktopApp(root)
        root.mainloop()
    except Exception:
        import traceback
        path = ROOT / "logs" / "desktop-error.log"
        path.parent.mkdir(exist_ok=True)
        path.write_text(traceback.format_exc(), encoding="utf-8")
        messagebox.showerror("AutuGC", f"Không mở được giao diện. Chi tiết lỗi: {path}", parent=root)
        raise


if __name__ == "__main__":
    main()
