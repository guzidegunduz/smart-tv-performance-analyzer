from __future__ import annotations

from PIL import Image, ImageTk
import csv
import json
import re
import shlex
import shutil
import subprocess
import sys
import webbrowser
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from datetime import datetime
from pathlib import Path

import tkinter as tk
import os
from tkinter import messagebox, ttk


PROJECT_DIR = Path(__file__).resolve().parent.parent
REPORT_RUNS_DIR = PROJECT_DIR / "reports" / "runs"
DATA_RUNS_DIR = PROJECT_DIR / "data" / "runs"
TV_ANALYZER = PROJECT_DIR / "scripts" / "tv_analyzer.py"

EXPECTED_PHASE_SAMPLES = {
    "idle": 12,
    "home_screen": 12,
    "browser": 12,
    "video_playback": 36,
    "after_video": 12,
}

TOTAL_EXPECTED_SAMPLES = sum(
    EXPECTED_PHASE_SAMPLES.values()
)

PHASE_LABELS = {
    "idle": "Bekleme Durumu",
    "home_screen": "Ana Ekran",
    "browser": "Tarayıcı",
    "video_playback": "Video Oynatma",
    "after_video": "Video Sonrası",
    "movie_baseline": "Film Öncesi Başlangıç",
    "movie_playback": "Uzun Süreli Film Oynatma",
    "after_movie": "Film Sonrası",
}

# ============================================================
# TEMA
# ============================================================

BG = "#0b1120"
SIDEBAR = "#111827"
CARD = "#172033"
CARD_HOVER = "#1e293b"

TEXT = "#f8fafc"
TEXT_SECONDARY = "#94a3b8"
TEXT_MUTED = "#64748b"

ACCENT = "#6366f1"
ACCENT_HOVER = "#4f46e5"
GREEN = "#22c55e"

BORDER = "#263244"


class SmartTVAnalyzerGUI:

    def __init__(self, root: tk.Tk):

        self.root = root

        self.root.title(
            "Smart TV Performance Analyzer"
        )

        self.root.geometry("1180x720")
        self.root.minsize(1000, 650)

        self.root.configure(
            bg=BG
        )

        self.serial_port = tk.StringVar(
            value=""
        )

        self.test_name = tk.StringVar(
            value=datetime.now().strftime(
                "tv_test_%Y%m%d_%H%M"
            )
        )

        self.selected_run = tk.StringVar()

        self.compare_baseline = tk.StringVar()
        self.compare_current = tk.StringVar()
        self.active_run_name = None
        self.test_started_at = None
        self.test_watch_job = None
        self.current_graph_file = (
            "performance_ram_timeline.png"
        )

        self.preview_original_image = None
        self.preview_tk_image = None
        self.preview_resize_job = None

        self.kpi_home_ram = tk.StringVar(
            value="—"
        )

        self.kpi_video_ram = tk.StringVar(
            value="—"
        )

        self.kpi_video_change = tk.StringVar(
            value="—"
        )

        self.kpi_quality = tk.StringVar(
            value="—"
        )
        self.test_type = tk.StringVar(
            value="Standart Performans Testi"
        )

        self.movie_snapshot_interval_minutes = tk.StringVar(
            value="5"
        )

        self.active_test_type = None

        self.configure_styles()
        self.create_interface()

        self.refresh_runs()

    # ========================================================
    # STYLE
    # ========================================================

    def configure_styles(self):

        style = ttk.Style()

        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure(
            "Modern.TCombobox",
            fieldbackground=CARD,
            background=CARD,
            foreground=TEXT,
            arrowcolor=TEXT_SECONDARY,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            padding=8,
        )

        style.map(
            "Modern.TCombobox",
            fieldbackground=[
                ("readonly", CARD)
            ],
            foreground=[
                ("readonly", TEXT)
            ],
            selectbackground=[
                ("readonly", CARD)
            ],
            selectforeground=[
                ("readonly", TEXT)
            ],
        )

    # ========================================================
    # YARDIMCI UI
    # ========================================================

    def create_card(
        self,
        parent,
        **kwargs,
    ):

        return tk.Frame(
            parent,
            bg=CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
            **kwargs,
        )

    def create_button(
        self,
        parent,
        text,
        command,
        accent=False,
        width=None,
    ):

        normal_bg = (
            ACCENT if accent else CARD_HOVER
        )

        hover_bg = (
            ACCENT_HOVER
            if accent
            else "#293548"
        )

        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=normal_bg,
            fg=TEXT,
            activebackground=hover_bg,
            activeforeground=TEXT,
            relief="flat",
            bd=0,
            cursor="hand2",
            font=(
                "DejaVu Sans",
                10,
                "bold",
            ),
            padx=16,
            pady=11,
            width=width,
        )

        button.bind(
            "<Enter>",
            lambda event: button.configure(
                bg=hover_bg
            ),
        )

        button.bind(
            "<Leave>",
            lambda event: button.configure(
                bg=normal_bg
            ),
        )

        return button

    def section_title(
        self,
        parent,
        title,
        subtitle=None,
    ):

        tk.Label(
            parent,
            text=title,
            bg=CARD,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                13,
                "bold",
            ),
            anchor="w",
        ).pack(
            anchor="w"
        )

        if subtitle:

            tk.Label(
                parent,
                text=subtitle,
                bg=CARD,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    9,
                ),
                anchor="w",
            ).pack(
                anchor="w",
                pady=(3, 0),
            )
    def create_kpi_card(
        self,
        parent,
        title,
        value_variable,
        subtitle,
        command=None,
    ):

        card = tk.Frame(
            parent,
            bg=CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
        )

        title_label = tk.Label(
            card,
            text=title.upper(),
            bg=CARD,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        )

        title_label.pack(
            anchor="w",
            padx=16,
            pady=(14, 4),
        )

        value_label = tk.Label(
            card,
            textvariable=value_variable,
            bg=CARD,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                18,
                "bold",
            ),
        )

        value_label.pack(
            anchor="w",
            padx=16,
        )

        subtitle_label = tk.Label(
            card,
            text=subtitle,
            bg=CARD,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                8,
            ),
        )

        subtitle_label.pack(
            anchor="w",
            padx=16,
            pady=(3, 14),
        )

        if command is not None:

            widgets = (
                card,
                title_label,
                value_label,
                subtitle_label,
            )

            def open_card(event=None):
                command()

            def enter_card(event=None):

                card.configure(
                    highlightbackground=ACCENT,
                )

                for widget in (
                    card,
                    title_label,
                    value_label,
                    subtitle_label,
                ):
                    widget.configure(
                        bg=CARD_HOVER
                    )

            def leave_card(event=None):

                card.configure(
                    highlightbackground=BORDER,
                )

                for widget in (
                    card,
                    title_label,
                    value_label,
                    subtitle_label,
                ):
                    widget.configure(
                        bg=CARD
                    )

            for widget in widgets:

                widget.configure(
                    cursor="hand2"
                )

                widget.bind(
                    "<Button-1>",
                    open_card,
                )

                widget.bind(
                    "<Enter>",
                    enter_card,
                )

                widget.bind(
                    "<Leave>",
                    leave_card,
                )

        return card


    # ========================================================
    # ANA ARAYÜZ
    # ========================================================

    def create_interface(self):

        # ----------------------------------------------------
        # SOL SIDEBAR
        # ----------------------------------------------------

        sidebar = tk.Frame(
            self.root,
            bg=SIDEBAR,
            width=260,
        )

        sidebar.pack(
            side="left",
            fill="y",
        )

        sidebar.pack_propagate(False)

        tk.Label(
            sidebar,
            text="SMART TV",
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                10,
                "bold",
            ),
        ).pack(
            anchor="w",
            padx=25,
            pady=(30, 2),
        )

        tk.Label(
            sidebar,
            text="Performance\nAnalyzer",
            justify="left",
            bg=SIDEBAR,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                21,
                "bold",
            ),
        ).pack(
            anchor="w",
            padx=25,
        )

        tk.Label(
            sidebar,
            text=(
                "Smart TV kaynak kullanımı,\n"
                "test ve analiz sistemi"
            ),
            justify="left",
            bg=SIDEBAR,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            anchor="w",
            padx=25,
            pady=(12, 35),
        )

        tk.Label(
            sidebar,
            text="YENİ TEST",
            bg=SIDEBAR,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        ).pack(
            anchor="w",
            padx=25,
            pady=(0, 8),
        )

        # ----------------------------------------------------
        # SERİ PORT
        # ----------------------------------------------------

        port_header = tk.Frame(
            sidebar,
            bg=SIDEBAR,
        )

        port_header.pack(
            fill="x",
            padx=25,
            pady=(4, 5),
        )

        tk.Label(
            port_header,
            text="SERİ PORT",
            bg=SIDEBAR,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        ).pack(
            side="left"
        )

        tk.Button(
            port_header,
            text="Yenile",
            command=self.refresh_serial_ports,
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            activebackground=SIDEBAR,
            activeforeground=TEXT,
            relief="flat",
            bd=0,
            cursor="hand2",
            font=(
                "DejaVu Sans",
                7,
            ),
        ).pack(
            side="right"
        )

        self.serial_port_combo = ttk.Combobox(
            sidebar,
            textvariable=self.serial_port,
            style="Modern.TCombobox",
            state="readonly",
        )

        self.serial_port_combo.pack(
            fill="x",
            padx=25,
            pady=(0, 10),
        )

        self.serial_port_combo.bind(
            "<Button-1>",
            lambda _event:
                self.refresh_serial_ports(),
        )

        self.refresh_serial_ports()

        self.test_entry = tk.Entry(
            sidebar,
            textvariable=self.test_name,
            bg=CARD,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            bd=0,
            font=(
                "DejaVu Sans",
                10,
            ),
        )

        self.test_entry.pack(
            fill="x",
            padx=25,
            ipady=10,
        )

        tk.Label(
            sidebar,
            text="TEST TÜRÜ",
            bg=SIDEBAR,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        ).pack(
            anchor="w",
            padx=25,
            pady=(14, 6),
        )

        self.test_type_combo = ttk.Combobox(
            sidebar,
            textvariable=self.test_type,
            values=(
                "Standart Performans Testi",
                "Uzun Süreli Film Testi",
            ),
            state="readonly",
            style="Modern.TCombobox",
            font=(
                "DejaVu Sans",
                9,
            ),
        )

        self.test_type_combo.pack(
            fill="x",
            padx=25,
        )

        self.movie_options_frame = tk.Frame(
            sidebar,
            bg=SIDEBAR,
        )

        movie_detection_row = tk.Frame(
            self.movie_options_frame,
            bg=SIDEBAR,
        )

        movie_detection_row.pack(
            fill="x",
            pady=(10, 5),
        )

        tk.Label(
            movie_detection_row,
            text="Film algılama",
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                8,
            ),
        ).pack(
            side="left"
        )

        tk.Label(
            movie_detection_row,
            text="Otomatik",
            bg=SIDEBAR,
            fg=GREEN,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        ).pack(
            side="right"
        )

        snapshot_row = tk.Frame(
            self.movie_options_frame,
            bg=SIDEBAR,
        )

        snapshot_row.pack(
            fill="x",
            pady=(0, 4),
        )

        tk.Label(
            snapshot_row,
            text="Snapshot aralığı",
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                8,
            ),
        ).pack(
            side="left"
        )

        snapshot_combo = ttk.Combobox(
            snapshot_row,
            textvariable=(
                self.movie_snapshot_interval_minutes
            ),
            values=(
                "1",
                "2",
                "5",
                "10",
            ),
            state="readonly",
            width=6,
            style="Modern.TCombobox",
        )

        snapshot_combo.pack(
            side="right"
        )

        def update_test_type_options(
            event=None,
        ):

            is_movie = (
                self.test_type.get()
                == "Uzun Süreli Film Testi"
            )

            if is_movie:

                if not self.movie_options_frame.winfo_manager():

                    self.movie_options_frame.pack(
                        fill="x",
                        padx=25,
                        after=self.test_type_combo,
                    )

                # Film süresi önceden bilinmiyor.
                # Baseline + after_movie sabit 24 ölçümdür.
                # Playback snapshot sayısı çalışma sırasında
                # metadata üzerinden dinamik güncellenir.
                total = 24

            else:

                self.movie_options_frame.pack_forget()
                total = TOTAL_EXPECTED_SAMPLES

            if hasattr(
                self,
                "progress_count_label",
            ):

                self.progress_count_label.configure(
                    text=f"0 / {total} ölçüm"
                )

        self.test_type_combo.bind(
            "<<ComboboxSelected>>",
            update_test_type_options,
        )

        snapshot_combo.bind(
            "<<ComboboxSelected>>",
            update_test_type_options,
        )

        self.create_button(
            sidebar,
            text="TV TESTİNİ BAŞLAT",
            command=self.start_test,
            accent=True,
        ).pack(
            fill="x",
            padx=25,
            pady=(12, 8),
        )

        tk.Label(
            sidebar,
            text=(
                "Picocom kapalı olmalıdır.\n"
                "Test adımları terminalde yürütülür."
            ),
            justify="left",
            bg=SIDEBAR,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
            ),
        ).pack(
            anchor="w",
            padx=25,
            pady=(5, 0),
        )

        # ----------------------------------------------------
        # CANLI TEST DURUMU
        # ----------------------------------------------------

        self.live_status_frame = tk.Frame(
            sidebar,
            bg=SIDEBAR,
        )

        self.live_status_frame.pack(
            fill="x",
            padx=25,
            pady=(25, 0),
        )

        tk.Label(
            self.live_status_frame,
            text="TEST DURUMU",
            bg=SIDEBAR,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        ).pack(
            anchor="w"
        )

        self.progress_status_label = tk.Label(
            self.live_status_frame,
            text="Test bekleniyor",
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
                "bold",
            ),
        )

        self.progress_status_label.pack(
            anchor="w",
            pady=(8, 2),
        )

        self.progress_count_label = tk.Label(
            self.live_status_frame,
            text="0 / 84 ölçüm",
            bg=SIDEBAR,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
            ),
        )

        self.progress_count_label.pack(
            anchor="w",
            pady=(0, 3),
        )

        self.progress_next_label = tk.Label(
            self.live_status_frame,
            text="Sonraki: -",
            bg=SIDEBAR,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
            ),
        )

        self.progress_next_label.pack(
            anchor="w",
            pady=(0, 6),
        )

        self.progress_action_label = tk.Label(
            self.live_status_frame,
            text="",
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        )

        self.progress_action_label.pack(
            anchor="w",
            pady=(0, 8),
        )

        self.progress_canvas = tk.Canvas(
            self.live_status_frame,
            height=7,
            bg="#1e293b",
            highlightthickness=0,
            bd=0,
        )

        self.progress_canvas.pack(
            fill="x"
        )

        self.progress_fill = (
            self.progress_canvas.create_rectangle(
                0,
                0,
                0,
                7,
                fill=ACCENT,
                outline="",
            )
        )

        # Alt bilgi
        tk.Label(
            sidebar,
            text="Embedded Linux / Python",
            bg=SIDEBAR,
            fg="#475569",
            font=(
                "DejaVu Sans",
                8,
            ),
        ).pack(
            side="bottom",
            anchor="w",
            padx=25,
            pady=22,
        )

        # ----------------------------------------------------
        # ANA ALAN
        # ----------------------------------------------------

        # Sağ dashboard alanı kaydırılabilir yapıdadır.
        # Sol sidebar sabit kalır.
        main_container = tk.Frame(
            self.root,
            bg=BG,
        )

        main_container.pack(
            side="left",
            fill="both",
            expand=True,
        )

        main_scroll_canvas = tk.Canvas(
            main_container,
            bg=BG,
            highlightthickness=0,
            bd=0,
        )

        main_scrollbar = ttk.Scrollbar(
            main_container,
            orient="vertical",
            command=main_scroll_canvas.yview,
        )

        main_scrollbar.pack(
            side="right",
            fill="y",
        )

        main_scroll_canvas.pack(
            side="left",
            fill="both",
            expand=True,
        )

        main_scroll_canvas.configure(
            yscrollcommand=main_scrollbar.set
        )

        # Bundan sonraki bütün dashboard bileşenleri
        # mevcut "main" değişkenini kullanmaya devam eder.
        main = tk.Frame(
            main_scroll_canvas,
            bg=BG,
        )

        main_scroll_window = (
            main_scroll_canvas.create_window(
                (0, 0),
                window=main,
                anchor="nw",
            )
        )

        def update_main_scrollregion(
            _event=None,
        ):

            region = (
                main_scroll_canvas.bbox(
                    "all"
                )
            )

            if region:

                main_scroll_canvas.configure(
                    scrollregion=region
                )

        def update_main_width(
            event,
        ):

            main_scroll_canvas.itemconfigure(
                main_scroll_window,
                width=event.width,
            )

        main.bind(
            "<Configure>",
            update_main_scrollregion,
        )

        main_scroll_canvas.bind(
            "<Configure>",
            update_main_width,
        )

        scroll_animation = {
            "job": None,
        }

        def smooth_scroll_dashboard(
            pixel_delta,
        ):

            if (
                main.winfo_reqheight()
                <= main_scroll_canvas.winfo_height()
            ):
                return

            region = (
                main_scroll_canvas.bbox(
                    "all"
                )
            )

            if not region:
                return

            content_height = (
                region[3]
                - region[1]
            )

            viewport_height = (
                main_scroll_canvas.winfo_height()
            )

            if (
                content_height <= 0
                or viewport_height <= 0
            ):
                return

            current_fraction = (
                main_scroll_canvas.yview()[0]
            )

            current_pixel = (
                current_fraction
                * content_height
            )

            max_pixel = max(
                content_height
                - viewport_height,
                0,
            )

            target_pixel = max(
                0,
                min(
                    max_pixel,
                    current_pixel
                    + pixel_delta,
                ),
            )

            target_fraction = (
                target_pixel
                / content_height
            )

            start_fraction = (
                current_fraction
            )

            if (
                scroll_animation[
                    "job"
                ]
                is not None
            ):

                try:

                    self.root.after_cancel(
                        scroll_animation[
                            "job"
                        ]
                    )

                except tk.TclError:
                    pass

            steps = 10
            duration_ms = 120
            frame_ms = max(
                duration_ms // steps,
                1,
            )

            def animate(
                step=1,
            ):

                progress = (
                    step / steps
                )

                # Ease-out:
                # başta hızlı, sonda yumuşak durur.
                eased = (
                    1
                    - (
                        1 - progress
                    ) ** 3
                )

                position = (
                    start_fraction
                    + (
                        target_fraction
                        - start_fraction
                    )
                    * eased
                )

                main_scroll_canvas.yview_moveto(
                    position
                )

                if step < steps:

                    scroll_animation[
                        "job"
                    ] = self.root.after(
                        frame_ms,
                        lambda:
                            animate(
                                step + 1
                            ),
                    )

                else:

                    scroll_animation[
                        "job"
                    ] = None

            animate()

        def on_main_mousewheel(
            event,
        ):

            pointer_x, pointer_y = (
                self.root.winfo_pointerxy()
            )

            canvas_x = (
                main_scroll_canvas.winfo_rootx()
            )

            canvas_y = (
                main_scroll_canvas.winfo_rooty()
            )

            canvas_width = (
                main_scroll_canvas.winfo_width()
            )

            canvas_height = (
                main_scroll_canvas.winfo_height()
            )

            inside = (
                canvas_x
                <= pointer_x
                < canvas_x + canvas_width
                and canvas_y
                <= pointer_y
                < canvas_y + canvas_height
            )

            if not inside:
                return None

            # Ubuntu / Linux
            if getattr(
                event,
                "num",
                None,
            ) == 4:

                smooth_scroll_dashboard(
                    -90
                )

                return "break"

            if getattr(
                event,
                "num",
                None,
            ) == 5:

                smooth_scroll_dashboard(
                    90
                )

                return "break"

            # Diğer sistemlerde mouse wheel
            delta = getattr(
                event,
                "delta",
                0,
            )

            if delta:

                direction = (
                    -1
                    if delta > 0
                    else 1
                )

                smooth_scroll_dashboard(
                    direction * 90
                )

                return "break"

            return None

        self.root.bind_all(
            "<MouseWheel>",
            on_main_mousewheel,
            add="+",
        )

        self.root.bind_all(
            "<Button-4>",
            on_main_mousewheel,
            add="+",
        )

        self.root.bind_all(
            "<Button-5>",
            on_main_mousewheel,
            add="+",
        )

        # ----------------------------------------------------
        # HEADER
        # ----------------------------------------------------

        header = tk.Frame(
            main,
            bg=BG,
        )

        header.pack(
            fill="x",
            padx=32,
            pady=(28, 18),
        )

        header.grid_columnconfigure(
            0,
            weight=1,
        )

        # ----------------------------------------------------
        # BAŞLIK
        # ----------------------------------------------------

        header_left = tk.Frame(
            header,
            bg=BG,
        )

        header_left.grid(
            row=0,
            column=0,
            sticky="w",
        )

        tk.Label(
            header_left,
            text="Test Dashboard",
            bg=BG,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                22,
                "bold",
            ),
        ).pack(
            anchor="w"
        )

        tk.Label(
            header_left,
            text=(
                "Test sonuçlarını incele, "
                "grafikleri görüntüle ve raporları aç."
            ),
            bg=BG,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            anchor="w",
            pady=(4, 0),
        )

        # ----------------------------------------------------
        # DURUM
        # ----------------------------------------------------

        self.status_badge = tk.Label(
            header,
            text="  HAZIR  ",
            bg="#153524",
            fg="#86efac",
            font=(
                "DejaVu Sans",
                9,
                "bold",
            ),
            padx=10,
            pady=6,
        )

        self.status_badge.grid(
            row=0,
            column=1,
            sticky="e",
            padx=(20, 0),
        )

        # ----------------------------------------------------
        # ARAÇ ÇUBUĞU
        # ----------------------------------------------------

        self.header_actions = tk.Frame(
            header,
            bg=BG,
        )

        self.header_actions.grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=(16, 0),
        )

        self.live_log_button = self.create_button(
            self.header_actions,
            text="Canlı Log",
            command=self.open_live_log,
            width=10,
        )

        self.live_log_button.pack(
            side="left",
            padx=(0, 10),
        )

        self.terminal_button = self.create_button(
            self.header_actions,
            text="TV Terminali",
            command=self.open_tv_terminal,
            width=12,
        )

        self.terminal_button.pack(
            side="left",
            padx=(0, 10),
        )

        self.compare_button = self.create_button(
            self.header_actions,
            text="Test Karşılaştır",
            command=self.open_compare_window,
            width=14,
        )

        self.compare_button.pack(
            side="left",
            padx=(0, 10),
        )

        self.history_button = self.create_button(
            self.header_actions,
            text="Trend Analizi",
            command=self.open_history_trends,
            width=14,
        )

        self.history_button.pack(
            side="left",
        )

        # Test durdurma butonu yalnızca aktif testte gösterilecek.
        self.stop_test_button = tk.Button(
            self.header_actions,
            text="Testi Durdur",
            command=self.request_stop_test,
            bg="#3b1f24",
            fg="#fca5a5",
            activebackground="#51262d",
            activeforeground="#fecaca",
            relief="flat",
            bd=0,
            cursor="hand2",
            font=(
                "DejaVu Sans",
                10,
                "bold",
            ),
            padx=18,
            pady=11,
        )

        # ----------------------------------------------------
        # TEST SEÇİCİ
        # ----------------------------------------------------

        selector_card = self.create_card(
            main
        )

        selector_card.pack(
            fill="x",
            padx=32,
            pady=(0, 18),
        )

        selector_inner = tk.Frame(
            selector_card,
            bg=CARD,
        )

        selector_inner.pack(
            fill="x",
            padx=20,
            pady=17,
        )

        tk.Label(
            selector_inner,
            text="Geçmiş Test",
            bg=CARD,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
                "bold",
            ),
        ).pack(
            side="left",
            padx=(0, 15),
        )

        self.run_combo = ttk.Combobox(
            selector_inner,
            textvariable=self.selected_run,
            state="readonly",
            style="Modern.TCombobox",
            font=(
                "DejaVu Sans",
                10,
            ),
        )

        self.run_combo.pack(
            side="left",
            fill="x",
            expand=True,
        )

        self.run_combo.bind(
            "<<ComboboxSelected>>",
            self.on_run_selected,
        )


        self.create_button(
            selector_inner,
            text="Yenile",
            command=self.refresh_runs,
        ).pack(
            side="left",
            padx=(12, 0),
        )
        # ----------------------------------------------------
        # KPI ÖZETİ
        # ----------------------------------------------------

        kpi_frame = tk.Frame(
            main,
            bg=BG,
        )

        kpi_frame.pack(
            fill="x",
            padx=32,
            pady=(0, 18),
        )

        self.create_kpi_card(
            kpi_frame,
            "Ana Ekran RAM",
            self.kpi_home_ram,
            "Ortalama kullanım",
        ).grid(
            row=0,
            column=0,
            padx=(0, 6),
            sticky="ew",
        )

        self.create_kpi_card(
            kpi_frame,
            "Video RAM",
            self.kpi_video_ram,
            "Ortalama kullanım",
        ).grid(
            row=0,
            column=1,
            padx=6,
            sticky="ew",
        )

        self.create_kpi_card(
            kpi_frame,
            "Video Artışı",
            self.kpi_video_change,
            "Ana ekrana göre",
        ).grid(
            row=0,
            column=2,
            padx=6,
            sticky="ew",
        )

        self.quality_kpi_card = self.create_kpi_card(
            kpi_frame,
            "Veri Kalitesi",
            self.kpi_quality,
            "Detayları görmek için tıkla",
            command=self.open_quality_details,
        )

        self.quality_kpi_card.grid(
            row=0,
            column=3,
            padx=(6, 0),
            sticky="ew",
        )

        for column in range(4):
            kpi_frame.columnconfigure(
                column,
                weight=1,
                uniform="kpi",
            )

        # ----------------------------------------------------
        # TEST ÖZETİ
        # ----------------------------------------------------

        self.test_summary_card = self.create_card(
            main
        )

        self.test_summary_card.pack(
            fill="x",
            padx=32,
            pady=(0, 18),
        )

        summary_header = tk.Frame(
            self.test_summary_card,
            bg=CARD,
        )

        summary_header.pack(
            fill="x",
            padx=20,
            pady=(16, 10),
        )

        tk.Label(
            summary_header,
            text="Test Özeti",
            bg=CARD,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                13,
                "bold",
            ),
        ).pack(
            side="left"
        )

        self.summary_status_badge = tk.Label(
            summary_header,
            text="  VERİ YOK  ",
            bg="#273244",
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
            padx=8,
            pady=5,
        )

        self.summary_status_badge.pack(
            side="right"
        )


        self.create_button(
            summary_header,
            text="GRAFİKLER",
            command=self.open_selected_graphs,
            width=12,
        ).pack(
            side="right",
            padx=(0, 10),
        )

        summary_grid = tk.Frame(
            self.test_summary_card,
            bg=CARD,
        )

        summary_grid.pack(
            fill="x",
            padx=20,
            pady=(0, 16),
        )

        self.summary_duration = tk.StringVar(
            value="—"
        )

        self.summary_samples = tk.StringVar(
            value="—"
        )

        self.summary_peak_ram = tk.StringVar(
            value="—"
        )

        self.summary_video_change = tk.StringVar(
            value="—"
        )

        self.summary_quality = tk.StringVar(
            value="—"
        )

        self.summary_health = tk.StringVar(
            value="—"
        )

        summary_items = [
            (
                "TEST SÜRESİ",
                self.summary_duration,
            ),
            (
                "TOPLAM ÖLÇÜM",
                self.summary_samples,
            ),
            (
                "EN YÜKSEK RAM",
                self.summary_peak_ram,
            ),
            (
                "VİDEO RAM DEĞİŞİMİ",
                self.summary_video_change,
            ),
            (
                "KALİTE",
                self.summary_quality,
            ),
            (
                "DURUM",
                self.summary_health,
            ),
        ]

        for index, (
            title,
            variable,
        ) in enumerate(summary_items):

            item = tk.Frame(
                summary_grid,
                bg=CARD,
            )

            row = index // 3
            column = index % 3

            item.grid(
                row=row,
                column=column,
                sticky="ew",
                padx=(
                    0 if column == 0 else 12,
                    12 if column < 2 else 0,
                ),
                pady=(3, 8),
            )

            tk.Label(
                item,
                text=title,
                bg=CARD,
                fg=TEXT_MUTED,
                font=(
                    "DejaVu Sans",
                    7,
                    "bold",
                ),
            ).pack(
                anchor="w"
            )

            tk.Label(
                item,
                textvariable=variable,
                bg=CARD,
                fg=TEXT,
                font=(
                    "DejaVu Sans",
                    10,
                    "bold",
                ),
            ).pack(
                anchor="w",
                pady=(3, 0),
            )

        for column in range(3):

            summary_grid.columnconfigure(
                column,
                weight=1,
                uniform="summary",
            )


        # ----------------------------------------------------
        # UYARI MERKEZİ
        # ----------------------------------------------------

        self.warning_center_card = self.create_card(
            main
        )

        self.warning_center_card.pack(
            fill="x",
            padx=32,
            pady=(0, 18),
        )

        warning_header = tk.Frame(
            self.warning_center_card,
            bg=CARD,
        )

        warning_header.pack(
            fill="x",
            padx=20,
            pady=(14, 8),
        )

        tk.Label(
            warning_header,
            text="Uyarı Merkezi",
            bg=CARD,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                12,
                "bold",
            ),
        ).pack(
            side="left"
        )

        self.warning_count_var = tk.StringVar(
            value="0"
        )

        self.warning_badge = tk.Label(
            warning_header,
            textvariable=self.warning_count_var,
            bg="#153524",
            fg="#86efac",
            font=(
                "DejaVu Sans",
                9,
                "bold",
            ),
            padx=10,
            pady=5,
        )

        self.warning_badge.pack(
            side="right"
        )

        warning_body = tk.Frame(
            self.warning_center_card,
            bg=CARD,
        )

        warning_body.pack(
            fill="x",
            padx=20,
            pady=(0, 14),
        )

        self.warning_summary_var = tk.StringVar(
            value="Test seçildiğinde kontroller gösterilir."
        )

        tk.Label(
            warning_body,
            textvariable=self.warning_summary_var,
            bg=CARD,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
            anchor="w",
        ).pack(
            side="left",
            fill="x",
            expand=True,
        )

        self.create_button(
            warning_body,
            text="Detayları Gör",
            command=self.open_warning_details,
        ).pack(
            side="right",
            padx=(16, 0),
        )

        self.current_warning_items = []


        # ----------------------------------------------------
        # OTOMATİK BULGULAR
        # ----------------------------------------------------

        self.auto_findings_card = self.create_card(
            main
        )

        self.auto_findings_card.pack(
            fill="x",
            padx=32,
            pady=(0, 18),
        )

        auto_findings_header = tk.Frame(
            self.auto_findings_card,
            bg=CARD,
        )

        auto_findings_header.pack(
            fill="x",
            padx=20,
            pady=(15, 7),
        )

        tk.Label(
            auto_findings_header,
            text="Otomatik Bulgular",
            bg=CARD,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                12,
                "bold",
            ),
        ).pack(
            side="left"
        )

        tk.Label(
            auto_findings_header,
            text="Seçilen testin öne çıkan analiz sonuçları",
            bg=CARD,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
            ),
        ).pack(
            side="right"
        )

        self.auto_findings_var = tk.StringVar(
            value=(
                "Test seçildiğinde otomatik "
                "bulgular burada gösterilir."
            )
        )

        tk.Label(
            self.auto_findings_card,
            textvariable=self.auto_findings_var,
            bg=CARD,
            fg=TEXT_SECONDARY,
            justify="left",
            anchor="w",
            wraplength=1000,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            fill="x",
            padx=20,
            pady=(0, 17),
        )


        # ----------------------------------------------------
        # ANALİZ KARTI
        # ----------------------------------------------------

        analysis_card = self.create_card(
            main
        )

        analysis_card.pack(
            fill="both",
            expand=True,
            padx=32,
            pady=(0, 18),
        )

        analysis_header = tk.Frame(
            analysis_card,
            bg=CARD,
        )

        analysis_header.pack(
            fill="x",
            padx=22,
            pady=(20, 15),
        )

        self.section_title(
            analysis_header,
            "Analiz Görünümleri",
            (
                "Seçilen test koşusuna ait "
                "performans grafiklerini görüntüle."
            ),
        )

        graphs = tk.Frame(
            analysis_card,
            bg=CARD,
        )

        graphs.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=(0, 20),
        )

        graph_buttons = [
            (
                "RAM Zaman Grafiği",
                "RAM kullanımının test boyunca değişimi",
                "performance_ram_timeline.png",
            ),
            (
                "Ortalama RAM Kullanımı",
                "Senaryoların ortalama RAM karşılaştırması",
                "performance_average_ram.png",
            ),
            (
                "Proses Belleği",
                "Proses bazlı RSS değişimleri",
                "process_video_change.png",
            ),
            (
                "Detaylı Bellek",
                "/proc/meminfo alanlarındaki değişimler",
                "memory_detail_changes.png",
            ),
            (
                "Bellek Karşılaştırması",
                "Ana ekran, video ve video sonrası karşılaştırma",
                "memory_detail_comparison.png",
            ),
            (
                "Veri Kalitesi",
                "Örnek sayısı ve veri bütünlüğü kontrolü",
                "quality_components.png",
            ),
        ]

        for index, (
            title,
            description,
            filename,
        ) in enumerate(
            graph_buttons
        ):

            row = index // 3
            column = index % 3

            card = tk.Frame(
                graphs,
                bg=CARD_HOVER,
                highlightbackground=BORDER,
                highlightthickness=1,
                cursor="hand2",
            )

            card.grid(
                row=row,
                column=column,
                padx=7,
                pady=7,
                sticky="nsew",
            )

            tk.Label(
                card,
                text=title,
                bg=CARD_HOVER,
                fg=TEXT,
                font=(
                    "DejaVu Sans",
                    10,
                    "bold",
                ),
            ).pack(
                anchor="w",
                padx=15,
                pady=(15, 4),
            )

            tk.Label(
                card,
                text=description,
                justify="left",
                wraplength=210,
                bg=CARD_HOVER,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    8,
                ),
            ).pack(
                anchor="w",
                padx=15,
                pady=(0, 13),
            )

            open_label = tk.Label(
                card,
                text="Grafiği aç  →",
                bg=CARD_HOVER,
                fg="#a5b4fc",
                font=(
                    "DejaVu Sans",
                    9,
                    "bold",
                ),
                cursor="hand2",
            )

            open_label.pack(
                anchor="w",
                padx=15,
                pady=(0, 15),
            )

            def open_graph(
                event=None,
                file=filename,
            ):

                resolved_file = (
                    self.resolve_graph_filename(
                        file
                    )
                )

                # Seçili grafiği hemen kaydet.
                self.current_graph_file = (
                    resolved_file
                )

                self.preview_title.configure(
                    text=self.graph_title(
                        resolved_file
                    )
                )

                # "Grafiği aç" gerçekten ayrı
                # grafik penceresini açar.
                self.show_graph(
                    resolved_file
                )

                # Dashboard önizlemesi popup'ın
                # açılmasını geciktirmesin.
                self.root.after(
                    30,
                    self.load_graph_preview,
                )

            for widget in (
                card,
                open_label,
                *card.winfo_children(),
            ):

                widget.bind(
                    "<Button-1>",
                    open_graph,
                )

        for column in range(3):
            graphs.columnconfigure(
                column,
                weight=1,
                uniform="graph",
            )

        for row in range(2):
            graphs.rowconfigure(
                row,
                weight=1,
            )
        # ----------------------------------------------------
        # GRAFİK ÖNİZLEME
        # ----------------------------------------------------

        preview_card = self.create_card(
            main
        )

        preview_card.pack(
            fill="both",
            expand=True,
            padx=32,
            pady=(0, 18),
        )

        preview_header = tk.Frame(
            preview_card,
            bg=CARD,
        )

        preview_header.pack(
            fill="x",
            padx=20,
            pady=(16, 10),
        )

        self.preview_title = tk.Label(
            preview_header,
            text="RAM Kullanım Zaman Grafiği",
            bg=CARD,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                12,
                "bold",
            ),
        )

        self.preview_title.pack(
            side="left"
        )

        graph_selector = tk.Frame(
            preview_header,
            bg=CARD,
        )

        graph_selector.pack(
            side="right",
            padx=(8, 0),
        )

        self.create_button(
            graph_selector,
            text="RAM Zaman",
            command=lambda: (
                self.select_graph_category(
                    "ram"
                )
            ),
        ).pack(
            side="left",
            padx=(0, 6),
        )

        self.create_button(
            graph_selector,
            text="Proses RSS",
            command=lambda: (
                self.select_graph_category(
                    "process"
                )
            ),
        ).pack(
            side="left",
            padx=(0, 6),
        )

        self.create_button(
            graph_selector,
            text="Veri Kalitesi",
            command=lambda: (
                self.select_graph_category(
                    "quality"
                )
            ),
        ).pack(
            side="left",
            padx=(0, 6),
        )

        self.create_button(
            preview_header,
            text="Tam Ekran Aç",
            command=self.open_current_graph_fullscreen,
        ).pack(
            side="right"
        )

        self.preview_area = tk.Frame(
            preview_card,
            bg="#0f172a",
            height=330,
        )

        self.preview_area.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=(0, 20),
        )

        self.preview_area.pack_propagate(False)

        self.preview_label = tk.Label(
            self.preview_area,
            text="Grafik yükleniyor...",
            bg="#0f172a",
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                10,
            ),
        )

        self.preview_label.pack(
            fill="both",
            expand=True,
        )

        self.preview_area.bind(
            "<Configure>",
            self.schedule_preview_resize,
        )

        # ----------------------------------------------------
        # ALT AKSİYONLAR
        # ----------------------------------------------------

        action_frame = tk.Frame(
            main,
            bg=BG,
        )

        action_frame.pack(
            fill="x",
            padx=32,
            pady=(0, 16),
        )

        self.create_button(
            action_frame,
            text="HTML RAPORU AÇ",
            command=self.open_html_report,
            accent=True,
        ).pack(
            side="left"
        )

        self.create_button(
            action_frame,
            text="Bulguları Göster",
            command=self.show_findings,
        ).pack(
            side="left",
            padx=(10, 0),
        )

        self.create_button(
            action_frame,
            text="Rapor Klasörünü Aç",
            command=self.open_report_folder,
        ).pack(
            side="left",
            padx=(10, 0),
        )

        self.status_label = tk.Label(
            action_frame,
            text="",
            bg=BG,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
            ),
        )

        self.status_label.pack(
            side="right",
        )

    # ========================================================
    # TEST LİSTESİ
    # ========================================================

    def get_runs(self):

        runs = []

        if not DATA_RUNS_DIR.exists():
            return runs

        for run_dir in DATA_RUNS_DIR.iterdir():

            if not run_dir.is_dir():
                continue

            system_file = (
                run_dir
                / "system_scenarios.csv"
            )

            # Geçmiş Test listesine yalnızca
            # gerçekten ölçüm verisi bulunan
            # test koşuları alınır.
            if not system_file.exists():
                continue

            try:

                with system_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                ) as file:

                    header = file.readline()
                    first_data_row = file.readline()

                if (
                    not header.strip()
                    or not first_data_row.strip()
                ):
                    continue

            except OSError:
                continue

            runs.append(
                run_dir.name
            )

        return sorted(
            runs,
            key=lambda name: (
                DATA_RUNS_DIR
                / name
            ).stat().st_mtime,
            reverse=True,
        )


    def open_quality_details(
        self,
    ):

        run_name = (
            self.selected_run.get()
        )

        if not run_name:

            messagebox.showwarning(
                "Test seçilmedi",
                "Önce bir test koşusu seç.",
            )
            return

        report_dir = (
            REPORT_RUNS_DIR
            / run_name
        )

        components_file = (
            report_dir
            / "quality_components.csv"
        )

        quality_file = (
            report_dir
            / "quality_report.txt"
        )

        system_file = (
            DATA_RUNS_DIR
            / run_name
            / "system_scenarios.csv"
        )

        if (
            not components_file.exists()
            and not quality_file.exists()
        ):

            messagebox.showwarning(
                "Veri Kalitesi",
                (
                    "Bu test için veri kalitesi "
                    "raporu bulunamadı."
                ),
            )
            return

        # -------------------------------------------------
        # TOPLAM PUAN / HARF NOTU
        # -------------------------------------------------

        quality_text = ""

        if quality_file.exists():

            try:

                quality_text = (
                    quality_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                pass

        score = None
        grade = None

        score_match = re.search(
            r"(\d+(?:\.\d+)?)\s*/\s*100",
            quality_text,
        )

        if score_match:

            score = float(
                score_match.group(1)
            )

        grade_match = re.search(
            r"(?:grade|not|derece)"
            r"\s*[:=]\s*([A-D])",
            quality_text,
            re.IGNORECASE,
        )

        if grade_match:

            grade = (
                grade_match
                .group(1)
                .upper()
            )

        elif score is not None:

            if score >= 90:
                grade = "A"

            elif score >= 75:
                grade = "B"

            elif score >= 60:
                grade = "C"

            else:
                grade = "D"

        # -------------------------------------------------
        # ÖLÇÜM SAYISI
        # -------------------------------------------------

        sample_count = 0

        if system_file.exists():

            try:

                with system_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                    newline="",
                ) as file:

                    reader = csv.DictReader(
                        file
                    )

                    for row in reader:

                        if (
                            row.get(
                                "phase",
                                "",
                            ).strip()
                        ):
                            sample_count += 1

            except OSError:
                pass

        # -------------------------------------------------
        # COMPONENT CSV
        # -------------------------------------------------

        components = []

        if components_file.exists():

            try:

                with components_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                    newline="",
                ) as file:

                    reader = csv.DictReader(
                        file
                    )

                    for row in reader:

                        if not row:
                            continue

                        components.append(
                            row
                        )

            except OSError:
                pass

        # -------------------------------------------------
        # PENCERE
        # -------------------------------------------------

        window = tk.Toplevel(
            self.root
        )

        window.title(
            f"Veri Kalitesi - {run_name}"
        )

        window.geometry(
            "720x570"
        )

        window.minsize(
            620,
            480,
        )

        window.configure(
            bg=BG
        )

        header = tk.Frame(
            window,
            bg=SIDEBAR,
        )

        header.pack(
            fill="x"
        )

        header_left = tk.Frame(
            header,
            bg=SIDEBAR,
        )

        header_left.pack(
            side="left",
            padx=24,
            pady=18,
        )

        tk.Label(
            header_left,
            text="Veri Kalitesi",
            bg=SIDEBAR,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                16,
                "bold",
            ),
        ).pack(
            anchor="w"
        )

        tk.Label(
            header_left,
            text=run_name,
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            anchor="w",
            pady=(3, 0),
        )

        if grade is not None:

            if grade == "A":
                badge_bg = "#153524"
                badge_fg = "#86efac"

            elif grade == "B":
                badge_bg = "#1e3a5f"
                badge_fg = "#93c5fd"

            elif grade == "C":
                badge_bg = "#3b2f16"
                badge_fg = "#fde68a"

            else:
                badge_bg = "#451a1a"
                badge_fg = "#fca5a5"

            badge_text = grade

            if score is not None:

                badge_text = (
                    f"{grade} · "
                    f"{score:.0f}/100"
                )

        else:

            badge_bg = "#273244"
            badge_fg = TEXT_SECONDARY
            badge_text = "—"

        tk.Label(
            header,
            text=f"  {badge_text}  ",
            bg=badge_bg,
            fg=badge_fg,
            font=(
                "DejaVu Sans",
                10,
                "bold",
            ),
            padx=10,
            pady=7,
        ).pack(
            side="right",
            padx=24,
        )

        # Açıklama
        explanation = self.create_card(
            window
        )

        explanation.pack(
            fill="x",
            padx=22,
            pady=(20, 12),
        )

        tk.Label(
            explanation,
            text=(
                "Bu puan TV performansını değil, "
                "toplanan test verisinin güvenilirliğini gösterir."
            ),
            bg=CARD,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
            justify="left",
            wraplength=620,
        ).pack(
            anchor="w",
            padx=18,
            pady=14,
        )

        # -------------------------------------------------
        # COMPONENT LİSTESİ
        # -------------------------------------------------

        content = self.create_card(
            window
        )

        content.pack(
            fill="both",
            expand=True,
            padx=22,
            pady=(0, 12),
        )

        tk.Label(
            content,
            text="PUAN DAĞILIMI",
            bg=CARD,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        ).pack(
            anchor="w",
            padx=18,
            pady=(16, 8),
        )

        component_frame = tk.Frame(
            content,
            bg=CARD,
        )

        component_frame.pack(
            fill="both",
            expand=True,
            padx=18,
            pady=(0, 12),
        )

        def component_label(
            row,
        ):

            text_value = " ".join(
                str(value)
                for value in row.values()
                if value is not None
            ).lower()

            if (
                "phase" in text_value
                or "aşama" in text_value
            ):
                return "Gerekli aşamalar"

            if (
                "sample" in text_value
                or "ölçüm" in text_value
                or "count" in text_value
            ):
                return "Ölçüm sayıları"

            if (
                "numeric" in text_value
                or "sayısal" in text_value
            ):
                return "Sayısal veriler"

            if (
                "timestamp" in text_value
                or "zaman" in text_value
            ):
                return "Zaman damgaları"

            if (
                "interval" in text_value
                or "regular" in text_value
                or "aralık" in text_value
            ):
                return "Ölçüm düzenliliği"

            if (
                "duplicate" in text_value
                or "tekrar" in text_value
            ):
                return "Tekrarlanan kayıtlar"

            for key in (
                "component",
                "criterion",
                "check",
                "name",
                "kontrol",
                "kategori",
            ):

                for real_key, value in row.items():

                    if (
                        key
                        in real_key.lower()
                        and value
                    ):
                        return str(value)

            first_value = next(
                (
                    str(value)
                    for value in row.values()
                    if value
                ),
                "Kontrol",
            )

            return first_value

        def numeric_value(
            row,
            wanted,
        ):

            for key, value in row.items():

                if value is None:
                    continue

                key_lower = (
                    key.lower()
                    .replace(" ", "_")
                )

                if wanted == "max":

                    matched = any(
                        token in key_lower
                        for token in (
                            "max",
                            "maximum",
                            "possible",
                            "total_point",
                            "max_puan",
                        )
                    )

                else:

                    matched = (
                        any(
                            token in key_lower
                            for token in (
                                "score",
                                "point",
                                "puan",
                                "earned",
                            )
                        )
                        and "max" not in key_lower
                        and "possible" not in key_lower
                    )

                if not matched:
                    continue

                match = re.search(
                    r"-?\d+(?:\.\d+)?",
                    str(value),
                )

                if match:

                    return float(
                        match.group(0)
                    )

            return None

        if components:

            for index, row in enumerate(
                components
            ):

                row_frame = tk.Frame(
                    component_frame,
                    bg=CARD,
                )

                row_frame.pack(
                    fill="x",
                    pady=5,
                )

                label = component_label(
                    row
                )

                earned = numeric_value(
                    row,
                    "score",
                )

                maximum = numeric_value(
                    row,
                    "max",
                )

                tk.Label(
                    row_frame,
                    text=label,
                    bg=CARD,
                    fg=TEXT,
                    font=(
                        "DejaVu Sans",
                        9,
                    ),
                ).pack(
                    side="left"
                )

                if earned is not None:

                    if maximum is not None:

                        value_text = (
                            f"{earned:g} / "
                            f"{maximum:g}"
                        )

                        passed = (
                            earned
                            >= maximum
                        )

                    else:

                        value_text = (
                            f"{earned:g} puan"
                        )

                        passed = True

                else:

                    value_text = "Kontrol edildi"
                    passed = True

                tk.Label(
                    row_frame,
                    text=(
                        "✓  "
                        if passed
                        else "•  "
                    )
                    + value_text,
                    bg=CARD,
                    fg=(
                        "#86efac"
                        if passed
                        else "#fde68a"
                    ),
                    font=(
                        "DejaVu Sans",
                        9,
                        "bold",
                    ),
                ).pack(
                    side="right"
                )

        else:

            tk.Label(
                component_frame,
                text=(
                    "Bileşen puanları bulunamadı. "
                    "Genel kalite raporu kullanılabilir."
                ),
                bg=CARD,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    9,
                ),
            ).pack(
                anchor="w"
            )

        # -------------------------------------------------
        # ALT ÖZET
        # -------------------------------------------------

        footer = tk.Frame(
            window,
            bg=BG,
        )

        footer.pack(
            fill="x",
            padx=22,
            pady=(0, 18),
        )

        tk.Label(
            footer,
            text=(
                f"{sample_count} / "
                f"{TOTAL_EXPECTED_SAMPLES} ölçüm"
            ),
            bg=BG,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
                "bold",
            ),
        ).pack(
            side="left"
        )

        if score is not None:

            if score >= 90:

                verdict = (
                    "Veri seti analiz için uygun."
                )

            elif score >= 75:

                verdict = (
                    "Veri seti kullanılabilir; "
                    "bazı kontroller incelenmeli."
                )

            else:

                verdict = (
                    "Eksik veya düzensiz veriler incelenmeli."
                )

            tk.Label(
                footer,
                text=verdict,
                bg=BG,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    9,
                ),
            ).pack(
                side="right"
            )


    def load_movie_summary(
        self,
        run_name,
    ):

        summary_file = (
            REPORT_RUNS_DIR
            / run_name
            / "movie_summary.csv"
        )

        if not summary_file.exists():
            return None

        try:

            with summary_file.open(
                "r",
                encoding="utf-8",
                errors="ignore",
                newline="",
            ) as file:

                reader = csv.DictReader(
                    file
                )

                row = next(
                    reader,
                    None,
                )

        except OSError:
            return None

        if not row:
            return None

        numeric_fields = (
            "total_samples",
            "baseline_samples",
            "movie_snapshots",
            "after_samples",
            "baseline_avg_ram_mb",
            "movie_avg_ram_mb",
            "movie_max_ram_mb",
            "after_avg_ram_mb",
            "movie_change_mb",
            "movie_change_percent",
            "recovery_gap_mb",
            "baseline_avg_load_1m",
            "movie_avg_load_1m",
            "movie_max_load_1m",
            "after_avg_load_1m",
            "quality_score",
        )

        for field in numeric_fields:

            value = row.get(
                field
            )

            if value in (
                None,
                "",
            ):
                row[field] = None
                continue

            try:
                row[field] = float(
                    value
                )

            except (
                ValueError,
                TypeError,
            ):
                row[field] = None

        return row


    def update_movie_kpis(
        self,
        run_name,
    ):

        movie = (
            self.load_movie_summary(
                run_name
            )
        )

        if not movie:

            self.kpi_home_ram.set(
                "—"
            )

            self.kpi_video_ram.set(
                "—"
            )

            self.kpi_video_change.set(
                "—"
            )

            self.kpi_quality.set(
                "—"
            )

            return

        baseline_ram = movie.get(
            "baseline_avg_ram_mb"
        )

        movie_ram = movie.get(
            "movie_avg_ram_mb"
        )

        movie_change = movie.get(
            "movie_change_mb"
        )

        quality_grade = (
            movie.get(
                "quality_grade"
            )
        )

        if baseline_ram is not None:

            self.kpi_home_ram.set(
                f"{baseline_ram:.0f} MB"
            )

        else:

            self.kpi_home_ram.set(
                "—"
            )

        if movie_ram is not None:

            self.kpi_video_ram.set(
                f"{movie_ram:.0f} MB"
            )

        else:

            self.kpi_video_ram.set(
                "—"
            )

        if movie_change is not None:

            self.kpi_video_change.set(
                f"{movie_change:+.0f} MB"
            )

        else:

            self.kpi_video_change.set(
                "—"
            )

        if quality_grade:

            self.kpi_quality.set(
                str(
                    quality_grade
                ).upper()
            )

        else:

            self.kpi_quality.set(
                "—"
            )


    def update_metric_labels(
        self,
        is_movie,
    ):

        replacements = {}

        if is_movie:

            replacements = {
                "ANA EKRAN RAM":
                    "FİLM ÖNCESİ RAM",

                "VIDEO RAM":
                    "FİLM ORT. RAM",

                "VİDEO RAM":
                    "FİLM ORT. RAM",

                "VIDEO ARTIŞI":
                    "FİLM ARTIŞI",

                "VİDEO ARTIŞI":
                    "FİLM ARTIŞI",

                "Ana ekrana göre":
                    "Film öncesine göre",

                "VIDEO RAM DEĞİŞİMİ":
                    "FİLM RAM DEĞİŞİMİ",

                "VİDEO RAM DEĞİŞİMİ":
                    "FİLM RAM DEĞİŞİMİ",

                "OYNATMA RAM DEĞİŞİMİ":
                    "FİLM RAM DEĞİŞİMİ",
            }

        else:

            replacements = {
                "FİLM ÖNCESİ RAM":
                    "ANA EKRAN RAM",

                "FİLM ORT. RAM":
                    "VIDEO RAM",

                "FİLM ARTIŞI":
                    "VIDEO ARTIŞI",

                "Film öncesine göre":
                    "Ana ekrana göre",

                "FİLM RAM DEĞİŞİMİ":
                    "VIDEO RAM DEĞİŞİMİ",
            }

        def walk(
            widget,
        ):

            try:

                current_text = (
                    widget.cget(
                        "text"
                    )
                )

            except (
                tk.TclError,
                AttributeError,
            ):

                current_text = None

            if (
                isinstance(
                    current_text,
                    str,
                )
                and current_text
                in replacements
            ):

                try:

                    widget.configure(
                        text=replacements[
                            current_text
                        ]
                    )

                except tk.TclError:
                    pass

            try:

                children = (
                    widget.winfo_children()
                )

            except (
                tk.TclError,
                AttributeError,
            ):

                children = []

            for child in children:

                walk(
                    child
                )

        walk(
            self.root
        )


    def update_kpis(self):

        run_name = (
            self.selected_run.get()
        )

        if not run_name:
            self.clear_kpis()
            return

        report_dir = (
            REPORT_RUNS_DIR
            / run_name
        )


        test_config = (
            self.get_run_test_config(
                run_name
            )
        )


        self.update_metric_labels(
            test_config.get(
                "test_type"
            )
            == "movie"
        )

        if (
            test_config.get(
                "test_type"
            )
            == "movie"
        ):

            self.update_movie_kpis(
                run_name
            )

            self.update_test_summary()

            return

        summary_file = (
            report_dir
            / "performance_summary.csv"
        )

        quality_file = (
            report_dir
            / "quality_report.txt"
        )

        home_ram = None
        video_ram = None

        # ----------------------------------------------
        # PERFORMANCE SUMMARY
        # ----------------------------------------------

        if summary_file.exists():

            try:

                with summary_file.open(
                    "r",
                    encoding="utf-8",
                    newline="",
                ) as file:

                    reader = csv.DictReader(
                        file
                    )

                    for row in reader:

                        phase = (
                            row.get("phase")
                            or next(
                                iter(
                                    row.values()
                                ),
                                "",
                            )
                        )

                        if phase == "home_screen":

                            home_ram = float(
                                row[
                                    "average_ram_mb"
                                ]
                            )

                        elif phase == "video_playback":

                            video_ram = float(
                                row[
                                    "average_ram_mb"
                                ]
                            )

            except (
                ValueError,
                KeyError,
                OSError,
            ):
                pass

        if home_ram is not None:

            self.kpi_home_ram.set(
                f"{home_ram:.0f} MB"
            )

        else:

            self.kpi_home_ram.set(
                "—"
            )

        if video_ram is not None:

            self.kpi_video_ram.set(
                f"{video_ram:.0f} MB"
            )

        else:

            self.kpi_video_ram.set(
                "—"
            )

        if (
            home_ram is not None
            and video_ram is not None
        ):

            difference = (
                video_ram - home_ram
            )

            self.kpi_video_change.set(
                f"{difference:+.0f} MB"
            )

        else:

            self.kpi_video_change.set(
                "—"
            )

        # ----------------------------------------------
        # QUALITY
        # ----------------------------------------------

        quality_text = ""

        if quality_file.exists():

            try:

                quality_text = (
                    quality_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                pass

        grade_match = re.search(
            r"(?:grade|not|derece)"
            r"\s*[:=]\s*([A-D])",
            quality_text,
            re.IGNORECASE,
        )

        if grade_match:

            self.kpi_quality.set(
                grade_match.group(1).upper()
            )

        else:

            score_match = re.search(
                r"(\d+(?:\.\d+)?)\s*/\s*100",
                quality_text,
            )

            if score_match:

                score = float(
                    score_match.group(1)
                )

                if score >= 90:
                    grade = "A"
                elif score >= 75:
                    grade = "B"
                elif score >= 60:
                    grade = "C"
                else:
                    grade = "D"

                self.kpi_quality.set(
                    grade
                )

            else:

                self.kpi_quality.set(
                    "—"
                )

        self.update_test_summary()

    def collect_movie_test_warnings(
        self,
        run_name,
        test_config,
    ):

        warnings = []

        run_dir = (
            DATA_RUNS_DIR
            / run_name
        )

        report_dir = (
            REPORT_RUNS_DIR
            / run_name
        )

        system_file = (
            run_dir
            / "system_scenarios.csv"
        )

        memory_detail_file = (
            run_dir
            / "memory_detail.csv"
        )

        console_file = (
            run_dir
            / "test_console.log"
        )

        raw_log_file = (
            run_dir
            / "raw_serial.log"
        )

        expected = dict(
            test_config.get(
                "expected_phase_samples",
                {},
            )
        )

        metadata = (
            test_config.get(
                "metadata",
                {},
            )
            or {}
        )

        phase_counts = {
            phase: 0
            for phase in expected
        }

        phase_times = {
            phase: []
            for phase in expected
        }

        duplicate_count = 0
        seen_records = set()

        detail_expected = {
            "movie_baseline": 1,
            "movie_playback": expected.get(
                "movie_playback",
                0,
            ),
            "after_movie": 1,
        }

        detail_counts = {
            phase: 0
            for phase in detail_expected
        }

        detail_phase_labels = {
            "movie_baseline": "Film öncesi",
            "movie_playback": "Film oynatma",
            "after_movie": "Film sonrası",
        }

        # -------------------------------------------------
        # SYSTEM CSV
        # -------------------------------------------------

        if not system_file.exists():

            warnings.append(
                (
                    "error",
                    "Film ölçüm dosyası bulunamadı",
                    (
                        "system_scenarios.csv "
                        "oluşturulmamış."
                    ),
                )
            )

            return warnings

        try:

            with system_file.open(
                "r",
                encoding="utf-8",
                errors="ignore",
                newline="",
            ) as file:

                reader = csv.DictReader(
                    file
                )

                for row in reader:

                    phase = (
                        row.get(
                            "phase",
                            "",
                        )
                        .strip()
                    )

                    if not phase:
                        continue

                    if phase in phase_counts:

                        phase_counts[
                            phase
                        ] += 1

                    timestamp_text = (
                        row.get(
                            "timestamp",
                            "",
                        )
                        .strip()
                    )

                    if not timestamp_text:
                        continue

                    record_key = (
                        phase,
                        timestamp_text,
                    )

                    if record_key in seen_records:

                        duplicate_count += 1

                    else:

                        seen_records.add(
                            record_key
                        )

                    for date_format in (
                        "%Y-%m-%d_%H:%M:%S",
                        "%Y-%m-%d %H:%M:%S",
                    ):

                        try:

                            parsed = datetime.strptime(
                                timestamp_text,
                                date_format,
                            )

                            if phase in phase_times:

                                phase_times[
                                    phase
                                ].append(
                                    parsed
                                )

                            break

                        except ValueError:
                            continue

        except OSError as error:

            warnings.append(
                (
                    "error",
                    "Film ölçüm dosyası okunamadı",
                    str(error),
                )
            )

            return warnings

        # -------------------------------------------------
        # MEMORY DETAIL CSV
        # -------------------------------------------------

        if not memory_detail_file.exists():

            warnings.append(
                (
                    "warning",
                    "Bellek detay dosyası bulunamadı",
                    (
                        "memory_detail.csv "
                        "oluşturulmamış."
                    ),
                )
            )

        else:

            try:

                with memory_detail_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                    newline="",
                ) as file:

                    reader = csv.DictReader(
                        file
                    )

                    for row in reader:

                        phase = (
                            row.get(
                                "phase",
                                "",
                            )
                            .strip()
                        )

                        if phase in detail_counts:

                            detail_counts[
                                phase
                            ] += 1

                for phase, expected_count in (
                    detail_expected.items()
                ):

                    actual = detail_counts.get(
                        phase,
                        0,
                    )

                    phase_name = (
                        detail_phase_labels.get(
                            phase,
                            phase,
                        )
                    )

                    if actual < expected_count:

                        warnings.append(
                            (
                                "warning",
                                (
                                    "Bellek detay "
                                    "snapshotı eksik"
                                ),
                                (
                                    f"{phase_name}: "
                                    f"{actual} / "
                                    f"{expected_count} "
                                    "ayrıntılı bellek "
                                    "snapshotı alındı."
                                ),
                            )
                        )

                    elif actual > expected_count:

                        warnings.append(
                            (
                                "warning",
                                (
                                    "Bellek detay "
                                    "snapshotı fazla"
                                ),
                                (
                                    f"{phase_name}: "
                                    f"{actual} snapshot "
                                    "bulundu; beklenen "
                                    f"{expected_count}."
                                ),
                            )
                        )

            except OSError as error:

                warnings.append(
                    (
                        "warning",
                        (
                            "Bellek detay dosyası "
                            "okunamadı"
                        ),
                        str(error),
                    )
                )

        # -------------------------------------------------
        # AŞAMA SAYILARI
        # -------------------------------------------------

        for phase, expected_count in (
            expected.items()
        ):

            actual = phase_counts.get(
                phase,
                0,
            )

            phase_name = PHASE_LABELS.get(
                phase,
                phase,
            )

            if actual < expected_count:

                warnings.append(
                    (
                        "warning",
                        f"{phase_name} ölçümleri eksik",
                        (
                            f"{actual} / "
                            f"{expected_count} "
                            "ölçüm mevcut."
                        ),
                    )
                )

            elif actual > expected_count:

                warnings.append(
                    (
                        "warning",
                        (
                            f"{phase_name} "
                            "ölçüm sayısı fazla"
                        ),
                        (
                            f"{actual} ölçüm bulundu; "
                            f"beklenen "
                            f"{expected_count}."
                        ),
                    )
                )

        # -------------------------------------------------
        # TEKRARLANAN SATIR
        # -------------------------------------------------

        if duplicate_count:

            warnings.append(
                (
                    "warning",
                    "Tekrarlanan ölçümler bulundu",
                    (
                        f"{duplicate_count} adet "
                        "aynı phase/timestamp "
                        "kaydı tespit edildi."
                    ),
                )
            )

        # -------------------------------------------------
        # ZAMAN ARALIKLARI
        # -------------------------------------------------

        normal_interval = int(
            metadata.get(
                "measurement_interval_seconds",
                5,
            )
            or 5
        )

        movie_interval = (
            int(
                metadata.get(
                    "snapshot_interval_minutes",
                    5,
                )
                or 5
            )
            * 60
        )

        for phase, timestamps in (
            phase_times.items()
        ):

            timestamps.sort()

            if phase == "movie_playback":

                expected_interval = (
                    movie_interval
                )

                tolerance = max(
                    15,
                    expected_interval
                    * 0.20,
                )

            else:

                expected_interval = (
                    normal_interval
                )

                tolerance = max(
                    2,
                    expected_interval
                    * 0.40,
                )

            irregular = 0

            for previous, current in zip(
                timestamps,
                timestamps[1:],
            ):

                delta = (
                    current - previous
                ).total_seconds()

                if not (
                    expected_interval
                    - tolerance
                    <= delta
                    <= expected_interval
                    + tolerance
                ):

                    irregular += 1

            if irregular:

                phase_name = (
                    PHASE_LABELS.get(
                        phase,
                        phase,
                    )
                )

                warnings.append(
                    (
                        "warning",
                        (
                            f"{phase_name} "
                            "örnekleme aralığı düzensiz"
                        ),
                        (
                            f"{irregular} geçiş "
                            "beklenen zaman "
                            "aralığının dışında."
                        ),
                    )
                )

        # -------------------------------------------------
        # LOG KONTROLÜ
        # -------------------------------------------------

        log_text = ""

        for log_file in (
            console_file,
            raw_log_file,
        ):

            if not log_file.exists():
                continue

            try:

                log_text += (
                    "\n"
                    + log_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                continue

        lower_log = (
            log_text.lower()
        )

        if (
            "traceback"
            in lower_log
            or "serialexception"
            in lower_log
            or "runtimeerror"
            in lower_log
        ):

            warnings.append(
                (
                    "error",
                    "Test logunda hata bulundu",
                    (
                        "Konsol veya seri logda "
                        "kritik hata ifadesi "
                        "tespit edildi."
                    ),
                )
            )

        if (
            "aborted"
            in lower_log
            or "core dumped"
            in lower_log
        ):

            warnings.append(
                (
                    "warning",
                    "Core dump / abort kaydı",
                    (
                        "Test loglarında abort "
                        "veya core dump ifadesi "
                        "bulundu."
                    ),
                )
            )

        if (
            "command_exit_code=\"130\""
            in lower_log
            or "kullanıcı tarafından iptal"
            in lower_log
        ):

            warnings.append(
                (
                    "info",
                    "Film testi iptal edildi",
                    (
                        "Test kullanıcı isteğiyle "
                        "tamamlanmadan durduruldu."
                    ),
                )
            )

        # -------------------------------------------------
        # RAPOR DOSYALARI
        # -------------------------------------------------

        expected_total = sum(
            expected.values()
        )

        actual_total = sum(
            phase_counts.values()
        )

        if (
            expected_total > 0
            and actual_total >= expected_total
        ):

            required_reports = (
                (
                    "movie_summary.csv",
                    "Film özeti",
                ),
                (
                    "movie_quality_report.txt",
                    "Film veri kalitesi raporu",
                ),
                (
                    "movie_report.html",
                    "Film HTML raporu",
                ),
            )

            for filename, label in (
                required_reports
            ):

                if not (
                    report_dir
                    / filename
                ).exists():

                    warnings.append(
                        (
                            "warning",
                            f"{label} eksik",
                            (
                                f"{filename} "
                                "oluşturulmamış."
                            ),
                        )
                    )

        return warnings


    def collect_test_warnings(
        self,
        run_name,
    ):

        warnings = []


        test_config = (
            self.get_run_test_config(
                run_name
            )
        )

        if (
            test_config.get(
                "test_type"
            )
            == "movie"
        ):

            return (
                self.collect_movie_test_warnings(
                    run_name,
                    test_config,
                )
            )

        run_dir = (
            DATA_RUNS_DIR
            / run_name
        )

        report_dir = (
            REPORT_RUNS_DIR
            / run_name
        )

        system_file = (
            run_dir
            / "system_scenarios.csv"
        )

        console_file = (
            run_dir
            / "test_console.log"
        )

        raw_log_file = (
            run_dir
            / "raw_serial.log"
        )

        summary_file = (
            report_dir
            / "performance_summary.csv"
        )

        quality_file = (
            report_dir
            / "quality_report.txt"
        )

        html_report = (
            report_dir
            / "smart_tv_performance_report.html"
        )

        # -------------------------------------------------
        # ÖLÇÜM VERİLERİ
        # -------------------------------------------------

        phase_counts = {
            phase: 0
            for phase in EXPECTED_PHASE_SAMPLES
        }

        phase_times = {
            phase: []
            for phase in EXPECTED_PHASE_SAMPLES
        }

        total_samples = 0
        seen_records = set()
        duplicate_count = 0

        if not system_file.exists():

            warnings.append(
                (
                    "error",
                    "Ölçüm dosyası bulunamadı",
                    (
                        "system_scenarios.csv "
                        "oluşturulmamış."
                    ),
                )
            )

        else:

            try:

                with system_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                    newline="",
                ) as file:

                    reader = csv.DictReader(
                        file
                    )

                    for row in reader:

                        phase = (
                            row.get(
                                "phase",
                                "",
                            )
                            .strip()
                        )

                        if not phase:
                            continue

                        total_samples += 1

                        if phase in phase_counts:

                            phase_counts[
                                phase
                            ] += 1

                        timestamp_text = (
                            row.get(
                                "timestamp",
                                "",
                            )
                            .strip()
                        )

                        if timestamp_text:

                            record_key = (
                                phase,
                                timestamp_text,
                            )

                            if (
                                record_key
                                in seen_records
                            ):

                                duplicate_count += 1

                            else:

                                seen_records.add(
                                    record_key
                                )

                            for date_format in (
                                "%Y-%m-%d_%H:%M:%S",
                                "%Y-%m-%d %H:%M:%S",
                            ):

                                try:

                                    parsed = (
                                        datetime.strptime(
                                            timestamp_text,
                                            date_format,
                                        )
                                    )

                                    if (
                                        phase
                                        in phase_times
                                    ):

                                        phase_times[
                                            phase
                                        ].append(
                                            parsed
                                        )

                                    break

                                except ValueError:
                                    continue

            except OSError as exc:

                warnings.append(
                    (
                        "error",
                        "Ölçüm dosyası okunamadı",
                        str(exc),
                    )
                )

        # -------------------------------------------------
        # AŞAMA / ÖLÇÜM SAYISI
        # -------------------------------------------------

        for phase, expected in (
            EXPECTED_PHASE_SAMPLES.items()
        ):

            actual = phase_counts.get(
                phase,
                0,
            )

            phase_name = (
                PHASE_LABELS.get(
                    phase,
                    phase,
                )
            )

            if actual == 0:

                warnings.append(
                    (
                        "warning",
                        f"{phase_name} aşaması yok",
                        (
                            f"Beklenen {expected} ölçümden "
                            "hiçbiri bulunamadı."
                        ),
                    )
                )

            elif actual < expected:

                warnings.append(
                    (
                        "warning",
                        (
                            f"{phase_name} ölçümleri eksik"
                        ),
                        (
                            f"{actual} / {expected} "
                            "ölçüm mevcut."
                        ),
                    )
                )

            elif actual > expected:

                warnings.append(
                    (
                        "warning",
                        (
                            f"{phase_name} ölçüm sayısı fazla"
                        ),
                        (
                            f"{actual} ölçüm bulundu; "
                            f"beklenen {expected}."
                        ),
                    )
                )

        # -------------------------------------------------
        # DUPLICATE
        # -------------------------------------------------

        if duplicate_count:

            warnings.append(
                (
                    "warning",
                    "Tekrarlanan ölçüm kaydı",
                    (
                        f"{duplicate_count} adet aynı "
                        "aşama/zaman kaydı bulundu."
                    ),
                )
            )

        # -------------------------------------------------
        # 5 SANİYELİK ÖLÇÜM DÜZENİ
        #
        # Aşama geçişlerini kontrol etmiyoruz çünkü
        # kullanıcı müdahalesi sırasında doğal bekleme var.
        # -------------------------------------------------

        irregular_phases = []

        for phase, timestamps in (
            phase_times.items()
        ):

            if len(timestamps) < 2:
                continue

            irregular_count = 0

            for index in range(
                1,
                len(timestamps),
            ):

                difference = (
                    timestamps[index]
                    - timestamps[index - 1]
                ).total_seconds()

                if (
                    difference < 3
                    or difference > 7
                ):

                    irregular_count += 1

            if irregular_count:

                irregular_phases.append(
                    (
                        phase,
                        irregular_count,
                    )
                )

        for phase, count in irregular_phases:

            phase_name = PHASE_LABELS.get(
                phase,
                phase,
            )

            warnings.append(
                (
                    "warning",
                    (
                        f"{phase_name} ölçüm aralığı "
                        "düzensiz"
                    ),
                    (
                        f"{count} ölçüm aralığı "
                        "beklenen yaklaşık 5 saniyelik "
                        "aralığın dışında."
                    ),
                )
            )

        # -------------------------------------------------
        # LOGLAR
        # -------------------------------------------------

        console_text = ""
        raw_text = ""

        if console_file.exists():

            try:

                console_text = (
                    console_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                pass

        if raw_log_file.exists():

            try:

                raw_text = (
                    raw_log_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                pass

        combined_text = (
            console_text
            + "\n"
            + raw_text
        )

        combined_lower = (
            combined_text.lower()
        )

        cancelled = any(
            phrase in combined_lower
            for phrase in (
                "gui üzerinden durduruldu",
                "ctrl+c ile durduruldu",
                "kullanıcı tarafından iptal edildi",
                "test iptal edildi",
            )
        )

        if cancelled:

            warnings.append(
                (
                    "info",
                    "Test kullanıcı tarafından durduruldu",
                    (
                        f"{total_samples} / "
                        f"{TOTAL_EXPECTED_SAMPLES} "
                        "ölçüm kaydedildi."
                    ),
                )
            )

        fatal_patterns = (
            (
                "traceback (most recent call last)",
                "Python traceback kaydı",
            ),
            (
                "runtimeerror:",
                "RuntimeError kaydı",
            ),
            (
                "serialexception",
                "Seri bağlantı hatası",
            ),
        )

        for pattern, description in (
            fatal_patterns
        ):

            if pattern in combined_lower:

                warnings.append(
                    (
                        "error",
                        description,
                        (
                            "Test konsolunda bu hata "
                            "ifadesi tespit edildi."
                        ),
                    )
                )

        core_patterns = (
            "core dumped",
            "coredump occurred",
        )

        if any(
            pattern in combined_lower
            for pattern in core_patterns
        ):

            warnings.append(
                (
                    "error",
                    "Core dump kaydı tespit edildi",
                    (
                        "TV veya test sürecine ait "
                        "loglarda core dump ifadesi var."
                    ),
                )
            )

        if re.search(
            r"\baborted\b",
            combined_lower,
        ):

            warnings.append(
                (
                    "error",
                    "Aborted kaydı tespit edildi",
                    (
                        "Loglarda bir işlemin "
                        "beklenmedik şekilde sonlandığını "
                        "belirten Aborted kaydı var."
                    ),
                )
            )

        # -------------------------------------------------
        # ANALİZ / RAPOR DOSYALARI
        # -------------------------------------------------

        measurement_complete = (
            total_samples
            >= TOTAL_EXPECTED_SAMPLES
        )

        if (
            measurement_complete
            and not summary_file.exists()
        ):

            warnings.append(
                (
                    "error",
                    "Performans analizi eksik",
                    (
                        "Ölçümler tamamlanmış ancak "
                        "performance_summary.csv yok."
                    ),
                )
            )

        if (
            measurement_complete
            and not quality_file.exists()
        ):

            warnings.append(
                (
                    "warning",
                    "Veri kalitesi raporu eksik",
                    (
                        "Ölçümler tamamlanmış ancak "
                        "quality_report.txt yok."
                    ),
                )
            )

        if (
            measurement_complete
            and not html_report.exists()
        ):

            warnings.append(
                (
                    "warning",
                    "HTML raporu oluşturulmamış",
                    (
                        "Test ölçümleri tamamlanmış ancak "
                        "HTML raporu bulunamadı."
                    ),
                )
            )

        return warnings


    def update_warning_center(
        self,
    ):

        if not hasattr(
            self,
            "warning_count_var",
        ):
            return

        run_name = (
            self.selected_run.get()
        )

        if not run_name:

            self.clear_warning_center()
            return

        warnings = (
            self.collect_test_warnings(
                run_name
            )
        )

        self.current_warning_items = (
            warnings
        )

        error_count = sum(
            1
            for severity, _, _ in warnings
            if severity == "error"
        )

        warning_count = sum(
            1
            for severity, _, _ in warnings
            if severity == "warning"
        )

        info_count = sum(
            1
            for severity, _, _ in warnings
            if severity == "info"
        )

        problem_count = (
            error_count
            + warning_count
        )

        self.warning_count_var.set(
            str(problem_count)
        )

        if error_count:

            self.warning_badge.configure(
                bg="#451a1a",
                fg="#fca5a5",
            )

            self.warning_summary_var.set(
                (
                    f"{error_count} hata, "
                    f"{warning_count} uyarı "
                    "tespit edildi."
                )
            )

        elif warning_count:

            self.warning_badge.configure(
                bg="#3b2f16",
                fg="#fde68a",
            )

            self.warning_summary_var.set(
                (
                    f"{warning_count} uyarı "
                    "tespit edildi. "
                    "Detayları inceleyebilirsin."
                )
            )

        elif info_count:

            self.warning_badge.configure(
                bg="#1e3a5f",
                fg="#93c5fd",
            )

            self.warning_summary_var.set(
                (
                    "Kritik sorun yok; "
                    "test tamamlanmadan durdurulmuş."
                )
            )

        else:

            self.warning_badge.configure(
                bg="#153524",
                fg="#86efac",
            )

            self.warning_summary_var.set(
                "✓ Kritik sorun veya uyarı bulunmadı."
            )


    def clear_warning_center(
        self,
    ):

        if not hasattr(
            self,
            "warning_count_var",
        ):
            return

        self.warning_count_var.set(
            "0"
        )

        self.warning_summary_var.set(
            "Test seçildiğinde kontroller gösterilir."
        )

        self.warning_badge.configure(
            bg="#273244",
            fg=TEXT_SECONDARY,
        )

        self.current_warning_items = []


    def open_warning_details(
        self,
    ):

        run_name = (
            self.selected_run.get()
        )

        if not run_name:

            messagebox.showwarning(
                "Uyarı Merkezi",
                "Önce bir test koşusu seç.",
            )
            return

        self.update_warning_center()

        items = list(
            self.current_warning_items
        )

        window = tk.Toplevel(
            self.root
        )

        window.title(
            f"Uyarı Merkezi - {run_name}"
        )

        window.geometry(
            "760x560"
        )

        window.minsize(
            640,
            450,
        )

        window.configure(
            bg=BG
        )

        # -------------------------------------------------
        # HEADER
        # -------------------------------------------------

        header = tk.Frame(
            window,
            bg=SIDEBAR,
        )

        header.pack(
            fill="x"
        )

        header_left = tk.Frame(
            header,
            bg=SIDEBAR,
        )

        header_left.pack(
            side="left",
            padx=24,
            pady=18,
        )

        tk.Label(
            header_left,
            text="Uyarı Merkezi",
            bg=SIDEBAR,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                16,
                "bold",
            ),
        ).pack(
            anchor="w"
        )

        tk.Label(
            header_left,
            text=run_name,
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            anchor="w",
            pady=(3, 0),
        )

        error_count = sum(
            1
            for severity, _, _ in items
            if severity == "error"
        )

        warning_count = sum(
            1
            for severity, _, _ in items
            if severity == "warning"
        )

        problem_count = (
            error_count
            + warning_count
        )

        if error_count:

            badge_bg = "#451a1a"
            badge_fg = "#fca5a5"

        elif warning_count:

            badge_bg = "#3b2f16"
            badge_fg = "#fde68a"

        else:

            badge_bg = "#153524"
            badge_fg = "#86efac"

        tk.Label(
            header,
            text=(
                f"  {problem_count} "
                "SORUN  "
            ),
            bg=badge_bg,
            fg=badge_fg,
            font=(
                "DejaVu Sans",
                9,
                "bold",
            ),
            padx=10,
            pady=7,
        ).pack(
            side="right",
            padx=24,
        )

        # -------------------------------------------------
        # İÇERİK
        # -------------------------------------------------

        outer = self.create_card(
            window
        )

        outer.pack(
            fill="both",
            expand=True,
            padx=22,
            pady=20,
        )

        if not items:

            tk.Label(
                outer,
                text="✓",
                bg=CARD,
                fg="#86efac",
                font=(
                    "DejaVu Sans",
                    28,
                    "bold",
                ),
            ).pack(
                pady=(55, 10),
            )

            tk.Label(
                outer,
                text=(
                    "Kritik sorun veya "
                    "uyarı bulunmadı."
                ),
                bg=CARD,
                fg=TEXT,
                font=(
                    "DejaVu Sans",
                    12,
                    "bold",
                ),
            ).pack()

            tk.Label(
                outer,
                text=(
                    "Ölçüm, log ve rapor "
                    "kontrolleri başarılı."
                ),
                bg=CARD,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    9,
                ),
            ).pack(
                pady=(6, 0),
            )

            return

        canvas = tk.Canvas(
            outer,
            bg=CARD,
            highlightthickness=0,
        )

        scrollbar = ttk.Scrollbar(
            outer,
            orient="vertical",
            command=canvas.yview,
        )

        content = tk.Frame(
            canvas,
            bg=CARD,
        )

        content_window = (
            canvas.create_window(
                (0, 0),
                window=content,
                anchor="nw",
            )
        )

        canvas.configure(
            yscrollcommand=scrollbar.set
        )

        def update_scrollregion(
            event=None,
        ):

            canvas.configure(
                scrollregion=(
                    canvas.bbox("all")
                )
            )

        def update_content_width(
            event,
        ):

            canvas.itemconfigure(
                content_window,
                width=event.width,
            )

        content.bind(
            "<Configure>",
            update_scrollregion,
        )

        canvas.bind(
            "<Configure>",
            update_content_width,
        )

        canvas.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(18, 0),
            pady=18,
        )

        scrollbar.pack(
            side="right",
            fill="y",
            padx=(0, 12),
            pady=18,
        )

        for severity, title, detail in items:

            if severity == "error":

                symbol = "✕"
                symbol_fg = "#fca5a5"
                level_text = "HATA"

            elif severity == "warning":

                symbol = "⚠"
                symbol_fg = "#fde68a"
                level_text = "UYARI"

            else:

                symbol = "●"
                symbol_fg = "#93c5fd"
                level_text = "BİLGİ"

            item = tk.Frame(
                content,
                bg=CARD_HOVER,
                highlightbackground=BORDER,
                highlightthickness=1,
            )

            item.pack(
                fill="x",
                pady=5,
            )

            symbol_label = tk.Label(
                item,
                text=symbol,
                bg=CARD_HOVER,
                fg=symbol_fg,
                font=(
                    "DejaVu Sans",
                    13,
                    "bold",
                ),
                width=3,
            )

            symbol_label.pack(
                side="left",
                padx=(10, 4),
                pady=12,
            )

            text_frame = tk.Frame(
                item,
                bg=CARD_HOVER,
            )

            text_frame.pack(
                side="left",
                fill="x",
                expand=True,
                pady=10,
            )

            tk.Label(
                text_frame,
                text=title,
                bg=CARD_HOVER,
                fg=TEXT,
                font=(
                    "DejaVu Sans",
                    9,
                    "bold",
                ),
                anchor="w",
            ).pack(
                fill="x"
            )

            tk.Label(
                text_frame,
                text=detail,
                bg=CARD_HOVER,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    8,
                ),
                anchor="w",
                justify="left",
                wraplength=520,
            ).pack(
                fill="x",
                pady=(3, 0),
            )

            tk.Label(
                item,
                text=level_text,
                bg=CARD_HOVER,
                fg=symbol_fg,
                font=(
                    "DejaVu Sans",
                    7,
                    "bold",
                ),
            ).pack(
                side="right",
                padx=12,
            )


    def update_movie_test_summary(
        self,
        run_name,
        test_config,
    ):

        movie = (
            self.load_movie_summary(
                run_name
            )
        )

        metadata = (
            test_config.get(
                "metadata",
                {},
            )
            or {}
        )

        expected_total = int(
            test_config.get(
                "total_expected_samples",
                0,
            )
            or 0
        )

        run_dir = (
            DATA_RUNS_DIR
            / run_name
        )

        report_dir = (
            REPORT_RUNS_DIR
            / run_name
        )

        system_file = (
            run_dir
            / "system_scenarios.csv"
        )

        console_file = (
            run_dir
            / "test_console.log"
        )

        movie_report = (
            report_dir
            / "movie_report.html"
        )

        # -------------------------------------------------
        # SÜRE
        # -------------------------------------------------

        duration = metadata.get(
            "movie_duration_minutes"
        )

        if duration is not None:

            self.summary_duration.set(
                f"{duration} dk"
            )

        else:

            self.summary_duration.set(
                "—"
            )

        # -------------------------------------------------
        # ÖLÇÜM SAYISI
        # -------------------------------------------------

        actual_samples = 0

        if movie:

            total_value = movie.get(
                "total_samples"
            )

            if total_value is not None:

                actual_samples = int(
                    total_value
                )

        elif system_file.exists():

            try:

                with system_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                    newline="",
                ) as file:

                    actual_samples = sum(
                        1
                        for _ in csv.DictReader(
                            file
                        )
                    )

            except OSError:
                actual_samples = 0

        self.summary_samples.set(
            f"{actual_samples} / "
            f"{expected_total}"
        )

        # -------------------------------------------------
        # FILM MAKSIMUM RAM
        # -------------------------------------------------

        movie_max = (
            movie.get(
                "movie_max_ram_mb"
            )
            if movie
            else None
        )

        if movie_max is not None:

            self.summary_peak_ram.set(
                f"{movie_max:.0f} MB"
            )

        else:

            self.summary_peak_ram.set(
                "—"
            )

        # -------------------------------------------------
        # FİLM SONRASI TOPARLANMA FARKI
        # -------------------------------------------------

        recovery_gap = (
            movie.get(
                "recovery_gap_mb"
            )
            if movie
            else None
        )

        if recovery_gap is not None:

            self.summary_video_change.set(
                f"{recovery_gap:+.0f} MB"
            )

        else:

            self.summary_video_change.set(
                "—"
            )

        # -------------------------------------------------
        # VERİ KALİTESİ
        # -------------------------------------------------

        quality_score = (
            movie.get(
                "quality_score"
            )
            if movie
            else None
        )

        quality_grade = (
            movie.get(
                "quality_grade"
            )
            if movie
            else None
        )

        if (
            quality_score is not None
            and quality_grade
        ):

            self.summary_quality.set(
                f"{quality_grade} · "
                f"{quality_score:.1f}/100"
            )

        elif quality_grade:

            self.summary_quality.set(
                str(
                    quality_grade
                )
            )

        else:

            self.summary_quality.set(
                "—"
            )

        # -------------------------------------------------
        # TOPARLANMA
        # -------------------------------------------------

        recovery_gap = (
            movie.get(
                "recovery_gap_mb"
            )
            if movie
            else None
        )

        if recovery_gap is None:

            self.summary_health.set(
                "—"
            )

        elif recovery_gap <= 0:

            self.summary_health.set(
                "Toparlandı "
                f"({recovery_gap:+.0f} MB)"
            )

        elif recovery_gap <= 50:

            self.summary_health.set(
                "Başlangıca yakın "
                f"({recovery_gap:+.0f} MB)"
            )

        else:

            self.summary_health.set(
                "İncelenmeli "
                f"({recovery_gap:+.0f} MB)"
            )

        # -------------------------------------------------
        # TEST DURUMU
        # -------------------------------------------------

        console_text = ""

        if console_file.exists():

            try:

                console_text = (
                    console_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                console_text = ""

        console_lower = (
            console_text.lower()
        )

        if (
            "command_exit_code=\"130\""
            in console_lower
            or "kullanıcı tarafından iptal"
            in console_lower
        ):

            badge_text = (
                "  İPTAL EDİLDİ  "
            )

            badge_bg = "#3b2f16"
            badge_fg = "#fde68a"

        elif (
            "traceback"
            in console_lower
            or "serialexception"
            in console_lower
            or (
                "command_exit_code="
                in console_lower
                and
                "command_exit_code=\"0\""
                not in console_lower
            )
        ):

            badge_text = (
                "  HATA  "
            )

            badge_bg = "#451a1a"
            badge_fg = "#fca5a5"

        elif (
            movie_report.exists()
            and expected_total > 0
            and actual_samples
            >= expected_total
        ):

            badge_text = (
                "  TAMAMLANDI  "
            )

            badge_bg = "#153524"
            badge_fg = "#86efac"

        elif actual_samples > 0:

            badge_text = (
                "  EKSİK  "
            )

            badge_bg = "#3b2f16"
            badge_fg = "#fde68a"

        else:

            badge_text = (
                "  VERİ YOK  "
            )

            badge_bg = "#273244"
            badge_fg = TEXT_SECONDARY

        self.summary_status_badge.configure(
            text=badge_text,
            bg=badge_bg,
            fg=badge_fg,
        )


    def update_summary_labels(
        self,
        is_movie,
    ):

        if not hasattr(
            self,
            "test_summary_card",
        ):
            return

        if is_movie:

            replacements = {
                "EN YÜKSEK RAM":
                    "FİLM MAKS. RAM",

                "VİDEO RAM DEĞİŞİMİ":
                    "TOPARLANMA FARKI",

                "VIDEO RAM DEĞİŞİMİ":
                    "TOPARLANMA FARKI",

                "FİLM RAM DEĞİŞİMİ":
                    "TOPARLANMA FARKI",
            }

        else:

            replacements = {
                "FİLM MAKS. RAM":
                    "EN YÜKSEK RAM",

                "TOPARLANMA FARKI":
                    "VİDEO RAM DEĞİŞİMİ",
            }

        def walk(widget):

            try:
                current_text = widget.cget(
                    "text"
                )

            except (
                tk.TclError,
                AttributeError,
            ):
                current_text = None

            if (
                isinstance(
                    current_text,
                    str,
                )
                and current_text
                in replacements
            ):

                try:
                    widget.configure(
                        text=replacements[
                            current_text
                        ]
                    )

                except tk.TclError:
                    pass

            try:
                children = (
                    widget.winfo_children()
                )

            except (
                tk.TclError,
                AttributeError,
            ):
                children = []

            for child in children:
                walk(child)

        walk(
            self.test_summary_card
        )



    def open_selected_graphs(
        self,
    ):

        run_name = (
            self.selected_run.get()
            .strip()
        )

        if not run_name:

            messagebox.showwarning(
                "Grafikler",
                "Önce bir test koşusu seç.",
            )
            return

        report_dir = (
            REPORT_RUNS_DIR
            / run_name
        )

        if not report_dir.exists():

            messagebox.showwarning(
                "Grafikler",
                (
                    "Bu test için rapor "
                    "klasörü bulunamadı."
                ),
            )
            return

        test_config = (
            self.get_run_test_config(
                run_name
            )
        )

        all_graphs = sorted(
            report_dir.glob(
                "*.png"
            )
        )

        if (
            test_config.get(
                "test_type"
            )
            == "movie"
        ):

            movie_graphs = [
                graph
                for graph in all_graphs
                if graph.name.startswith(
                    "movie_"
                )
            ]

            graph_files = (
                movie_graphs
                if movie_graphs
                else all_graphs
            )

        else:

            graph_files = all_graphs

        if not graph_files:

            messagebox.showwarning(
                "Grafikler",
                (
                    "Seçilen test için "
                    "grafik bulunamadı."
                ),
            )
            return

        # ====================================================
        # WINDOW
        # ====================================================

        window = tk.Toplevel(
            self.root
        )

        window.title(
            f"Test Grafikleri - {run_name}"
        )

        screen_width = (
            window.winfo_screenwidth()
        )

        screen_height = (
            window.winfo_screenheight()
        )

        window_width = int(
            screen_width * 0.90
        )

        window_height = int(
            screen_height * 0.86
        )

        x = max(
            0,
            (
                screen_width
                - window_width
            )
            // 2,
        )

        y = max(
            0,
            (
                screen_height
                - window_height
            )
            // 2,
        )

        window.geometry(
            (
                f"{window_width}x"
                f"{window_height}+"
                f"{x}+{y}"
            )
        )

        window.minsize(
            760,
            500,
        )

        window.configure(
            bg=BG
        )

        # ====================================================
        # HEADER
        # ====================================================

        header = tk.Frame(
            window,
            bg=SIDEBAR,
        )

        header.pack(
            fill="x"
        )

        header_left = tk.Frame(
            header,
            bg=SIDEBAR,
        )

        header_left.pack(
            side="left",
            fill="x",
            expand=True,
            padx=22,
            pady=13,
        )

        tk.Label(
            header_left,
            text="Test Grafikleri",
            bg=SIDEBAR,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                15,
                "bold",
            ),
        ).pack(
            anchor="w"
        )

        tk.Label(
            header_left,
            text=run_name,
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            anchor="w",
            pady=(3, 0),
        )

        # ====================================================
        # BODY
        # ====================================================

        body = tk.Frame(
            window,
            bg=BG,
        )

        body.pack(
            fill="both",
            expand=True,
            padx=18,
            pady=18,
        )

        body.grid_rowconfigure(
            0,
            weight=1,
        )

        body.grid_columnconfigure(
            0,
            weight=0,
        )

        body.grid_columnconfigure(
            1,
            weight=1,
        )

        # ====================================================
        # SOL PANEL
        # ====================================================

        left = self.create_card(
            body
        )

        left.grid(
            row=0,
            column=0,
            sticky="ns",
            padx=(0, 12),
        )

        tk.Label(
            left,
            text="GRAFİKLER",
            bg=CARD,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        ).pack(
            anchor="w",
            padx=12,
            pady=(12, 7),
        )

        graph_list = tk.Listbox(
            left,
            bg=CARD_HOVER,
            fg=TEXT,
            selectbackground=ACCENT,
            selectforeground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=0,
            width=27,
            exportselection=False,
            font=(
                "DejaVu Sans",
                9,
            ),
        )

        graph_list.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=(0, 10),
        )

        # ====================================================
        # SAĞ PANEL
        # ====================================================

        right = self.create_card(
            body
        )

        right.grid(
            row=0,
            column=1,
            sticky="nsew",
        )

        right.grid_rowconfigure(
            1,
            weight=1,
        )

        right.grid_columnconfigure(
            0,
            weight=1,
        )

        graph_title = tk.StringVar(
            value=""
        )

        tk.Label(
            right,
            textvariable=graph_title,
            bg=CARD,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                11,
                "bold",
            ),
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=16,
            pady=(13, 8),
        )

        image_area = tk.Frame(
            right,
            bg="#0f172a",
        )

        image_area.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=12,
            pady=(0, 12),
        )

        graph_label = tk.Label(
            image_area,
            bg="#0f172a",
            fg=TEXT_SECONDARY,
            text="",
        )

        graph_label.pack(
            fill="both",
            expand=True,
        )

        # ====================================================
        # GRAFİK ADLARI
        # ====================================================

        friendly_names = {

            "movie_ram_timeline.png":
                "RAM Zaman Çizgisi",

            "movie_process_top_changes.png":
                "Proses RSS Değişimleri",

            "movie_quality_components.png":
                "Film Veri Kalitesi",

            "performance_memory.png":
                "Sistem Bellek Kullanımı",

            "performance_load.png":
                "Load Average",

            "process_video_change.png":
                "Proses RAM Değişimleri",

            "quality_components.png":
                "Veri Kalitesi",
        }

        for graph_path in graph_files:

            name = friendly_names.get(
                graph_path.name
            )

            if not name:

                name = (
                    graph_path.stem
                    .replace(
                        "_",
                        " ",
                    )
                    .title()
                )

            graph_list.insert(
                "end",
                name,
            )

        # ====================================================
        # RESPONSIVE IMAGE
        # ====================================================

        current_image = {
            "pil": None,
            "photo": None,
        }

        resize_job = {
            "id": None,
        }

        def render_image():

            pil_image = (
                current_image[
                    "pil"
                ]
            )

            if pil_image is None:
                return

            available_width = max(
                image_area.winfo_width()
                - 24,
                100,
            )

            available_height = max(
                image_area.winfo_height()
                - 24,
                100,
            )

            original_width = (
                pil_image.width
            )

            original_height = (
                pil_image.height
            )

            ratio = min(
                available_width
                / original_width,

                available_height
                / original_height,

                1.0,
            )

            new_width = max(
                1,
                int(
                    original_width
                    * ratio
                ),
            )

            new_height = max(
                1,
                int(
                    original_height
                    * ratio
                ),
            )

            try:

                resampling = (
                    Image.Resampling.LANCZOS
                )

            except AttributeError:

                resampling = (
                    Image.LANCZOS
                )

            resized = (
                pil_image.resize(
                    (
                        new_width,
                        new_height,
                    ),
                    resampling,
                )
            )

            photo = ImageTk.PhotoImage(
                resized
            )

            current_image[
                "photo"
            ] = photo

            graph_label.configure(
                image=photo,
                text="",
            )

        def schedule_resize(
            _event=None,
        ):

            if (
                resize_job[
                    "id"
                ]
                is not None
            ):

                try:

                    window.after_cancel(
                        resize_job[
                            "id"
                        ]
                    )

                except tk.TclError:
                    pass

            resize_job[
                "id"
            ] = window.after(
                80,
                render_image,
            )

        def show_graph(
            index,
        ):

            if (
                index < 0
                or index
                >= len(
                    graph_files
                )
            ):
                return

            graph_path = (
                graph_files[
                    index
                ]
            )

            try:

                image = Image.open(
                    graph_path
                )

                image.load()

                current_image[
                    "pil"
                ] = image.copy()

                image.close()

            except (
                OSError,
                ValueError,
            ) as error:

                graph_label.configure(
                    image="",
                    text=(
                        "Grafik açılamadı:\n"
                        f"{error}"
                    ),
                )

                return

            graph_title.set(
                graph_list.get(
                    index
                )
            )

            window.after(
                20,
                render_image,
            )

        def on_graph_select(
            _event=None,
        ):

            selection = (
                graph_list.curselection()
            )

            if not selection:
                return

            show_graph(
                selection[0]
            )

        image_area.bind(
            "<Configure>",
            schedule_resize,
        )

        graph_list.bind(
            "<<ListboxSelect>>",
            on_graph_select,
        )

        graph_list.selection_set(
            0
        )

        graph_list.activate(
            0
        )

        window.update_idletasks()

        show_graph(
            0
        )



    def update_test_summary(
        self,
    ):

        run_name = (
            self.selected_run.get()
        )

        if not run_name:

            self.clear_test_summary()
            return


        test_config = (
            self.get_run_test_config(
                run_name
            )
        )

        self.update_summary_labels(
            test_config.get(
                "test_type"
            )
            == "movie"
        )

        if (
            test_config.get(
                "test_type"
            )
            == "movie"
        ):

            self.update_movie_test_summary(
                run_name,
                test_config,
            )

            return

        run_dir = (
            DATA_RUNS_DIR
            / run_name
        )

        report_dir = (
            REPORT_RUNS_DIR
            / run_name
        )

        system_file = (
            run_dir
            / "system_scenarios.csv"
        )

        console_file = (
            run_dir
            / "test_console.log"
        )

        raw_log_file = (
            run_dir
            / "raw_serial.log"
        )

        summary_file = (
            report_dir
            / "performance_summary.csv"
        )

        quality_file = (
            report_dir
            / "quality_report.txt"
        )

        html_report = (
            report_dir
            / "smart_tv_performance_report.html"
        )

        # -------------------------------------------------
        # TEMEL VERİLER
        # -------------------------------------------------

        sample_count = 0
        timestamps = []

        if system_file.exists():

            try:

                with system_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                    newline="",
                ) as file:

                    reader = csv.DictReader(
                        file
                    )

                    for row in reader:

                        phase = (
                            row.get(
                                "phase",
                                "",
                            )
                            .strip()
                        )

                        if not phase:
                            continue

                        sample_count += 1

                        timestamp_text = (
                            row.get(
                                "timestamp",
                                "",
                            )
                            .strip()
                        )

                        if timestamp_text:

                            for date_format in (
                                "%Y-%m-%d_%H:%M:%S",
                                "%Y-%m-%d %H:%M:%S",
                            ):

                                try:

                                    parsed = (
                                        datetime.strptime(
                                            timestamp_text,
                                            date_format,
                                        )
                                    )

                                    timestamps.append(
                                        parsed
                                    )

                                    break

                                except ValueError:
                                    continue

            except OSError:
                pass

        # -------------------------------------------------
        # TEST SÜRESİ
        # -------------------------------------------------

        if len(timestamps) >= 2:

            seconds = int(
                (
                    timestamps[-1]
                    - timestamps[0]
                ).total_seconds()
            )

            minutes, seconds = divmod(
                max(
                    seconds,
                    0,
                ),
                60,
            )

            if minutes:

                duration_text = (
                    f"{minutes} dk {seconds} sn"
                )

            else:

                duration_text = (
                    f"{seconds} sn"
                )

        else:

            duration_text = "—"

        self.summary_duration.set(
            duration_text
        )

        self.summary_samples.set(
            f"{sample_count} / "
            f"{TOTAL_EXPECTED_SAMPLES}"
        )

        # -------------------------------------------------
        # PERFORMANCE SUMMARY
        # -------------------------------------------------

        phase_ram = {}
        home_ram = None
        video_ram = None

        if summary_file.exists():

            try:

                with summary_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                    newline="",
                ) as file:

                    reader = csv.DictReader(
                        file
                    )

                    for row in reader:

                        phase = (
                            row.get("phase")
                            or next(
                                iter(
                                    row.values()
                                ),
                                "",
                            )
                        )

                        try:

                            ram = float(
                                row[
                                    "average_ram_mb"
                                ]
                            )

                        except (
                            KeyError,
                            ValueError,
                            TypeError,
                        ):
                            continue

                        phase_ram[
                            phase
                        ] = ram

                        if phase == "home_screen":
                            home_ram = ram

                        elif phase == "video_playback":
                            video_ram = ram

            except OSError:
                pass

        if phase_ram:

            peak_phase = max(
                phase_ram,
                key=phase_ram.get,
            )

            peak_ram = (
                phase_ram[
                    peak_phase
                ]
            )

            peak_phase_text = (
                PHASE_LABELS.get(
                    peak_phase,
                    peak_phase,
                )
            )

            self.summary_peak_ram.set(
                f"{peak_phase_text} · "
                f"{peak_ram:.0f} MB"
            )

        else:

            self.summary_peak_ram.set(
                "—"
            )

        if (
            home_ram is not None
            and video_ram is not None
        ):

            difference = (
                video_ram
                - home_ram
            )

            self.summary_video_change.set(
                f"{difference:+.0f} MB"
            )

        else:

            self.summary_video_change.set(
                "—"
            )

        # -------------------------------------------------
        # KALİTE
        # -------------------------------------------------

        quality_text = ""

        if quality_file.exists():

            try:

                quality_text = (
                    quality_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                pass

        score = None
        grade = None

        score_match = re.search(
            r"(\d+(?:\.\d+)?)\s*/\s*100",
            quality_text,
        )

        if score_match:

            score = float(
                score_match.group(1)
            )

        grade_match = re.search(
            r"(?:grade|not|derece)"
            r"\s*[:=]\s*([A-D])",
            quality_text,
            re.IGNORECASE,
        )

        if grade_match:

            grade = (
                grade_match
                .group(1)
                .upper()
            )

        elif score is not None:

            if score >= 90:
                grade = "A"

            elif score >= 75:
                grade = "B"

            elif score >= 60:
                grade = "C"

            else:
                grade = "D"

        if (
            grade is not None
            and score is not None
        ):

            self.summary_quality.set(
                f"{grade} · "
                f"{score:.0f}/100"
            )

        elif grade is not None:

            self.summary_quality.set(
                grade
            )

        else:

            self.summary_quality.set(
                "—"
            )

        # -------------------------------------------------
        # LOG / TEST SONUCU
        # -------------------------------------------------

        console_text = ""
        raw_text = ""

        if console_file.exists():

            try:

                console_text = (
                    console_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                pass

        if raw_log_file.exists():

            try:

                raw_text = (
                    raw_log_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                pass

        combined_lower = (
            console_text
            + "\n"
            + raw_text
        ).lower()

        cancelled = any(
            phrase in combined_lower
            for phrase in (
                "gui üzerinden durduruldu",
                "ctrl+c ile durduruldu",
                "kullanıcı tarafından iptal edildi",
                "test iptal edildi",
            )
        )

        fatal_error = any(
            phrase in combined_lower
            for phrase in (
                "traceback (most recent call last)",
                "runtimeerror:",
                "test hata ile sonlandı",
            )
        )

        warning_found = any(
            phrase in combined_lower
            for phrase in (
                "core dumped",
                "coredump occurred",
                "aborted",
            )
        )

        # -------------------------------------------------
        # HEADER DURUMU
        # -------------------------------------------------

        if cancelled:

            status_text = "İPTAL EDİLDİ"
            status_bg = "#3b2f16"
            status_fg = "#fde68a"

            health_text = (
                "Kullanıcı tarafından durduruldu"
            )

        elif fatal_error:

            status_text = "HATA"
            status_bg = "#451a1a"
            status_fg = "#fca5a5"

            health_text = (
                "Loglarda hata tespit edildi"
            )

        elif (
            sample_count
            >= TOTAL_EXPECTED_SAMPLES
            and html_report.exists()
        ):

            status_text = "BAŞARILI"
            status_bg = "#153524"
            status_fg = "#86efac"

            if warning_found:

                health_text = (
                    "Test tamamlandı · uyarı var"
                )

            else:

                health_text = (
                    "Uyarı bulunmadı"
                )

        elif (
            sample_count
            >= TOTAL_EXPECTED_SAMPLES
        ):

            status_text = "TAMAMLANDI"
            status_bg = "#1e3a5f"
            status_fg = "#93c5fd"

            health_text = (
                "Ölçümler tamam · rapor yok"
            )

        elif sample_count > 0:

            status_text = "EKSİK"
            status_bg = "#3b2f16"
            status_fg = "#fde68a"

            health_text = (
                f"{TOTAL_EXPECTED_SAMPLES - sample_count} "
                "ölçüm eksik"
            )

        else:

            status_text = "VERİ YOK"
            status_bg = "#273244"
            status_fg = TEXT_SECONDARY

            health_text = (
                "Ölçüm verisi bulunamadı"
            )

        self.summary_status_badge.configure(
            text=f"  {status_text}  ",
            bg=status_bg,
            fg=status_fg,
        )

        self.summary_health.set(
            health_text
        )


    def clear_test_summary(
        self,
    ):

        if not hasattr(
            self,
            "summary_duration",
        ):
            return

        self.summary_duration.set("—")
        self.summary_samples.set("—")
        self.summary_peak_ram.set("—")
        self.summary_video_change.set("—")
        self.summary_quality.set("—")
        self.summary_health.set("—")

        self.summary_status_badge.configure(
            text="  VERİ YOK  ",
            bg="#273244",
            fg=TEXT_SECONDARY,
        )

    def clear_kpis(self):

        self.kpi_home_ram.set("—")
        self.kpi_video_ram.set("—")
        self.kpi_video_change.set("—")
        self.kpi_quality.set("—")

        self.clear_test_summary()
        self.clear_warning_center()

    def get_comparable_runs(self):

        runs = []

        if not DATA_RUNS_DIR.exists():
            return runs

        for run_dir in DATA_RUNS_DIR.iterdir():

            if not run_dir.is_dir():
                continue

            system_file = (
                run_dir
                / "system_scenarios.csv"
            )

            if not system_file.exists():
                continue

            test_config = (
                self.get_run_test_config(
                    run_dir.name
                )
            )

            # Mevcut regression karşılaştırması
            # standart test fazlarına göre çalışıyor.
            # Film testleri ayrı karşılaştırma
            # sistemi eklenene kadar burada
            # gösterilmez.
            if (
                test_config.get(
                    "test_type"
                )
                == "movie"
            ):
                continue

            runs.append(
                run_dir.name
            )

        return sorted(
            runs,
            key=lambda name: (
                DATA_RUNS_DIR
                / name
            ).stat().st_mtime,
            reverse=True,
        )


    def refresh_runs(self):

        runs = self.get_runs()

        self.run_combo[
            "values"
        ] = runs

        if runs:

            current = (
                self.selected_run.get()
            )

            if current not in runs:

                self.selected_run.set(
                    runs[0]
                )

            self.status_label.configure(
                text=f"{len(runs)} test koşusu"
            )

        else:

            self.selected_run.set("")

            self.status_label.configure(
                text="Test bulunamadı"
            )
           
        self.update_kpis()
        self.load_graph_preview()
        self.update_warning_center()
        self.update_auto_findings()


    def on_run_selected(
        self,
        event=None,
    ):

        self.update_kpis()
        self.load_graph_preview()
        self.update_warning_center()
        self.update_auto_findings()

    def load_history_trend_data(
        self,
        limit=10,
    ):

        runs = []

        if not DATA_RUNS_DIR.exists():
            return runs

        for run_dir in DATA_RUNS_DIR.iterdir():

            if not run_dir.is_dir():
                continue

            run_name = run_dir.name

            # Film testleri standart trend
            # metriklerine dahil edilmez.
            test_config = (
                self.get_run_test_config(
                    run_name
                )
            )

            if (
                test_config.get(
                    "test_type"
                )
                == "movie"
            ):
                continue


            summary_file = (
                REPORT_RUNS_DIR
                / run_name
                / "performance_summary.csv"
            )

            system_file = (
                run_dir
                / "system_scenarios.csv"
            )

            if not summary_file.exists():
                continue

            # ---------------------------------------------
            # TESTİN GERÇEK ZAMANINI BUL
            # ---------------------------------------------

            sort_time = (
                summary_file.stat().st_mtime
            )

            if system_file.exists():

                try:

                    with system_file.open(
                        "r",
                        encoding="utf-8",
                        errors="ignore",
                        newline="",
                    ) as file:

                        reader = csv.DictReader(
                            file
                        )

                        first_row = next(
                            reader,
                            None,
                        )

                        if first_row:

                            timestamp_text = (
                                first_row.get(
                                    "timestamp",
                                    "",
                                ).strip()
                            )

                            for date_format in (
                                "%Y-%m-%d_%H:%M:%S",
                                "%Y-%m-%d %H:%M:%S",
                            ):

                                try:

                                    parsed = (
                                        datetime.strptime(
                                            timestamp_text,
                                            date_format,
                                        )
                                    )

                                    sort_time = (
                                        parsed.timestamp()
                                    )

                                    break

                                except ValueError:
                                    continue

                except OSError:
                    pass

            # ---------------------------------------------
            # PERFORMANCE SUMMARY
            # ---------------------------------------------

            metrics = {
                "home_ram": None,
                "video_ram": None,
                "after_ram": None,
                "video_load": None,
            }

            try:

                with summary_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                    newline="",
                ) as file:

                    reader = csv.DictReader(
                        file
                    )

                    for row in reader:

                        phase = (
                            row.get("phase")
                            or next(
                                iter(
                                    row.values()
                                ),
                                "",
                            )
                        )

                        try:

                            ram = float(
                                row[
                                    "average_ram_mb"
                                ]
                            )

                        except (
                            KeyError,
                            ValueError,
                            TypeError,
                        ):
                            ram = None

                        if phase == "home_screen":

                            metrics[
                                "home_ram"
                            ] = ram

                        elif phase == "video_playback":

                            metrics[
                                "video_ram"
                            ] = ram

                            for key in (
                                "average_load_1m",
                                "avg_load_1m",
                                "average_load",
                                "load_1m",
                            ):

                                value = row.get(
                                    key
                                )

                                if value in (
                                    None,
                                    "",
                                ):
                                    continue

                                try:

                                    metrics[
                                        "video_load"
                                    ] = float(
                                        value
                                    )
                                    break

                                except (
                                    ValueError,
                                    TypeError,
                                ):
                                    continue

                        elif phase == "after_video":

                            metrics[
                                "after_ram"
                            ] = ram

            except OSError:
                continue

            # En az bir temel RAM metriği olmalı.
            if not any(
                metrics[key] is not None
                for key in (
                    "home_ram",
                    "video_ram",
                    "after_ram",
                )
            ):
                continue

            runs.append(
                {
                    "name": run_name,
                    "sort_time": sort_time,
                    **metrics,
                }
            )

        # Önce kronolojik sıraya koy.
        runs.sort(
            key=lambda item: (
                item["sort_time"]
            )
        )

        # Sadece son N testi kullan.
        return runs[
            -limit:
        ]


    def calculate_history_trend(
        self,
        values,
    ):

        # None olan testleri analiz dışında bırak.
        points = [
            (
                index,
                value,
            )
            for index, value in enumerate(
                values
            )
            if value is not None
        ]

        if len(points) < 2:
            return None

        x_values = [
            point[0]
            for point in points
        ]

        y_values = [
            point[1]
            for point in points
        ]

        x_mean = (
            sum(x_values)
            / len(x_values)
        )

        y_mean = (
            sum(y_values)
            / len(y_values)
        )

        denominator = sum(
            (
                x - x_mean
            ) ** 2
            for x in x_values
        )

        if denominator == 0:
            return 0.0

        slope = (
            sum(
                (
                    x - x_mean
                )
                * (
                    y - y_mean
                )
                for x, y in points
            )
            / denominator
        )

        span = (
            max(x_values)
            - min(x_values)
        )

        if (
            span == 0
            or y_mean == 0
        ):
            return 0.0

        # Trend çizgisinin seçilen test aralığında
        # yaklaşık yüzdesel değişimi.
        return (
            slope
            * span
            / abs(y_mean)
            * 100
        )


    def get_history_trend_status(
        self,
        percent,
    ):

        if percent is None:

            return (
                "—",
                "Yetersiz veri",
                TEXT_SECONDARY,
            )

        if percent < -5:

            return (
                "↓",
                "Düşüş eğilimi",
                "#86efac",
            )

        if percent <= 5:

            return (
                "→",
                "Stabil",
                "#86efac",
            )

        if percent <= 10:

            return (
                "↗",
                "Hafif artış",
                "#fde68a",
            )

        return (
            "↑",
            "Belirgin artış",
            "#fca5a5",
        )


    def open_history_trends(
        self,
    ):

        window = tk.Toplevel(
            self.root
        )

        window.title(
            "Performans Trend Analizi"
        )

        window.geometry(
            "1050x780"
        )

        window.minsize(
            820,
            650,
        )

        # Trend penceresi normal şekilde
        # büyütülüp küçültülebilir.
        window.resizable(
            True,
            True,
        )

        window.configure(
            bg=BG
        )

        # ---------------------------------------------
        # HEADER
        # ---------------------------------------------

        header = tk.Frame(
            window,
            bg=SIDEBAR,
        )

        header.pack(
            fill="x"
        )

        header_left = tk.Frame(
            header,
            bg=SIDEBAR,
        )

        header_left.pack(
            side="left",
            padx=26,
            pady=18,
        )

        tk.Label(
            header_left,
            text="Performans Trend Analizi",
            bg=SIDEBAR,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                17,
                "bold",
            ),
        ).pack(
            anchor="w"
        )

        tk.Label(
            header_left,
            text=(
                "Test koşuları arasındaki kaynak "
                "kullanım eğilimlerini incele."
            ),
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            anchor="w",
            pady=(4, 0),
        )

        controls = tk.Frame(
            header,
            bg=SIDEBAR,
        )

        controls.pack(
            side="right",
            padx=26,
            pady=18,
        )

        tk.Label(
            controls,
            text="Göster:",
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
                "bold",
            ),
        ).pack(
            side="left",
            padx=(0, 8),
        )

        limit_var = tk.StringVar(
            value="10"
        )

        limit_combo = ttk.Combobox(
            controls,
            textvariable=limit_var,
            values=(
                "2",
                "5",
                "10",
                "20",
            ),
            state="readonly",
            width=5,
            style="Modern.TCombobox",
        )

        limit_combo.pack(
            side="left"
        )

        # ---------------------------------------------
        # TAM EKRAN
        # ---------------------------------------------

        fullscreen_state = {
            "active": False,
        }

        normal_geometry = {
            "value": "1050x780",
        }

        def exit_trend_fullscreen(
            event=None,
        ):

            if not fullscreen_state[
                "active"
            ]:
                return

            try:

                window.attributes(
                    "-fullscreen",
                    False,
                )

            except tk.TclError:
                pass

            fullscreen_state[
                "active"
            ] = False

            try:

                window.geometry(
                    normal_geometry[
                        "value"
                    ]
                )

            except tk.TclError:
                pass

            fullscreen_button.configure(
                text="Tam Ekran"
            )

        def toggle_trend_fullscreen():

            if fullscreen_state[
                "active"
            ]:

                exit_trend_fullscreen()
                return

            normal_geometry[
                "value"
            ] = window.geometry()

            try:

                window.attributes(
                    "-fullscreen",
                    True,
                )

            except tk.TclError:

                screen_width = (
                    window.winfo_screenwidth()
                )

                screen_height = (
                    window.winfo_screenheight()
                )

                window.geometry(
                    f"{screen_width}x"
                    f"{screen_height}+0+0"
                )

            fullscreen_state[
                "active"
            ] = True

            fullscreen_button.configure(
                text="Tam Ekrandan Çık"
            )

        fullscreen_button = (
            self.create_button(
                controls,
                text="Tam Ekran",
                command=(
                    toggle_trend_fullscreen
                ),
                width=14,
            )
        )

        fullscreen_button.pack(
            side="left",
            padx=(12, 0),
        )

        window.bind(
            "<Escape>",
            exit_trend_fullscreen,
        )

        # ---------------------------------------------
        # ANA İÇERİK
        # ---------------------------------------------

        body = tk.Frame(
            window,
            bg=BG,
        )

        body.pack(
            fill="both",
            expand=True,
            padx=26,
            pady=20,
        )

        summary_frame = tk.Frame(
            body,
            bg=BG,
        )

        summary_frame.pack(
            fill="x",
            pady=(0, 14),
        )

        metric_defs = (
            (
                "Ana Ekran RAM",
                "home_ram",
            ),
            (
                "Video RAM",
                "video_ram",
            ),
            (
                "Video Sonrası RAM",
                "after_ram",
            ),
            (
                "Video Load Average",
                "video_load",
            ),
        )

        trend_value_labels = {}
        trend_subtitle_labels = {}

        for column, (
            title,
            key,
        ) in enumerate(
            metric_defs
        ):

            card = self.create_card(
                summary_frame
            )

            card.grid(
                row=0,
                column=column,
                sticky="nsew",
                padx=(
                    0 if column == 0 else 6,
                    0 if column == 3 else 6,
                ),
            )

            tk.Label(
                card,
                text=title.upper(),
                bg=CARD,
                fg=TEXT_MUTED,
                font=(
                    "DejaVu Sans",
                    7,
                    "bold",
                ),
            ).pack(
                anchor="w",
                padx=14,
                pady=(12, 4),
            )

            value_label = tk.Label(
                card,
                text="—",
                bg=CARD,
                fg=TEXT,
                font=(
                    "DejaVu Sans",
                    14,
                    "bold",
                ),
            )

            value_label.pack(
                anchor="w",
                padx=14,
            )

            trend_value_labels[
                key
            ] = value_label

            subtitle_label = tk.Label(
                card,
                text="Genel doğrusal eğilim",
                bg=CARD,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    7,
                ),
                justify="left",
                anchor="w",
            )

            subtitle_label.pack(
                anchor="w",
                padx=14,
                pady=(3, 12),
            )

            trend_subtitle_labels[
                key
            ] = subtitle_label

            summary_frame.columnconfigure(
                column,
                weight=1,
                uniform="trend",
            )

        # ---------------------------------------------
        # OTOMATİK YORUM
        # ---------------------------------------------

        insight_card = self.create_card(
            body
        )

        insight_card.pack(
            fill="x",
            pady=(0, 14),
        )

        insight_title = tk.Label(
            insight_card,
            text="Otomatik Değerlendirme",
            bg=CARD,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                10,
                "bold",
            ),
        )

        insight_title.pack(
            anchor="w",
            padx=16,
            pady=(13, 3),
        )

        insight_label = tk.Label(
            insight_card,
            text="Trend verileri yükleniyor...",
            bg=CARD,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
            justify="left",
            anchor="w",
            wraplength=900,
        )

        insight_label.pack(
            fill="x",
            padx=16,
            pady=(0, 13),
        )

        # ---------------------------------------------
        # GRAFİK RENK AÇIKLAMASI
        # ---------------------------------------------

        legend_card = self.create_card(
            body
        )

        legend_card.pack(
            fill="x",
            pady=(0, 14),
        )

        legend_header = tk.Label(
            legend_card,
            text="Grafik Renkleri",
            bg=CARD,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                9,
                "bold",
            ),
        )

        legend_header.pack(
            anchor="w",
            padx=16,
            pady=(10, 6),
        )

        legend_items = tk.Frame(
            legend_card,
            bg=CARD,
        )

        legend_items.pack(
            fill="x",
            padx=16,
            pady=(0, 11),
        )

        legend_definitions = (
            (
                "#60a5fa",
                "Mavi — Ana Ekran RAM",
            ),
            (
                "#a78bfa",
                "Mor — Video RAM",
            ),
            (
                "#34d399",
                "Yeşil — Video Sonrası RAM",
            ),
            (
                "#f59e0b",
                "Turuncu — Video Load Average",
            ),
        )

        for color, description in (
            legend_definitions
        ):

            item = tk.Frame(
                legend_items,
                bg=CARD,
            )

            item.pack(
                side="left",
                padx=(0, 22),
            )

            tk.Label(
                item,
                text="●",
                bg=CARD,
                fg=color,
                font=(
                    "DejaVu Sans",
                    12,
                    "bold",
                ),
            ).pack(
                side="left",
                padx=(0, 5),
            )

            tk.Label(
                item,
                text=description,
                bg=CARD,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    8,
                    "bold",
                ),
            ).pack(
                side="left"
            )

        # ---------------------------------------------
        # GRAFİK SEKMELERİ
        # ---------------------------------------------

        notebook = ttk.Notebook(
            body
        )

        notebook.pack(
            fill="both",
            expand=True,
        )

        ram_tab = tk.Frame(
            notebook,
            bg=CARD,
        )

        load_tab = tk.Frame(
            notebook,
            bg=CARD,
        )

        notebook.add(
            ram_tab,
            text="RAM Trendleri",
        )

        notebook.add(
            load_tab,
            text="Load Average",
        )

        canvas_state = {
            "ram": None,
            "load": None,
        }

        # ---------------------------------------------
        # RENDER
        # ---------------------------------------------

        def render_trends(
            event=None,
        ):

            try:

                limit = int(
                    limit_var.get()
                )

            except ValueError:

                limit = 10

            # -----------------------------------------
            # TEST VERİLERİNİ YÜKLE
            # -----------------------------------------

            runs = (
                self.load_history_trend_data(
                    limit
                )
            )

            if limit == 2:

                insight_title.configure(
                    text="Son 2 Test Değerlendirmesi"
                )

            else:

                insight_title.configure(
                    text="Otomatik Değerlendirme"
                )

                for label in (
                    trend_subtitle_labels.values()
                ):

                    label.configure(
                        text=(
                            "Genel doğrusal eğilim"
                        )
                    )

            if len(runs) < 2:

                for label in (
                    trend_value_labels.values()
                ):

                    label.configure(
                        text="—",
                        fg=TEXT_SECONDARY,
                    )

                for label in (
                    trend_subtitle_labels.values()
                ):

                    label.configure(
                        text="Yetersiz veri"
                    )

                insight_label.configure(
                    text=(
                        "Karşılaştırma için en az "
                        "iki tamamlanmış standart "
                        "performans testi gerekiyor."
                    ),
                    fg=TEXT_SECONDARY,
                )

                return

            names = [
                item["name"]
                for item in runs
            ]

            short_names = [
                (
                    name
                    if len(name) <= 18
                    else "…" + name[-17:]
                )
                for name in names
            ]

            trends = {}

            for title, key in metric_defs:

                values = [
                    item[key]
                    for item in runs
                ]

                # -------------------------------------
                # SON İKİ TEST ARASINDA DOĞRUDAN FARK
                # -------------------------------------

                if limit == 2:

                    value_a = (
                        values[0]
                        if len(values) > 0
                        else None
                    )

                    value_b = (
                        values[1]
                        if len(values) > 1
                        else None
                    )

                    if (
                        value_a is None
                        or value_b is None
                    ):

                        percent = None
                        delta = None

                    else:

                        delta = (
                            value_b
                            - value_a
                        )

                        if value_a == 0:

                            percent = None

                        else:

                            percent = (
                                delta
                                / abs(value_a)
                                * 100
                            )

                    trends[
                        key
                    ] = percent

                    symbol, status, color = (
                        self.get_history_trend_status(
                            percent
                        )
                    )

                    if key == "video_load":

                        a_text = (
                            "—"
                            if value_a is None
                            else f"{value_a:.2f}"
                        )

                        b_text = (
                            "—"
                            if value_b is None
                            else f"{value_b:.2f}"
                        )

                        delta_text = (
                            "—"
                            if delta is None
                            else f"{delta:+.2f}"
                        )

                    else:

                        a_text = (
                            "—"
                            if value_a is None
                            else f"{value_a:.1f} MB"
                        )

                        b_text = (
                            "—"
                            if value_b is None
                            else f"{value_b:.1f} MB"
                        )

                        delta_text = (
                            "—"
                            if delta is None
                            else f"{delta:+.1f} MB"
                        )

                    if delta is None:

                        display = "—"

                    elif percent is None:

                        display = (
                            f"{symbol} "
                            f"{delta_text}"
                        )

                    else:

                        display = (
                            f"{symbol} "
                            f"{delta_text} "
                            f"({percent:+.1f}%)"
                        )

                    trend_value_labels[
                        key
                    ].configure(
                        text=display,
                        fg=color,
                    )

                    trend_subtitle_labels[
                        key
                    ].configure(
                        text=(
                            f"Önceki: {a_text}\n"
                            f"Son: {b_text} • "
                            f"{status}"
                        )
                    )

                    continue

                # -------------------------------------
                # 5 / 10 / 20 TARİHSEL TREND
                # -------------------------------------

                percent = (
                    self.calculate_history_trend(
                        values
                    )
                )

                trends[
                    key
                ] = percent

                symbol, status, color = (
                    self.get_history_trend_status(
                        percent
                    )
                )

                if percent is None:

                    display = "—"

                else:

                    display = (
                        f"{symbol} "
                        f"{percent:+.1f}%"
                    )

                trend_value_labels[
                    key
                ].configure(
                    text=display,
                    fg=color,
                )

                trend_subtitle_labels[
                    key
                ].configure(
                    text="Genel doğrusal eğilim"
                )

            # -----------------------------------------
            # OTOMATİK DEĞERLENDİRME
            # -----------------------------------------

            named_trends = [
                (
                    title,
                    key,
                    trends.get(key),
                )
                for title, key in metric_defs
                if trends.get(key) is not None
            ]

            # -----------------------------------------
            # SON 2 TEST KARŞILAŞTIRMA YORUMU
            # -----------------------------------------

            if limit == 2:

                if not named_trends:

                    insight_label.configure(
                        text=(
                            "Seçilen iki test arasında "
                            "karşılaştırılabilir ortak "
                            "metrik bulunamadı."
                        ),
                        fg=TEXT_SECONDARY,
                    )

                else:

                    strongest = max(
                        named_trends,
                        key=lambda item: abs(
                            item[2]
                        ),
                    )

                    title = strongest[0]
                    percent = strongest[2]

                    if abs(percent) > 10:

                        direction = (
                            "artış"
                            if percent > 0
                            else "azalış"
                        )

                        insight_label.configure(
                            text=(
                                f"{names[0]} → "
                                f"{names[1]} "
                                f"son iki test karşılaştırmasında "
                                f"{title} metriğinde "
                                f"{abs(percent):.1f}% "
                                f"belirgin {direction} "
                                "görülüyor. Bu fark tek "
                                "başına performans hatası "
                                "veya memory leak kanıtı "
                                "değildir."
                            ),
                            fg=(
                                "#fca5a5"
                                if percent > 0
                                else "#86efac"
                            ),
                        )

                    elif abs(percent) > 5:

                        direction = (
                            "artış"
                            if percent > 0
                            else "azalış"
                        )

                        insight_label.configure(
                            text=(
                                f"{names[0]} → "
                                f"{names[1]} "
                                f"son iki test karşılaştırmasında "
                                f"{title} metriğinde "
                                f"{abs(percent):.1f}% "
                                f"{direction} görülüyor. "
                                "Farkın tekrar testleriyle "
                                "doğrulanması yararlı olur."
                            ),
                            fg="#fde68a",
                        )

                    else:

                        insight_label.configure(
                            text=(
                                f"✓ {names[0]} "
                                f"→ {names[1]} "
                                "son iki test karşılaştırmasında temel "
                                "kaynak metriklerinde %5'i "
                                "aşan belirgin bir fark "
                                "görülmedi."
                            ),
                            fg="#86efac",
                        )

            # -----------------------------------------
            # TARİHSEL TREND YORUMU
            # -----------------------------------------

            else:

                strong_rises = [
                    (
                        title,
                        percent,
                    )
                    for title, key, percent
                    in named_trends
                    if percent > 10
                ]

                mild_rises = [
                    (
                        title,
                        percent,
                    )
                    for title, key, percent
                    in named_trends
                    if 5 < percent <= 10
                ]

                if strong_rises:

                    strongest = max(
                        strong_rises,
                        key=lambda item: item[1],
                    )

                    insight_label.configure(
                        text=(
                            f"⚠ {strongest[0]} metriğinde "
                            f"{strongest[1]:+.1f}% düzeyinde "
                            "belirgin yükseliş eğilimi "
                            "görülüyor. Bu sonuç tek başına "
                            "performans hatası veya memory "
                            "leak teşhisi değildir."
                        ),
                        fg="#fca5a5",
                    )

                elif mild_rises:

                    strongest = max(
                        mild_rises,
                        key=lambda item: item[1],
                    )

                    insight_label.configure(
                        text=(
                            f"⚠ {strongest[0]} metriğinde "
                            f"{strongest[1]:+.1f}% hafif "
                            "yükseliş eğilimi görülüyor. "
                            "Sonraki testlerde takip "
                            "edilmesi yararlı olabilir."
                        ),
                        fg="#fde68a",
                    )

                else:

                    insight_label.configure(
                        text=(
                            f"✓ Son {len(runs)} testte "
                            "belirgin bir kaynak kullanım "
                            "artışı eğilimi görülmedi."
                        ),
                        fg="#86efac",
                    )

            # -----------------------------------------
            # ESKİ GRAFİKLERİ TEMİZLE
            # -----------------------------------------

            for key in (
                "ram",
                "load",
            ):

                canvas = (
                    canvas_state[key]
                )

                if canvas is not None:

                    widget = (
                        canvas
                        .get_tk_widget()
                    )

                    widget.destroy()

                    canvas_state[
                        key
                    ] = None

            # -----------------------------------------
            # RAM GRAFİĞİ
            # -----------------------------------------

            ram_figure = Figure(
                figsize=(9, 4.2),
                dpi=100,
                facecolor=CARD,
            )

            ram_axis = (
                ram_figure.add_subplot(111)
            )

            ram_axis.set_facecolor(
                CARD
            )

            x_values = list(
                range(
                    len(runs)
                )
            )

            ram_series = (
                (
                    "Ana Ekran",
                    "home_ram",
                    "#60a5fa",
                ),
                (
                    "Video",
                    "video_ram",
                    "#a78bfa",
                ),
                (
                    "Video Sonrası",
                    "after_ram",
                    "#34d399",
                ),
            )

            for label, key, color in (
                ram_series
            ):

                values = [
                    item[key]
                    for item in runs
                ]

                valid_x = [
                    x
                    for x, value
                    in zip(
                        x_values,
                        values,
                    )
                    if value is not None
                ]

                valid_y = [
                    value
                    for value in values
                    if value is not None
                ]

                if valid_y:

                    ram_axis.plot(
                        valid_x,
                        valid_y,
                        marker="o",
                        linewidth=2,
                        markersize=5,
                        label=label,
                        color=color,
                    )

            ram_axis.set_ylabel(
                "RAM (MB)",
                color="#cbd5e1",
            )

            ram_axis.set_xticks(
                x_values
            )

            ram_axis.set_xticklabels(
                short_names,
                rotation=32,
                ha="right",
                fontsize=7,
                color="#94a3b8",
            )

            ram_axis.tick_params(
                axis="y",
                colors="#94a3b8",
            )

            ram_axis.grid(
                True,
                alpha=0.15,
            )

            for spine in (
                ram_axis.spines.values()
            ):

                spine.set_color(
                    "#263244"
                )

            legend = ram_axis.legend(
                frameon=False,
                loc="best",
            )

            if legend:

                for label in (
                    legend.get_texts()
                ):
                    label.set_color(
                        "#cbd5e1"
                    )

            ram_figure.tight_layout()

            ram_canvas = (
                FigureCanvasTkAgg(
                    ram_figure,
                    master=ram_tab,
                )
            )

            ram_canvas.draw()

            ram_canvas.get_tk_widget().pack(
                fill="both",
                expand=True,
                padx=10,
                pady=10,
            )

            canvas_state[
                "ram"
            ] = ram_canvas

            # -----------------------------------------
            # LOAD GRAFİĞİ
            # -----------------------------------------

            load_figure = Figure(
                figsize=(9, 4.2),
                dpi=100,
                facecolor=CARD,
            )

            load_axis = (
                load_figure.add_subplot(111)
            )

            load_axis.set_facecolor(
                CARD
            )

            load_values = [
                item["video_load"]
                for item in runs
            ]

            valid_x = [
                x
                for x, value
                in zip(
                    x_values,
                    load_values,
                )
                if value is not None
            ]

            valid_y = [
                value
                for value in load_values
                if value is not None
            ]

            if valid_y:

                load_axis.plot(
                    valid_x,
                    valid_y,
                    marker="o",
                    linewidth=2,
                    markersize=5,
                    color="#f59e0b",
                )

            else:

                load_axis.text(
                    0.5,
                    0.5,
                    "Load Average verisi bulunamadı.",
                    transform=(
                        load_axis.transAxes
                    ),
                    ha="center",
                    va="center",
                    color="#94a3b8",
                )

            load_axis.set_ylabel(
                "Load Average (1m)",
                color="#cbd5e1",
            )

            load_axis.set_xticks(
                x_values
            )

            load_axis.set_xticklabels(
                short_names,
                rotation=32,
                ha="right",
                fontsize=7,
                color="#94a3b8",
            )

            load_axis.tick_params(
                axis="y",
                colors="#94a3b8",
            )

            load_axis.grid(
                True,
                alpha=0.15,
            )

            for spine in (
                load_axis.spines.values()
            ):

                spine.set_color(
                    "#263244"
                )

            load_figure.tight_layout()

            load_canvas = (
                FigureCanvasTkAgg(
                    load_figure,
                    master=load_tab,
                )
            )

            load_canvas.draw()

            load_canvas.get_tk_widget().pack(
                fill="both",
                expand=True,
                padx=10,
                pady=10,
            )

            canvas_state[
                "load"
            ] = load_canvas

        limit_combo.bind(
            "<<ComboboxSelected>>",
            render_trends,
        )

        render_trends()

        # Normal top-level pencere olarak bırakılır.
        # Böylece işletim sisteminin büyüt / küçült
        # kontrolleri kullanılabilir.
        window.lift()
        window.focus_force()


    def open_compare_window(self):

        window = tk.Toplevel(
            self.root
        )

        window.title(
            "Test Karşılaştırma"
        )

        window.geometry(
            "760x420"
        )

        window.resizable(
            False,
            False,
        )

        window.configure(
            bg=BG
        )

        # Başlık
        tk.Label(
            window,
            text="Test Karşılaştırma",
            bg=BG,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                20,
                "bold",
            ),
        ).pack(
            anchor="w",
            padx=30,
            pady=(28, 4),
        )

        tk.Label(
            window,
            text=(
                "İki performans testini seçerek "
                "RAM kullanım farklarını karşılaştır."
            ),
            bg=BG,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            anchor="w",
            padx=30,
            pady=(0, 22),
        )

        card = self.create_card(
            window
        )

        card.pack(
            fill="both",
            expand=True,
            padx=30,
            pady=(0, 30),
        )

        content = tk.Frame(
            card,
            bg=CARD,
        )

        content.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=25,
        )

        # Referans
        tk.Label(
            content,
            text="REFERANS TEST",
            bg=CARD,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        ).grid(
            row=0,
            column=0,
            sticky="w",
            pady=(0, 7),
        )

        baseline_combo = ttk.Combobox(
            content,
            textvariable=self.compare_baseline,
            state="readonly",
            style="Modern.TCombobox",
        )

        baseline_combo.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=(0, 10),
        )

        # Ok
        tk.Label(
            content,
            text="→",
            bg=CARD,
            fg="#a5b4fc",
            font=(
                "DejaVu Sans",
                18,
                "bold",
            ),
        ).grid(
            row=1,
            column=1,
            padx=15,
        )

        # Current
        tk.Label(
            content,
            text="KARŞILAŞTIRILAN TEST",
            bg=CARD,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        ).grid(
            row=0,
            column=2,
            sticky="w",
            pady=(0, 7),
        )

        current_combo = ttk.Combobox(
            content,
            textvariable=self.compare_current,
            state="readonly",
            style="Modern.TCombobox",
        )

        current_combo.grid(
            row=1,
            column=2,
            sticky="ew",
            padx=(10, 0),
        )

        # Sadece karşılaştırılabilir testler
        comparable_runs = (
            self.get_comparable_runs()
        )

        baseline_combo[
            "values"
        ] = comparable_runs

        current_combo[
            "values"
        ] = comparable_runs

        if comparable_runs:

            if (
                self.compare_baseline.get()
                not in comparable_runs
            ):
                self.compare_baseline.set(
                    comparable_runs[-1]
                )

            if (
                self.compare_current.get()
                not in comparable_runs
            ):
                self.compare_current.set(
                    comparable_runs[0]
                )

        # Açıklama
        info = tk.Frame(
            content,
            bg="#0f172a",
        )

        info.grid(
            row=2,
            column=0,
            columnspan=3,
            sticky="ew",
            pady=(24, 18),
        )

        tk.Label(
            info,
            text=(
                "Referans test eski/baz alınan testtir.  "
                "İkinci test bununla karşılaştırılır."
            ),
            bg="#0f172a",
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                8,
            ),
        ).pack(
            anchor="w",
            padx=14,
            pady=10,
        )

        self.create_button(
            content,
            text="KARŞILAŞTIR",
            command=self.compare_tests,
            accent=True,
        ).grid(
            row=3,
            column=0,
            columnspan=3,
            pady=(4, 0),
        )

        content.columnconfigure(
            0,
            weight=1,
        )

        content.columnconfigure(
            2,
            weight=1,
        )

        window.transient(
            self.root
        )

        window.lift()

    def compare_tests(self):

        baseline_name = (
            self.compare_baseline.get()
        )

        current_name = (
            self.compare_current.get()
        )

        if (
            not baseline_name
            or not current_name
        ):
            messagebox.showwarning(
                "Test seçilmedi",
                "Karşılaştırmak için iki test seç.",
            )
            return

        if baseline_name == current_name:

            messagebox.showwarning(
                "Aynı test",
                (
                    "İki farklı test "
                    "seçmen gerekiyor."
                ),
            )
            return

        baseline_file = (
            DATA_RUNS_DIR
            / baseline_name
            / "system_scenarios.csv"
        )

        current_file = (
            DATA_RUNS_DIR
            / current_name
            / "system_scenarios.csv"
        )

        if (
            not baseline_file.exists()
            or not current_file.exists()
        ):
            messagebox.showerror(
                "Veri bulunamadı",
                (
                    "Seçilen testlerden birinde "
                    "sistem performans verisi yok."
                ),
            )
            return

        comparison_name = (
            f"{baseline_name}"
            f"_vs_"
            f"{current_name}"
        )

        output_dir = (
            PROJECT_DIR
            / "reports"
            / "comparisons"
            / comparison_name
        )

        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        command = [
            sys.executable,
            str(TV_ANALYZER),
            "compare",

            "--baseline",
            str(baseline_file),

            "--current",
            str(current_file),

            "--output-dir",
            str(output_dir),

            "--baseline-name",
            baseline_name,

            "--current-name",
            current_name,
        ]

        try:

            result = subprocess.run(
                command,
                cwd=PROJECT_DIR,
                capture_output=True,
                text=True,
            )

            if result.returncode != 0:

                messagebox.showerror(
                    "Karşılaştırma başarısız",
                    (
                        result.stderr
                        or result.stdout
                        or "Bilinmeyen hata"
                    ),
                )
                return

            self.show_comparison_result(
                output_dir,
                baseline_name,
                current_name,
            )

        except Exception as error:

            messagebox.showerror(
                "Karşılaştırma hatası",
                str(error),
            )
    def load_regression_metrics(
        self,
        run_name,
    ):

        summary_file = (
            REPORT_RUNS_DIR
            / run_name
            / "performance_summary.csv"
        )

        metrics = {}

        if not summary_file.exists():
            return metrics

        try:

            with summary_file.open(
                "r",
                encoding="utf-8",
                errors="ignore",
                newline="",
            ) as file:

                reader = csv.DictReader(
                    file
                )

                for row in reader:

                    phase = (
                        row.get("phase")
                        or next(
                            iter(
                                row.values()
                            ),
                            "",
                        )
                    )

                    if not phase:
                        continue

                    try:

                        ram = float(
                            row[
                                "average_ram_mb"
                            ]
                        )

                    except (
                        KeyError,
                        ValueError,
                        TypeError,
                    ):
                        ram = None

                    load_value = None

                    for key in (
                        "average_load_1m",
                        "avg_load_1m",
                        "average_load",
                        "load_1m",
                    ):

                        value = row.get(
                            key
                        )

                        if value in (
                            None,
                            "",
                        ):
                            continue

                        try:

                            load_value = float(
                                value
                            )
                            break

                        except (
                            ValueError,
                            TypeError,
                        ):
                            continue

                    metrics[
                        phase
                    ] = {
                        "ram": ram,
                        "load": load_value,
                    }

        except OSError:
            pass

        return metrics


    def classify_regression_change(
        self,
        percent,
    ):

        if percent is None:

            return (
                "—",
                TEXT_SECONDARY,
                "Veri yok",
            )

        if percent < -5:

            return (
                "↓",
                "#86efac",
                "İyileşme",
            )

        if percent <= 5:

            return (
                "✓",
                "#86efac",
                "Normal",
            )

        if percent <= 10:

            return (
                "⚠",
                "#fde68a",
                "Dikkat",
            )

        return (
            "✕",
            "#fca5a5",
            "Belirgin artış",
        )


    def calculate_percent_change(
        self,
        baseline,
        current,
    ):

        if (
            baseline is None
            or current is None
            or baseline == 0
        ):
            return None

        return (
            (
                current
                - baseline
            )
            / abs(baseline)
            * 100
        )


    def save_regression_report(
        self,
        output_dir,
        baseline_name,
        current_name,
        baseline_metrics,
        current_metrics,
        rows,
        result_text,
        result_detail,
    ):

        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        csv_file = (
            output_dir
            / "regression_summary.csv"
        )

        txt_file = (
            output_dir
            / "regression_summary.txt"
        )

        # -------------------------------------------------
        # CSV RAPORU
        # -------------------------------------------------

        try:

            with csv_file.open(
                "w",
                encoding="utf-8",
                newline="",
            ) as file:

                writer = csv.writer(
                    file
                )

                writer.writerow(
                    [
                        "metric",
                        "baseline",
                        "current",
                        "unit",
                        "percent_change",
                        "status",
                    ]
                )

                for row in rows:

                    percent = (
                        row["percent"]
                    )

                    _, _, status = (
                        self.classify_regression_change(
                            percent
                        )
                    )

                    writer.writerow(
                        [
                            row["label"],
                            (
                                f"{row['baseline']:.2f}"
                                if row["baseline"]
                                is not None
                                else ""
                            ),
                            (
                                f"{row['current']:.2f}"
                                if row["current"]
                                is not None
                                else ""
                            ),
                            row["unit"],
                            (
                                f"{percent:.2f}"
                                if percent
                                is not None
                                else ""
                            ),
                            status,
                        ]
                    )

        except OSError as error:

            print(
                "Regression CSV raporu "
                f"kaydedilemedi: {error}"
            )

        # -------------------------------------------------
        # VİDEO SONRASI TOPARLANMA
        # -------------------------------------------------

        baseline_home = (
            baseline_metrics
            .get(
                "home_screen",
                {},
            )
            .get("ram")
        )

        baseline_after = (
            baseline_metrics
            .get(
                "after_video",
                {},
            )
            .get("ram")
        )

        current_home = (
            current_metrics
            .get(
                "home_screen",
                {},
            )
            .get("ram")
        )

        current_after = (
            current_metrics
            .get(
                "after_video",
                {},
            )
            .get("ram")
        )

        baseline_gap = None
        current_gap = None
        recovery_change = None

        if all(
            value is not None
            for value in (
                baseline_home,
                baseline_after,
                current_home,
                current_after,
            )
        ):

            baseline_gap = (
                baseline_after
                - baseline_home
            )

            current_gap = (
                current_after
                - current_home
            )

            recovery_change = (
                current_gap
                - baseline_gap
            )

        # -------------------------------------------------
        # EN BELİRGİN ARTIŞ
        # -------------------------------------------------

        valid_rows = [
            row
            for row in rows
            if (
                row["percent"] is not None
                and row["percent"] > 0
            )
        ]

        worst_row = None

        if valid_rows:

            worst_row = max(
                valid_rows,
                key=lambda row: (
                    row["percent"]
                ),
            )

        # -------------------------------------------------
        # METİN RAPORU
        # -------------------------------------------------

        report_lines = [
            "SMART TV PERFORMANCE ANALYZER",
            "REGRESSION ANALYSIS REPORT",
            "=" * 58,
            "",
            f"Reference test : {baseline_name}",
            f"Current test   : {current_name}",
            "",
            "OVERALL RESULT",
            "-" * 58,
            result_text,
            result_detail,
            "",
            "METRIC CHANGES",
            "-" * 58,
        ]

        for row in rows:

            baseline = (
                row["baseline"]
            )

            current = (
                row["current"]
            )

            percent = (
                row["percent"]
            )

            unit = (
                row["unit"]
            )

            _, _, status = (
                self.classify_regression_change(
                    percent
                )
            )

            if baseline is None:
                baseline_text = "N/A"

            elif unit == "MB":
                baseline_text = (
                    f"{baseline:.0f} MB"
                )

            else:
                baseline_text = (
                    f"{baseline:.2f}"
                )

            if current is None:
                current_text = "N/A"

            elif unit == "MB":
                current_text = (
                    f"{current:.0f} MB"
                )

            else:
                current_text = (
                    f"{current:.2f}"
                )

            percent_text = (
                f"{percent:+.1f}%"
                if percent is not None
                else "N/A"
            )

            report_lines.extend(
                [
                    (
                        f"{row['label']}: "
                        f"{baseline_text} -> "
                        f"{current_text}"
                    ),
                    (
                        f"  Change: "
                        f"{percent_text}"
                    ),
                    (
                        f"  Status: "
                        f"{status}"
                    ),
                    "",
                ]
            )

        report_lines.extend(
            [
                "VIDEO RECOVERY",
                "-" * 58,
            ]
        )

        if (
            baseline_gap is not None
            and current_gap is not None
            and recovery_change is not None
        ):

            report_lines.extend(
                [
                    (
                        "Reference after-video gap: "
                        f"{baseline_gap:+.0f} MB"
                    ),
                    (
                        "Current after-video gap:   "
                        f"{current_gap:+.0f} MB"
                    ),
                    (
                        "Gap difference:            "
                        f"{recovery_change:+.0f} MB"
                    ),
                ]
            )

        else:

            report_lines.append(
                "Insufficient data."
            )

        report_lines.extend(
            [
                "",
                "MOST SIGNIFICANT INCREASE",
                "-" * 58,
            ]
        )

        if worst_row is not None:

            report_lines.append(
                (
                    f"{worst_row['label']}: "
                    f"{worst_row['percent']:+.1f}%"
                )
            )

        else:

            report_lines.append(
                "No positive increase detected."
            )

        report_lines.extend(
            [
                "",
                "NOTE",
                "-" * 58,
                (
                    "This report compares resource usage "
                    "between two test runs."
                ),
                (
                    "An increase does not by itself prove "
                    "a memory leak or a performance defect."
                ),
                "",
            ]
        )

        try:

            txt_file.write_text(
                "\n".join(
                    report_lines
                ),
                encoding="utf-8",
            )

        except OSError as error:

            print(
                "Regression metin raporu "
                f"kaydedilemedi: {error}"
            )


    def save_regression_html_report(
        self,
        output_dir,
        baseline_name,
        current_name,
        baseline_metrics,
        current_metrics,
        rows,
        result_text,
        result_detail,
    ):

        html_file = (
            output_dir
            / "regression_report.html"
        )

        def escape(value):

            return (
                str(value)
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;")
            )

        # -------------------------------------------------
        # GENEL DURUM
        # -------------------------------------------------

        valid_changes = [
            row["percent"]
            for row in rows
            if row["percent"] is not None
        ]

        if any(
            value > 10
            for value in valid_changes
        ):

            overall_class = "bad"

        elif any(
            5 < value <= 10
            for value in valid_changes
        ):

            overall_class = "warning"

        else:

            overall_class = "good"

        # -------------------------------------------------
        # TABLO SATIRLARI
        # -------------------------------------------------

        table_rows = []

        for row in rows:

            baseline = row["baseline"]
            current = row["current"]
            percent = row["percent"]
            unit = row["unit"]

            _, _, status = (
                self.classify_regression_change(
                    percent
                )
            )

            if baseline is None:

                baseline_text = "—"

            elif unit == "MB":

                baseline_text = (
                    f"{baseline:.0f} MB"
                )

            else:

                baseline_text = (
                    f"{baseline:.2f}"
                )

            if current is None:

                current_text = "—"

            elif unit == "MB":

                current_text = (
                    f"{current:.0f} MB"
                )

            else:

                current_text = (
                    f"{current:.2f}"
                )

            percent_text = (
                f"{percent:+.1f}%"
                if percent is not None
                else "—"
            )

            if percent is None:

                status_class = "neutral"
                symbol = "—"

            elif percent < -5:

                status_class = "good"
                symbol = "↓"

            elif percent <= 5:

                status_class = "good"
                symbol = "✓"

            elif percent <= 10:

                status_class = "warning"
                symbol = "⚠"

            else:

                status_class = "bad"
                symbol = "✕"

            table_rows.append(
                f"""
                <tr>
                    <td class="metric">
                        {escape(row["label"])}
                    </td>
                    <td>
                        {escape(baseline_text)}
                    </td>
                    <td>
                        {escape(current_text)}
                    </td>
                    <td class="{status_class}">
                        {escape(percent_text)}
                    </td>
                    <td class="{status_class}">
                        {symbol} {escape(status)}
                    </td>
                </tr>
                """
            )

        # -------------------------------------------------
        # VIDEO SONRASI TOPARLANMA
        # -------------------------------------------------

        baseline_home = (
            baseline_metrics
            .get(
                "home_screen",
                {},
            )
            .get("ram")
        )

        baseline_after = (
            baseline_metrics
            .get(
                "after_video",
                {},
            )
            .get("ram")
        )

        current_home = (
            current_metrics
            .get(
                "home_screen",
                {},
            )
            .get("ram")
        )

        current_after = (
            current_metrics
            .get(
                "after_video",
                {},
            )
            .get("ram")
        )

        recovery_html = """
            <div class="empty">
                Toparlanma karşılaştırması için
                yeterli veri bulunamadı.
            </div>
        """

        if all(
            value is not None
            for value in (
                baseline_home,
                baseline_after,
                current_home,
                current_after,
            )
        ):

            baseline_gap = (
                baseline_after
                - baseline_home
            )

            current_gap = (
                current_after
                - current_home
            )

            gap_change = (
                current_gap
                - baseline_gap
            )

            gap_class = (
                "good"
                if gap_change <= 0
                else "warning"
            )

            recovery_html = f"""
                <div class="recovery-grid">

                    <div class="mini-card">
                        <span>Referans</span>
                        <strong>
                            {baseline_gap:+.0f} MB
                        </strong>
                        <small>
                            Video sonrası - Ana ekran
                        </small>
                    </div>

                    <div class="mini-card">
                        <span>Yeni Test</span>
                        <strong>
                            {current_gap:+.0f} MB
                        </strong>
                        <small>
                            Video sonrası - Ana ekran
                        </small>
                    </div>

                    <div class="mini-card">
                        <span>Fark</span>
                        <strong class="{gap_class}">
                            {gap_change:+.0f} MB
                        </strong>
                        <small>
                            İki test arasındaki değişim
                        </small>
                    </div>

                </div>
            """

        # -------------------------------------------------
        # EN BELİRGİN ARTIŞ
        # -------------------------------------------------

        positive_rows = [
            row
            for row in rows
            if (
                row["percent"] is not None
                and row["percent"] > 0
            )
        ]

        if positive_rows:

            worst = max(
                positive_rows,
                key=lambda item: (
                    item["percent"]
                ),
            )

            worst_text = (
                f"{escape(worst['label'])} "
                f"{worst['percent']:+.1f}%"
            )

        else:

            worst_text = (
                "Belirgin artış bulunmadı"
            )

        # -------------------------------------------------
        # GRAFİK
        # -------------------------------------------------

        graph_file = (
            output_dir
            / "comparison_average_ram.png"
        )

        if graph_file.exists():

            graph_html = """
                <section class="card">
                    <h2>RAM Karşılaştırma Grafiği</h2>

                    <div class="graph">
                        <img
                            src="comparison_average_ram.png"
                            alt="RAM karşılaştırma grafiği"
                        >
                    </div>
                </section>
            """

        else:

            graph_html = ""

        # -------------------------------------------------
        # HTML
        # -------------------------------------------------

        html_content = f"""<!DOCTYPE html>
<html lang="tr">
<head>

<meta charset="UTF-8">
<meta name="viewport"
      content="width=device-width, initial-scale=1.0">

<title>
    Smart TV Performance Comparison
</title>

<style>

    * {{
        box-sizing: border-box;
    }}

    body {{
        margin: 0;
        background: #0b1120;
        color: #f8fafc;
        font-family:
            Arial,
            Helvetica,
            sans-serif;
    }}

    .container {{
        max-width: 1100px;
        margin: 0 auto;
        padding: 42px 28px 60px;
    }}

    .header {{
        margin-bottom: 28px;
    }}

    .eyebrow {{
        color: #818cf8;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 1.4px;
        text-transform: uppercase;
        margin-bottom: 8px;
    }}

    h1 {{
        margin: 0 0 10px;
        font-size: 32px;
    }}

    h2 {{
        margin:
            0 0 20px;
        font-size: 18px;
    }}

    .tests {{
        color: #94a3b8;
        font-size: 14px;
    }}

    .arrow {{
        color: #6366f1;
        margin: 0 10px;
        font-weight: bold;
    }}

    .card {{
        background: #172033;
        border: 1px solid #263244;
        border-radius: 12px;
        padding: 24px;
        margin-bottom: 18px;
    }}

    .result {{
        display: flex;
        justify-content: space-between;
        gap: 25px;
        align-items: center;
    }}

    .result h2 {{
        margin-bottom: 6px;
    }}

    .result p {{
        color: #94a3b8;
        margin: 0;
        line-height: 1.5;
    }}

    .badge {{
        white-space: nowrap;
        border-radius: 8px;
        padding: 10px 14px;
        font-size: 12px;
        font-weight: 700;
    }}

    .good {{
        color: #86efac;
    }}

    .warning {{
        color: #fde68a;
    }}

    .bad {{
        color: #fca5a5;
    }}

    .neutral {{
        color: #94a3b8;
    }}

    .badge.good {{
        background: #153524;
    }}

    .badge.warning {{
        background: #3b2f16;
    }}

    .badge.bad {{
        background: #451a1a;
    }}

    table {{
        width: 100%;
        border-collapse: collapse;
    }}

    th {{
        color: #64748b;
        text-transform: uppercase;
        font-size: 11px;
        letter-spacing: .5px;
        text-align: left;
        padding: 10px 12px;
        border-bottom: 1px solid #263244;
    }}

    td {{
        padding: 15px 12px;
        border-bottom: 1px solid #263244;
        color: #cbd5e1;
        font-size: 14px;
    }}

    tr:last-child td {{
        border-bottom: none;
    }}

    .metric {{
        color: #f8fafc;
        font-weight: 700;
    }}

    .recovery-grid {{
        display: grid;
        grid-template-columns:
            repeat(3, 1fr);
        gap: 12px;
    }}

    .mini-card {{
        background: #1e293b;
        border: 1px solid #263244;
        padding: 18px;
        border-radius: 9px;
    }}

    .mini-card span {{
        display: block;
        color: #64748b;
        font-size: 11px;
        font-weight: bold;
        text-transform: uppercase;
        margin-bottom: 8px;
    }}

    .mini-card strong {{
        display: block;
        font-size: 22px;
        margin-bottom: 5px;
    }}

    .mini-card small {{
        color: #94a3b8;
    }}

    .highlight {{
        background: #1e293b;
        border-left: 4px solid #6366f1;
        padding: 15px 17px;
        border-radius: 7px;
        color: #cbd5e1;
    }}

    .graph {{
        text-align: center;
    }}

    .graph img {{
        max-width: 100%;
        border-radius: 8px;
    }}

    .note {{
        color: #64748b;
        font-size: 12px;
        line-height: 1.6;
    }}

    .empty {{
        color: #94a3b8;
    }}

    @media (
        max-width: 700px
    ) {{

        .result {{
            display: block;
        }}

        .badge {{
            display: inline-block;
            margin-top: 15px;
        }}

        .recovery-grid {{
            grid-template-columns: 1fr;
        }}

        table {{
            font-size: 12px;
        }}

    }}

</style>

</head>

<body>

<div class="container">

    <header class="header">

        <div class="eyebrow">
            Smart TV Performance Analyzer
        </div>

        <h1>
            Performans Karşılaştırma Raporu
        </h1>

        <div class="tests">

            <strong>Referans:</strong>
            {escape(baseline_name)}

            <span class="arrow">→</span>

            <strong>Yeni:</strong>
            {escape(current_name)}

        </div>

    </header>


    <section class="card result">

        <div>

            <h2>
                {escape(result_text)}
            </h2>

            <p>
                {escape(result_detail)}
            </p>

        </div>

        <div class="badge {overall_class}">
            {escape(result_text.upper())}
        </div>

    </section>


    <section class="card">

        <h2>
            Metrik Değişimleri
        </h2>

        <table>

            <thead>
                <tr>
                    <th>Metrik</th>
                    <th>Referans</th>
                    <th>Yeni</th>
                    <th>Değişim</th>
                    <th>Durum</th>
                </tr>
            </thead>

            <tbody>
                {''.join(table_rows)}
            </tbody>

        </table>

    </section>


    <section class="card">

        <h2>
            Video Sonrası Toparlanma
        </h2>

        {recovery_html}

    </section>


    <section class="card">

        <h2>
            Otomatik Değerlendirme
        </h2>

        <div class="highlight">
            En belirgin artış:
            <strong>
                {worst_text}
            </strong>
        </div>

    </section>


    {graph_html}


    <section class="card">

        <div class="note">

            Bu değerlendirme iki test koşusunun
            kaynak kullanımındaki değişimleri karşılaştırır.

            <br><br>

            RAM kullanımındaki artış tek başına
            memory leak veya kesin performans problemi
            anlamına gelmez. Sonuçlar diğer sistem
            ölçümleri ve test koşullarıyla birlikte
            değerlendirilmelidir.

        </div>

    </section>

</div>

</body>
</html>
"""

        try:

            html_file.write_text(
                html_content,
                encoding="utf-8",
            )

        except OSError as error:

            print(
                "Regression HTML raporu "
                f"kaydedilemedi: {error}"
            )

        return html_file


    def open_regression_result(
        self,
        output_dir,
        baseline_name,
        current_name,
    ):

        baseline_metrics = (
            self.load_regression_metrics(
                baseline_name
            )
        )

        current_metrics = (
            self.load_regression_metrics(
                current_name
            )
        )

        window = tk.Toplevel(
            self.root
        )

        window.title(
            "Performans Değişimi"
        )

        window.geometry(
            "900x680"
        )

        window.minsize(
            760,
            560,
        )

        window.configure(
            bg=BG
        )

        # -------------------------------------------------
        # HEADER
        # -------------------------------------------------

        header = tk.Frame(
            window,
            bg=SIDEBAR,
        )

        header.pack(
            fill="x"
        )

        header_left = tk.Frame(
            header,
            bg=SIDEBAR,
        )

        header_left.pack(
            side="left",
            padx=26,
            pady=20,
        )

        tk.Label(
            header_left,
            text="Performans Değişimi",
            bg=SIDEBAR,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                17,
                "bold",
            ),
        ).pack(
            anchor="w"
        )

        tk.Label(
            header_left,
            text=(
                f"Referans: {baseline_name}   →   "
                f"Yeni: {current_name}"
            ),
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            anchor="w",
            pady=(4, 0),
        )

        # -------------------------------------------------
        # METRİKLER
        # -------------------------------------------------

        rows = []

        phase_definitions = (
            (
                "Ana Ekran RAM",
                "home_screen",
            ),
            (
                "Video RAM",
                "video_playback",
            ),
            (
                "Video Sonrası RAM",
                "after_video",
            ),
        )

        for label, phase in (
            phase_definitions
        ):

            baseline_ram = (
                baseline_metrics
                .get(
                    phase,
                    {},
                )
                .get("ram")
            )

            current_ram = (
                current_metrics
                .get(
                    phase,
                    {},
                )
                .get("ram")
            )

            percent = (
                self.calculate_percent_change(
                    baseline_ram,
                    current_ram,
                )
            )

            rows.append(
                {
                    "label": label,
                    "baseline": baseline_ram,
                    "current": current_ram,
                    "percent": percent,
                    "unit": "MB",
                }
            )

        # Load Average varsa ayrıca göster
        baseline_video_load = (
            baseline_metrics
            .get(
                "video_playback",
                {},
            )
            .get("load")
        )

        current_video_load = (
            current_metrics
            .get(
                "video_playback",
                {},
            )
            .get("load")
        )

        if (
            baseline_video_load is not None
            and current_video_load is not None
        ):

            rows.append(
                {
                    "label": "Video Load Average",
                    "baseline": baseline_video_load,
                    "current": current_video_load,
                    "percent": (
                        self.calculate_percent_change(
                            baseline_video_load,
                            current_video_load,
                        )
                    ),
                    "unit": "",
                }
            )

        # -------------------------------------------------
        # GENEL SONUÇ HESABI
        # -------------------------------------------------

        valid_changes = [
            row["percent"]
            for row in rows
            if row["percent"] is not None
        ]

        significant = [
            value
            for value in valid_changes
            if value > 10
        ]

        attention = [
            value
            for value in valid_changes
            if 5 < value <= 10
        ]

        if significant:

            result_text = (
                "Belirgin performans değişimi "
                "tespit edildi"
            )

            result_detail = (
                "En az bir kaynak kullanım metriği "
                "referans teste göre %10'dan fazla arttı."
            )

            result_bg = "#451a1a"
            result_fg = "#fca5a5"

        elif attention:

            result_text = (
                "Dikkat gerektiren değişim var"
            )

            result_detail = (
                "Bazı metriklerde referans teste göre "
                "%5–10 arası artış gözlendi."
            )

            result_bg = "#3b2f16"
            result_fg = "#fde68a"

        elif valid_changes:

            result_text = (
                "Belirgin gerileme görülmedi"
            )

            result_detail = (
                "Kaynak kullanımındaki değişimler "
                "belirlenen tolerans aralığında."
            )

            result_bg = "#153524"
            result_fg = "#86efac"

        else:

            result_text = (
                "Karşılaştırma verisi yetersiz"
            )

            result_detail = (
                "Regression analizi için gerekli "
                "özet metrikleri bulunamadı."
            )

            result_bg = "#273244"
            result_fg = TEXT_SECONDARY

        # -------------------------------------------------
        # REGRESSION RAPORUNU OTOMATİK KAYDET
        # -------------------------------------------------

        self.save_regression_report(
            output_dir,
            baseline_name,
            current_name,
            baseline_metrics,
            current_metrics,
            rows,
            result_text,
            result_detail,
        )


        html_report = (
            self.save_regression_html_report(
                output_dir,
                baseline_name,
                current_name,
                baseline_metrics,
                current_metrics,
                rows,
                result_text,
                result_detail,
            )
        )

        result_badge = tk.Label(
            header,
            text=f"  {result_text.upper()}  ",
            bg=result_bg,
            fg=result_fg,
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
            padx=9,
            pady=7,
        )

        result_badge.pack(
            side="right",
            padx=24,
        )

        # -------------------------------------------------
        # TABLO
        # -------------------------------------------------

        card = self.create_card(
            window
        )

        card.pack(
            fill="both",
            expand=True,
            padx=26,
            pady=(22, 12),
        )

        table = tk.Frame(
            card,
            bg=CARD,
        )

        table.pack(
            fill="x",
            padx=20,
            pady=(18, 12),
        )

        headers = (
            "METRİK",
            "REFERANS",
            "YENİ",
            "DEĞİŞİM",
            "DURUM",
        )

        for column, title in enumerate(
            headers
        ):

            tk.Label(
                table,
                text=title,
                bg=CARD,
                fg=TEXT_MUTED,
                font=(
                    "DejaVu Sans",
                    8,
                    "bold",
                ),
                anchor=(
                    "w"
                    if column == 0
                    else "center"
                ),
            ).grid(
                row=0,
                column=column,
                sticky="ew",
                padx=8,
                pady=(0, 10),
            )

        worst_row = None

        for index, row in enumerate(
            rows,
            start=1,
        ):

            baseline_value = (
                row["baseline"]
            )

            current_value = (
                row["current"]
            )

            percent = (
                row["percent"]
            )

            unit = row["unit"]

            symbol, color, status = (
                self.classify_regression_change(
                    percent
                )
            )

            if unit == "MB":

                baseline_text = (
                    f"{baseline_value:.0f} MB"
                    if baseline_value is not None
                    else "—"
                )

                current_text = (
                    f"{current_value:.0f} MB"
                    if current_value is not None
                    else "—"
                )

            else:

                baseline_text = (
                    f"{baseline_value:.2f}"
                    if baseline_value is not None
                    else "—"
                )

                current_text = (
                    f"{current_value:.2f}"
                    if current_value is not None
                    else "—"
                )

            percent_text = (
                f"{percent:+.1f}%"
                if percent is not None
                else "—"
            )

            tk.Label(
                table,
                text=row["label"],
                bg=CARD,
                fg=TEXT,
                font=(
                    "DejaVu Sans",
                    9,
                    "bold",
                ),
                anchor="w",
            ).grid(
                row=index,
                column=0,
                sticky="w",
                padx=8,
                pady=9,
            )

            tk.Label(
                table,
                text=baseline_text,
                bg=CARD,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    9,
                ),
            ).grid(
                row=index,
                column=1,
                padx=8,
                pady=9,
            )

            tk.Label(
                table,
                text=current_text,
                bg=CARD,
                fg=TEXT,
                font=(
                    "DejaVu Sans",
                    9,
                    "bold",
                ),
            ).grid(
                row=index,
                column=2,
                padx=8,
                pady=9,
            )

            tk.Label(
                table,
                text=percent_text,
                bg=CARD,
                fg=color,
                font=(
                    "DejaVu Sans",
                    9,
                    "bold",
                ),
            ).grid(
                row=index,
                column=3,
                padx=8,
                pady=9,
            )

            tk.Label(
                table,
                text=f"{symbol} {status}",
                bg=CARD,
                fg=color,
                font=(
                    "DejaVu Sans",
                    9,
                    "bold",
                ),
            ).grid(
                row=index,
                column=4,
                padx=8,
                pady=9,
            )

            if (
                percent is not None
                and (
                    worst_row is None
                    or percent
                    > worst_row["percent"]
                )
            ):

                worst_row = row

        table.columnconfigure(
            0,
            weight=2,
        )

        for column in range(
            1,
            5,
        ):

            table.columnconfigure(
                column,
                weight=1,
            )

        # -------------------------------------------------
        # GENEL DEĞERLENDİRME
        # -------------------------------------------------

        result_frame = tk.Frame(
            card,
            bg=CARD_HOVER,
            highlightbackground=BORDER,
            highlightthickness=1,
        )

        result_frame.pack(
            fill="x",
            padx=20,
            pady=(8, 10),
        )

        tk.Label(
            result_frame,
            text=result_text,
            bg=CARD_HOVER,
            fg=result_fg,
            font=(
                "DejaVu Sans",
                11,
                "bold",
            ),
        ).pack(
            anchor="w",
            padx=16,
            pady=(13, 3),
        )

        tk.Label(
            result_frame,
            text=result_detail,
            bg=CARD_HOVER,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
            wraplength=760,
            justify="left",
        ).pack(
            anchor="w",
            padx=16,
            pady=(0, 12),
        )

        # -------------------------------------------------
        # VIDEO SONRASI TOPARLANMA
        # -------------------------------------------------

        baseline_home = (
            baseline_metrics
            .get(
                "home_screen",
                {},
            )
            .get("ram")
        )

        baseline_after = (
            baseline_metrics
            .get(
                "after_video",
                {},
            )
            .get("ram")
        )

        current_home = (
            current_metrics
            .get(
                "home_screen",
                {},
            )
            .get("ram")
        )

        current_after = (
            current_metrics
            .get(
                "after_video",
                {},
            )
            .get("ram")
        )

        if all(
            value is not None
            for value in (
                baseline_home,
                baseline_after,
                current_home,
                current_after,
            )
        ):

            baseline_gap = (
                baseline_after
                - baseline_home
            )

            current_gap = (
                current_after
                - current_home
            )

            recovery_change = (
                current_gap
                - baseline_gap
            )

            recovery = tk.Frame(
                card,
                bg=CARD,
            )

            recovery.pack(
                fill="x",
                padx=20,
                pady=(3, 10),
            )

            tk.Label(
                recovery,
                text="Video sonrası toparlanma",
                bg=CARD,
                fg=TEXT,
                font=(
                    "DejaVu Sans",
                    9,
                    "bold",
                ),
            ).pack(
                side="left"
            )

            tk.Label(
                recovery,
                text=(
                    f"Referans: {baseline_gap:+.0f} MB   "
                    f"Yeni: {current_gap:+.0f} MB   "
                    f"Fark: {recovery_change:+.0f} MB"
                ),
                bg=CARD,
                fg=(
                    "#86efac"
                    if recovery_change <= 0
                    else "#fde68a"
                ),
                font=(
                    "DejaVu Sans",
                    9,
                    "bold",
                ),
            ).pack(
                side="right"
            )

        # -------------------------------------------------
        # EN BELİRGİN DEĞİŞİM
        # -------------------------------------------------

        if (
            worst_row is not None
            and worst_row["percent"] > 0
        ):

            tk.Label(
                card,
                text=(
                    "En belirgin artış: "
                    f"{worst_row['label']} "
                    f"{worst_row['percent']:+.1f}%"
                ),
                bg=CARD,
                fg=TEXT_SECONDARY,
                font=(
                    "DejaVu Sans",
                    9,
                ),
            ).pack(
                anchor="w",
                padx=20,
                pady=(0, 8),
            )

        # -------------------------------------------------
        # AÇIKLAMA
        # -------------------------------------------------

        tk.Label(
            card,
            text=(
                "Not: Bu değerlendirme kaynak kullanımındaki "
                "değişimi gösterir. Tek başına memory leak veya "
                "kesin performans hatası teşhisi değildir."
            ),
            bg=CARD,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
            ),
            wraplength=800,
            justify="left",
        ).pack(
            anchor="w",
            padx=20,
            pady=(4, 14),
        )

        # -------------------------------------------------
        # BUTONLAR
        # -------------------------------------------------

        buttons = tk.Frame(
            window,
            bg=BG,
        )

        buttons.pack(
            fill="x",
            padx=26,
            pady=(0, 22),
        )

        png_files = sorted(
            output_dir.glob("*.png")
        )

        txt_files = sorted(
            output_dir.glob("*.txt")
        )

        if (
            html_report is not None
            and html_report.exists()
        ):

            self.create_button(
                buttons,
                text="HTML Raporunu Aç",
                command=lambda: (
                    webbrowser.open(
                        html_report
                        .resolve()
                        .as_uri()
                    )
                ),
                accent=True,
            ).pack(
                side="left"
            )

        if png_files:

            self.create_button(
                buttons,
                text="Karşılaştırma Grafiğini Aç",
                command=lambda: (
                    self.show_external_graph(
                        png_files[0],
                        (
                            f"{baseline_name} "
                            f"vs {current_name}"
                        ),
                    )
                ),
            ).pack(
                side="left",
                padx=(10, 0),
            )

        if txt_files:

            def show_text_report():

                try:

                    content = (
                        txt_files[0]
                        .read_text(
                            encoding="utf-8",
                            errors="ignore",
                        )
                    )

                except OSError as error:

                    messagebox.showerror(
                        "Rapor okunamadı",
                        str(error),
                    )
                    return

                messagebox.showinfo(
                    "Karşılaştırma Raporu",
                    content,
                )

            self.create_button(
                buttons,
                text="Metin Raporunu Aç",
                command=show_text_report,
            ).pack(
                side="left",
                padx=(10, 0),
            )

        window.transient(
            self.root
        )

        window.lift()


    def show_comparison_result(
        self,
        output_dir,
        baseline_name,
        current_name,
    ):

        self.open_regression_result(
            output_dir,
            baseline_name,
            current_name,
        )


    def show_external_graph(
        self,
        file_path,
        title,
    ):

        window = tk.Toplevel(
            self.root
        )

        window.title(title)
        window.geometry("1050x700")
        window.minsize(700, 500)
        window.configure(bg=BG)

        image_label = tk.Label(
            window,
            bg=BG,
        )

        image_label.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=20,
        )

        original_image = Image.open(
            file_path
        ).copy()

        resize_job = None

        def render():

            nonlocal resize_job

            resize_job = None

            width = (
                window.winfo_width()
                - 50
            )

            height = (
                window.winfo_height()
                - 50
            )

            if width < 50 or height < 50:
                return

            image_width, image_height = (
                original_image.size
            )

            scale = min(
                width / image_width,
                height / image_height,
            )

            resized = original_image.resize(
                (
                    int(
                        image_width
                        * scale
                    ),
                    int(
                        image_height
                        * scale
                    ),
                ),
                Image.Resampling.LANCZOS,
            )

            photo = ImageTk.PhotoImage(
                resized
            )

            image_label.configure(
                image=photo
            )

            image_label.image = photo

        def resize(event=None):

            nonlocal resize_job

            if resize_job is not None:
                window.after_cancel(
                    resize_job
                )

            resize_job = window.after(
                80,
                render,
            )

        window.bind(
            "<Configure>",
            resize,
        )

        window.after(
            100,
            render,
        )

    # ========================================================
    # TEST BAŞLAT
    # ========================================================

    def sanitize_run_name(
        self,
        name,
    ):

        clean = re.sub(
            r"[^A-Za-z0-9_.-]+",
            "_",
            name.strip(),
        )

        clean = clean.strip("_")

        if not clean:

            clean = datetime.now().strftime(
                "tv_test_%Y%m%d_%H%M%S"
            )

        return clean

    def open_tv_terminal(self):

        if self.active_run_name:

            messagebox.showwarning(
                "Test çalışıyor",
                (
                    "TV seri portu şu anda test tarafından "
                    "kullanılıyor.\n\n"
                    "Önce TESTİ DURDUR butonuyla testi "
                    "güvenli şekilde durdur, ardından "
                    "TV terminalini aç."
                ),
            )
            return

        # Port listesini terminal açılmadan önce
        # yeniden kontrol et.
        self.refresh_serial_ports()

        serial_port = (
            self.serial_port.get()
            .strip()
        )

        if not serial_port:

            messagebox.showwarning(
                "Seri Port Seçilmedi",
                (
                    "TV terminalini açmak için "
                    "önce bir seri port seç."
                ),
            )

            return

        if not Path(
            serial_port
        ).exists():

            messagebox.showerror(
                "Seri Port Bulunamadı",
                (
                    f"{serial_port} artık mevcut değil.\n\n"
                    "TV bağlantısını kontrol edip "
                    "Seri Port > Yenile seçeneğini kullan."
                ),
            )

            self.refresh_serial_ports()

            return

        if not shutil.which(
            "picocom"
        ):

            messagebox.showerror(
                "Picocom Bulunamadı",
                (
                    "picocom bu bilgisayarda kurulu değil.\n\n"
                    "Kurulum için setup.sh çalıştırılabilir."
                ),
            )

            return

        picocom_command = (
            "picocom "
            "-b 115200 "
            "-d 8 "
            "-y n "
            "-p 1 "
            "-f n "
            f"{shlex.quote(serial_port)}"
        )

        shell_command = (
            f"{picocom_command}; "
            "echo; "
            "echo 'TV terminali kapatıldı.'; "
            "exec bash"
        )

        try:

            if shutil.which("gnome-terminal"):

                subprocess.Popen(
                    [
                        "gnome-terminal",
                        "--",
                        "bash",
                        "-lc",
                        shell_command,
                    ]
                )

            elif shutil.which(
                "x-terminal-emulator"
            ):

                subprocess.Popen(
                    [
                        "x-terminal-emulator",
                        "-e",
                        "bash",
                        "-lc",
                        shell_command,
                    ]
                )

            elif shutil.which("konsole"):

                subprocess.Popen(
                    [
                        "konsole",
                        "-e",
                        "bash",
                        "-lc",
                        shell_command,
                    ]
                )

            else:

                messagebox.showerror(
                    "Terminal bulunamadı",
                    "Terminal uygulaması bulunamadı.",
                )

        except Exception as error:

            messagebox.showerror(
                "TV terminali açılamadı",
                str(error),
            )

    def request_stop_test(self):

        if not self.active_run_name:

            messagebox.showinfo(
                "Aktif test yok",
                "Şu anda çalışan bir test bulunmuyor.",
            )

            return

        run_name = (
            self.active_run_name
        )

        confirmed = messagebox.askyesno(
            "Testi durdur",
            (
                f"{run_name} testi durdurulsun mu?\n\n"
                "O ana kadar toplanan veriler "
                "kaydedilecek ve TV'deki aktif "
                "ölçüm komutu kontrollü olarak "
                "sonlandırılacak."
            ),
        )

        if not confirmed:
            return

        status_dir = (
            PROJECT_DIR
            / ".gui_status"
        )

        status_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        stop_file = (
            status_dir
            / f"{run_name}.stop"
        )

        try:

            stop_file.write_text(
                "stop\n",
                encoding="utf-8",
            )

        except OSError as error:

            messagebox.showerror(
                "Durdurma isteği gönderilemedi",
                str(error),
            )

            return

        self.status_badge.configure(
            text="  DURDURULUYOR  ",
            bg="#3b2f16",
            fg="#fde68a",
        )

        self.stop_test_button.configure(
            text="Durduruluyor...",
            state="disabled",
        )

        self.progress_status_label.configure(
            text="Test güvenli şekilde durduruluyor...",
            fg="#fde68a",
        )

        self.status_label.configure(
            text=(
                f"{run_name} için durdurma "
                "isteği gönderildi."
            )
        )


    def open_live_log(self):

        initial_run = (
            self.active_run_name
            or self.selected_run.get()
        )

        if not initial_run:

            messagebox.showwarning(
                "Test seçilmedi",
                (
                    "Log görüntülemek için aktif "
                    "veya geçmiş bir test seç."
                ),
            )
            return

        existing_window = getattr(
            self,
            "live_log_window",
            None,
        )

        if (
            existing_window is not None
            and existing_window.winfo_exists()
        ):
            existing_window.lift()
            existing_window.focus_force()
            return

        window = tk.Toplevel(
            self.root
        )

        self.live_log_window = window

        window.title(
            f"Test Logları - {initial_run}"
        )

        window.geometry(
            "1050x680"
        )

        window.minsize(
            760,
            480,
        )

        window.configure(
            bg=BG
        )

        # -------------------------------------------------
        # HEADER
        # -------------------------------------------------

        header = tk.Frame(
            window,
            bg=SIDEBAR,
        )

        header.pack(
            fill="x"
        )

        header_left = tk.Frame(
            header,
            bg=SIDEBAR,
        )

        header_left.pack(
            side="left",
            padx=24,
            pady=16,
        )

        tk.Label(
            header_left,
            text="Test Logları",
            bg=SIDEBAR,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                15,
                "bold",
            ),
        ).pack(
            anchor="w"
        )

        run_label = tk.Label(
            header_left,
            text=initial_run,
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
        )

        run_label.pack(
            anchor="w",
            pady=(3, 0),
        )

        log_status = tk.Label(
            header,
            text="● BEKLENİYOR",
            bg=SIDEBAR,
            fg="#fde68a",
            font=(
                "DejaVu Sans",
                8,
                "bold",
            ),
        )

        log_status.pack(
            side="right",
            padx=24,
        )

        # -------------------------------------------------
        # SEKMELER
        # -------------------------------------------------

        tabs = tk.Frame(
            window,
            bg=BG,
        )

        tabs.pack(
            fill="x",
            padx=20,
            pady=(18, 0),
        )

        state = {
            "job": None,
            "source": (
                "console"
                if self.active_run_name
                else "serial"
            ),
            "run": None,
            "file": None,
            "offset": 0,
        }

        serial_button = tk.Button(
            tabs,
            text="TV Seri Logu",
            relief="flat",
            bd=0,
            cursor="hand2",
            font=(
                "DejaVu Sans",
                10,
                "bold",
            ),
            padx=20,
            pady=10,
        )

        serial_button.pack(
            side="left"
        )

        console_button = tk.Button(
            tabs,
            text="Test Konsolu",
            relief="flat",
            bd=0,
            cursor="hand2",
            font=(
                "DejaVu Sans",
                10,
                "bold",
            ),
            padx=20,
            pady=10,
        )

        console_button.pack(
            side="left",
            padx=(8, 0),
        )

        # -------------------------------------------------
        # LOG ALANI
        # -------------------------------------------------

        log_frame = tk.Frame(
            window,
            bg=BG,
        )

        log_frame.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=(12, 10),
        )

        log_frame.grid_rowconfigure(
            0,
            weight=1,
        )

        log_frame.grid_columnconfigure(
            0,
            weight=1,
        )

        log_text = tk.Text(
            log_frame,
            bg="#080d17",
            fg="#cbd5e1",
            insertbackground=TEXT,
            selectbackground=ACCENT,
            relief="flat",
            bd=0,
            wrap="none",
            font=(
                "DejaVu Sans Mono",
                9,
            ),
            padx=14,
            pady=14,
        )

        log_text.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        vertical_scroll = ttk.Scrollbar(
            log_frame,
            orient="vertical",
            command=log_text.yview,
        )

        vertical_scroll.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        horizontal_scroll = ttk.Scrollbar(
            log_frame,
            orient="horizontal",
            command=log_text.xview,
        )

        horizontal_scroll.grid(
            row=1,
            column=0,
            sticky="ew",
        )

        log_text.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set,
        )

        log_text.configure(
            state="disabled"
        )

        # -------------------------------------------------
        # ALT KONTROLLER
        # -------------------------------------------------

        controls = tk.Frame(
            window,
            bg=BG,
        )

        controls.pack(
            fill="x",
            padx=20,
            pady=(0, 18),
        )

        auto_scroll = tk.BooleanVar(
            value=True
        )

        info_label = tk.Label(
            controls,
            text="Canlı akış bekleniyor",
            bg=BG,
            fg=TEXT_MUTED,
            font=(
                "DejaVu Sans",
                8,
            ),
        )

        # -------------------------------------------------
        # YARDIMCILAR
        # -------------------------------------------------

        def current_run_name():

            return (
                self.active_run_name
                or self.selected_run.get()
            )

        def current_log_file(
            run_name,
        ):

            filename = (
                "test_console.log"
                if state["source"] == "console"
                else "raw_serial.log"
            )

            return (
                DATA_RUNS_DIR
                / run_name
                / filename
            )

        def clean_console_text(
            content,
        ):

            content = re.sub(
                r"\x1b\[[0-?]*[ -/]*[@-~]",
                "",
                content,
            )

            content = content.replace(
                "\r\n",
                "\n",
            )

            content = content.replace(
                "\r",
                "\n",
            )

            return content

        def clear_log():

            log_text.configure(
                state="normal"
            )

            log_text.delete(
                "1.0",
                "end",
            )

            log_text.configure(
                state="disabled"
            )

        def append_log(
            content,
        ):

            if not content:
                return

            log_text.configure(
                state="normal"
            )

            log_text.insert(
                "end",
                content,
            )

            # Arayüzün sonsuza kadar büyümemesi için
            # ekranda yaklaşık son 1500 satırı tut.
            line_count = int(
                log_text.index(
                    "end-1c"
                ).split(".")[0]
            )

            if line_count > 1500:

                remove_count = (
                    line_count - 1200
                )

                log_text.delete(
                    "1.0",
                    f"{remove_count}.0",
                )

            log_text.configure(
                state="disabled"
            )

            if auto_scroll.get():

                # Tkinter yerleşimi tamamlandıktan sonra
                # görünümü son satıra taşı.
                log_text.update_idletasks()

                log_text.mark_set(
                    "insert",
                    "end-1c",
                )

                log_text.see(
                    "insert"
                )

                log_text.yview_moveto(
                    1.0
                )

        def jump_to_end():

            if auto_scroll.get():

                log_text.update_idletasks()

                log_text.mark_set(
                    "insert",
                    "end-1c",
                )

                log_text.see(
                    "insert"
                )

                log_text.yview_moveto(
                    1.0
                )

        tk.Checkbutton(
            controls,
            text="Otomatik kaydır",
            variable=auto_scroll,
            command=jump_to_end,
            bg=BG,
            fg=TEXT_SECONDARY,
            activebackground=BG,
            activeforeground=TEXT,
            selectcolor=CARD,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            side="left"
        )

        info_label.pack(
            side="left",
            padx=15,
        )

        def update_tab_styles():

            if state["source"] == "serial":

                serial_button.configure(
                    bg=ACCENT,
                    fg=TEXT,
                    activebackground=ACCENT_HOVER,
                    activeforeground=TEXT,
                )

                console_button.configure(
                    bg=CARD_HOVER,
                    fg=TEXT_SECONDARY,
                    activebackground="#293548",
                    activeforeground=TEXT,
                )

            else:

                console_button.configure(
                    bg=ACCENT,
                    fg=TEXT,
                    activebackground=ACCENT_HOVER,
                    activeforeground=TEXT,
                )

                serial_button.configure(
                    bg=CARD_HOVER,
                    fg=TEXT_SECONDARY,
                    activebackground="#293548",
                    activeforeground=TEXT,
                )

        # -------------------------------------------------
        # GERÇEK STREAM
        # -------------------------------------------------

        def refresh_log():

            state["job"] = None

            if not window.winfo_exists():
                return

            run_name = current_run_name()

            if not run_name:

                state["job"] = window.after(
                    250,
                    refresh_log,
                )
                return

            log_file = current_log_file(
                run_name
            )

            # Aktif test veya sekme değişmişse
            # yeni dosyaya sıfırdan bağlan.
            if (
                state["run"] != run_name
                or state["file"] != log_file
            ):

                state["run"] = run_name
                state["file"] = log_file
                state["offset"] = 0

                clear_log()

                run_label.configure(
                    text=run_name
                )

                window.title(
                    f"Test Logları - {run_name}"
                )

            if not log_file.exists():

                log_status.configure(
                    text="● LOG BEKLENİYOR",
                    fg="#fde68a",
                )

                info_label.configure(
                    text=log_file.name
                )

                state["job"] = window.after(
                    250,
                    refresh_log,
                )

                return

            try:

                file_size = (
                    log_file.stat().st_size
                )

                # Dosya yeniden oluşturulmuşsa.
                if file_size < state["offset"]:

                    state["offset"] = 0
                    clear_log()

                # SADECE yeni byte'ları oku.
                if file_size > state["offset"]:

                    with log_file.open(
                        "rb"
                    ) as log_handle:

                        log_handle.seek(
                            state["offset"]
                        )

                        chunk = log_handle.read()

                        state["offset"] = (
                            log_handle.tell()
                        )

                    decoded = chunk.decode(
                        "utf-8",
                        errors="ignore",
                    )

                    if state["source"] == "console":

                        decoded = clean_console_text(
                            decoded
                        )

                    append_log(
                        decoded
                    )

                if (
                    self.active_run_name
                    == run_name
                ):

                    log_status.configure(
                        text="● CANLI",
                        fg="#86efac",
                    )

                else:

                    log_status.configure(
                        text="● KAYITLI LOG",
                        fg=TEXT_SECONDARY,
                    )

                info_label.configure(
                    text=(
                        f"{log_file.name} • "
                        f"{file_size / 1024:.1f} KB"
                    )
                )

            except OSError as error:

                log_status.configure(
                    text="● OKUMA HATASI",
                    fg="#fca5a5",
                )

                info_label.configure(
                    text=str(error)
                )

            # 250 ms:
            # terminale oldukça yakın canlı görünüm.
            state["job"] = window.after(
                250,
                refresh_log,
            )

        def refresh_now():

            state["run"] = None
            state["file"] = None
            state["offset"] = 0

            refresh_log()

        def switch_source(
            source,
        ):

            if state["source"] == source:
                return

            state["source"] = source
            state["run"] = None
            state["file"] = None
            state["offset"] = 0

            update_tab_styles()
            clear_log()
            refresh_log()

        serial_button.configure(
            command=lambda: switch_source(
                "serial"
            )
        )

        console_button.configure(
            command=lambda: switch_source(
                "console"
            )
        )

        def close_window():

            if state["job"] is not None:

                try:
                    window.after_cancel(
                        state["job"]
                    )
                except tk.TclError:
                    pass

            self.live_log_window = None

            window.destroy()

        self.create_button(
            controls,
            text="Yenile",
            command=refresh_now,
        ).pack(
            side="right"
        )

        self.create_button(
            controls,
            text="Kapat",
            command=close_window,
        ).pack(
            side="right",
            padx=(0, 10),
        )

        window.protocol(
            "WM_DELETE_WINDOW",
            close_window,
        )

        update_tab_styles()

        window.after(
            100,
            refresh_log,
        )


    def detect_serial_ports(
        self,
    ):

        ports = []

        for pattern in (
            "ttyUSB*",
            "ttyACM*",
        ):

            for path in sorted(
                Path("/dev").glob(
                    pattern
                )
            ):

                value = str(
                    path
                )

                if value not in ports:
                    ports.append(
                        value
                    )

        return ports


    def detect_preferred_serial_port(
        self,
    ):
        """
        FTDI'nin ikinci kanalını (if01) kalıcı
        /dev/serial/by-id yolu üzerinden bulur.

        ttyUSB numarası değişse bile doğru fiziksel
        kanal seçilebilir.
        """

        by_id = Path(
            "/dev/serial/by-id"
        )

        if not by_id.exists():
            return None

        try:

            candidates = sorted(
                by_id.iterdir()
            )

        except OSError:
            return None

        # Daha önce TV shell/log için kullanılan
        # ikinci FTDI kanalı.
        for candidate in candidates:

            name = candidate.name.lower()

            if (
                "ftdi" in name
                and "if01" in name
            ):

                try:

                    resolved = (
                        candidate.resolve()
                    )

                except OSError:
                    continue

                if resolved.exists():

                    return str(
                        resolved
                    )

        return None

    def refresh_serial_ports(
        self,
    ):

        ports = (
            self.detect_serial_ports()
        )

        preferred = (
            self.detect_preferred_serial_port()
        )

        if hasattr(
            self,
            "serial_port_combo",
        ):

            self.serial_port_combo.configure(
                values=ports
            )

        current = (
            self.serial_port.get()
            .strip()
        )

        # Öncelik: FTDI ikinci kanalının
        # o anki ttyUSB karşılığı.
        if (
            preferred
            and preferred in ports
        ):

            self.serial_port.set(
                preferred
            )

            return

        if current in ports:
            return

        if len(ports) == 1:

            self.serial_port.set(
                ports[0]
            )

        else:

            self.serial_port.set(
                ""
            )

    def start_test(self):

        run_name = self.sanitize_run_name(
            self.test_name.get()
        )

        self.test_name.set(
            run_name
        )

        serial_port = (
            self.serial_port.get()
            .strip()
        )

        if not serial_port:

            self.refresh_serial_ports()

            serial_port = (
                self.serial_port.get()
                .strip()
            )

        if not serial_port:

            messagebox.showwarning(
                "Seri Port Seçilmedi",
                (
                    "TV için kullanılacak seri portu "
                    "seç. Birden fazla port varsa "
                    "doğru portu listeden belirle."
                ),
            )

            return

        serial_path = Path(
            serial_port
        )

        if not serial_path.exists():

            messagebox.showerror(
                "Seri Port Bulunamadı",
                (
                    f"{serial_port} bulunamadı.\n\n"
                    "TV bağlantısını kontrol edip "
                    "Seri Port > Yenile seçeneğini kullan."
                ),
            )

            self.refresh_serial_ports()

            return

        command = [
            sys.executable,
            str(TV_ANALYZER),
            "run-test",
            "--port",
            serial_port,
            "--run-name",
            run_name,
        ]

        is_movie_test = (
            self.test_type.get()
            == "Uzun Süreli Film Testi"
        )

        if is_movie_test:

            try:

                movie_interval = int(
                    self.movie_snapshot_interval_minutes.get()
                )

            except ValueError:

                messagebox.showerror(
                    "Geçersiz film ayarı",
                    (
                        "Snapshot aralığı "
                        "sayı olmalıdır."
                    ),
                )

                return

            if movie_interval < 1:

                messagebox.showerror(
                    "Geçersiz film ayarı",
                    (
                        "Snapshot aralığı en az "
                        "1 dakika olmalıdır."
                    ),
                )

                return

            command.extend(
                [
                    "--movie-test",
                    "--movie-snapshot-interval-minutes",
                    str(movie_interval),
                ]
            )

            self.active_test_type = "movie"

        else:

            self.active_test_type = "standard"

        command_text = shlex.join(
            command
        )

        project_path = shlex.quote(
            str(PROJECT_DIR)
        )

        status_dir = (
            PROJECT_DIR / ".gui_status"
        )

        status_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        status_file = (
            status_dir
            / f"{run_name}.status"
        )

        stop_file = (
            status_dir
            / f"{run_name}.stop"
        )

        try:
            status_file.unlink()
        except FileNotFoundError:
            pass

        try:
            stop_file.unlink()
        except FileNotFoundError:
            pass

        status_path = shlex.quote(
            str(status_file)
        )

        run_dir = (
            DATA_RUNS_DIR
            / run_name
        )

        run_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        console_log = (
            run_dir
            / "test_console.log"
        )

        try:
            console_log.unlink()
        except FileNotFoundError:
            pass

        console_log_path = shlex.quote(
            str(console_log)
        )

        script_command_text = shlex.quote(
            command_text
        )

        shell_command = (
            f"cd {project_path}; "
            "script "
            "-q "
            "-f "
            "-e "
            "-c "
            f"{script_command_text} "
            f"{console_log_path}; "
            "exit_code=$?; "
            f"printf '%s' \"$exit_code\" > {status_path}; "
            "echo; "
            'if [ "$exit_code" -eq 0 ]; then '
            "echo 'Test tamamlandı.'; "
            'elif [ "$exit_code" -eq 130 ]; then '
            "echo 'Test kullanıcı tarafından iptal edildi.'; "
            "else "
            'echo "Test hata ile sonlandı (kod: $exit_code)."; '
            "fi; "
            "echo 'Test konsol çıktısı test_console.log dosyasına kaydedildi.'; "
            "echo 'Sonuç durumu arayüze aktarılacak.'; "
            "echo; "
            "exec bash"
        )

        try:

            if shutil.which(
                "gnome-terminal"
            ):

                subprocess.Popen(
                    [
                        "gnome-terminal",
                        "--",
                        "bash",
                        "-lc",
                        shell_command,
                    ]
                )

            elif shutil.which(
                "x-terminal-emulator"
            ):

                subprocess.Popen(
                    [
                        "x-terminal-emulator",
                        "-e",
                        "bash",
                        "-lc",
                        shell_command,
                    ]
                )

            elif shutil.which(
                "konsole"
            ):

                subprocess.Popen(
                    [
                        "konsole",
                        "-e",
                        "bash",
                        "-lc",
                        shell_command,
                    ]
                )

            else:

                messagebox.showerror(
                    "Terminal bulunamadı",
                    (
                        "Test çalıştırmak için "
                        "terminal bulunamadı."
                    ),
                )

                return

            self.status_badge.configure(
                text="  TEST ÇALIŞIYOR  ",
                bg="#3b2f16",
                fg="#fde68a",
            )
            self.progress_status_label.configure(
                text="Test hazırlanıyor...",
                fg=TEXT_SECONDARY,
            )

            if is_movie_test:

                initial_progress_text = (
                    "0 / 24+ ölçüm"
                )

            else:

                initial_progress_text = (
                    f"0 / "
                    f"{TOTAL_EXPECTED_SAMPLES} ölçüm"
                )

            self.progress_count_label.configure(
                text=initial_progress_text
            )

            self.progress_canvas.coords(
                self.progress_fill,
                0,
                0,
                0,
                7,
            )

            self.active_run_name = run_name

            self.stop_test_button.configure(
                text="Testi Durdur",
                state="normal",
            )

            self.stop_test_button.pack(
                side="right",
            )

            self.test_started_at = (
                datetime.now().timestamp()
            )

            if self.test_watch_job is not None:
                self.root.after_cancel(
                    self.test_watch_job
                )

            self.test_watch_job = (
                self.root.after(
                    2000,
                    self.watch_running_test,
                )
            )

        except Exception as error:

            messagebox.showerror(
                "Test başlatılamadı",
                str(error),
            )

    def get_run_test_config(
        self,
        run_name,
    ):

        expected = dict(
            EXPECTED_PHASE_SAMPLES
        )

        test_type = "standard"

        metadata_file = (
            DATA_RUNS_DIR
            / run_name
            / "run_metadata.json"
        )

        metadata = {}

        if metadata_file.exists():

            try:

                metadata = json.loads(
                    metadata_file.read_text(
                        encoding="utf-8",
                    )
                )

            except (
                OSError,
                ValueError,
                TypeError,
            ):
                metadata = {}

        if metadata:

            test_type = metadata.get(
                "test_type",
                "standard",
            )

            raw_expected = metadata.get(
                "expected_phase_samples"
            )

            if isinstance(
                raw_expected,
                dict,
            ):

                converted = {}

                for phase, count in (
                    raw_expected.items()
                ):

                    try:

                        converted[
                            str(phase)
                        ] = int(count)

                    except (
                        ValueError,
                        TypeError,
                    ):
                        continue

                if converted:
                    expected = converted

        elif (
            run_name
            == self.active_run_name
            and self.active_test_type
            == "movie"
        ):

            test_type = "movie"

            # Film süresi bilinmediği için playback
            # beklenen sayısı metadata oluşana kadar 0.
            expected = {
                "movie_baseline": 12,
                "movie_playback": 0,
                "after_movie": 12,
            }

        return {
            "test_type": test_type,
            "expected_phase_samples": expected,
            "total_expected_samples": sum(
                expected.values()
            ),
            "phase_labels": dict(
                PHASE_LABELS
            ),
            "metadata": metadata,
        }


    def update_live_progress(
        self,
    ):

        if not self.active_run_name:
            return

        run_dir = (
            DATA_RUNS_DIR
            / self.active_run_name
        )


        test_config = (
            self.get_run_test_config(
                self.active_run_name
            )
        )

        expected_phase_samples = (
            test_config[
                "expected_phase_samples"
            ]
        )

        total_expected_samples = (
            test_config[
                "total_expected_samples"
            ]
        )

        phase_labels = (
            test_config[
                "phase_labels"
            ]
        )

        active_test_type = (
            test_config[
                "test_type"
            ]
        )

        csv_file = (
            run_dir
            / "system_scenarios.csv"
        )

        console_file = (
            run_dir
            / "test_console.log"
        )

        phase_counts = {
            phase: 0
            for phase in expected_phase_samples
        }

        sample_count = 0
        current_phase = None

        # -------------------------------------------------
        # CSV'DEN ÖLÇÜM DURUMU
        # -------------------------------------------------

        if csv_file.exists():

            try:

                with csv_file.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                    newline="",
                ) as file:

                    reader = csv.DictReader(
                        file
                    )

                    for row in reader:

                        phase = (
                            row.get(
                                "phase",
                                "",
                            )
                            .strip()
                        )

                        if not phase:
                            continue

                        sample_count += 1
                        current_phase = phase

                        if phase in phase_counts:

                            phase_counts[phase] += 1

            except OSError:
                pass

        # -------------------------------------------------
        # KONSOLDAN AKTİF AŞAMA / BEKLEME DURUMU
        # -------------------------------------------------

        console_text = ""

        if console_file.exists():

            try:

                console_text = (
                    console_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                console_text = ""

        console_phases = re.findall(
            r"AŞAMA:\s*([A-Za-z0-9_-]+)",
            console_text,
        )

        if console_phases:

            current_phase = (
                console_phases[-1]
            )

        # Browser komutu collect_phase başlamadan önce
        # istendiği için aşamayı manuel olarak browser yap.
        browser_prompt_pos = (
            console_text.rfind(
                "TV'de browser'ı açan komutu gir"
            )
        )

        browser_opening_pos = (
            console_text.rfind(
                "Browser açılıyor"
            )
        )

        if (
            browser_prompt_pos != -1
            and browser_prompt_pos
            > browser_opening_pos
        ):
            current_phase = "browser"

        # -------------------------------------------------
        # TOPLAM İLERLEME
        # -------------------------------------------------

        sample_count = min(
            sample_count,
            total_expected_samples,
        )

        percentage = (
            sample_count
            / total_expected_samples
        )

        # -------------------------------------------------
        # AŞAMA BİLGİSİ
        # -------------------------------------------------

        phase_order = list(
            expected_phase_samples.keys()
        )

        if current_phase:

            phase_text = phase_labels.get(
                current_phase,
                current_phase,
            )

            self.progress_status_label.configure(
                text=phase_text,
                fg=TEXT,
            )

            phase_current = (
                phase_counts.get(
                    current_phase,
                    0,
                )
            )

            phase_expected = (
                expected_phase_samples.get(
                    current_phase
                )
            )

            if phase_expected is not None:

                self.progress_count_label.configure(
                    text=(
                        f"Bu aşama: "
                        f"{phase_current} / "
                        f"{phase_expected}  •  "
                        f"Toplam: "
                        f"{sample_count} / "
                        f"{total_expected_samples}"
                    )
                )

            else:

                self.progress_count_label.configure(
                    text=(
                        f"Toplam: "
                        f"{sample_count} / "
                        f"{total_expected_samples} ölçüm"
                    )
                )

            if current_phase in phase_order:

                phase_index = (
                    phase_order.index(
                        current_phase
                    )
                )

                if (
                    phase_index + 1
                    < len(phase_order)
                ):

                    next_phase = (
                        phase_order[
                            phase_index + 1
                        ]
                    )

                    next_text = (
                        phase_labels.get(
                            next_phase,
                            next_phase,
                        )
                    )

                else:

                    next_text = "-"

            else:

                next_text = "-"

            self.progress_next_label.configure(
                text=f"Sonraki: {next_text}"
            )

        else:

            self.progress_status_label.configure(
                text="Test hazırlanıyor...",
                fg=TEXT_SECONDARY,
            )

            self.progress_count_label.configure(
                text=(
                    f"Toplam: "
                    f"{sample_count} / "
                    f"{total_expected_samples} ölçüm"
                )
            )

            first_phase = (
                phase_order[0]
                if phase_order
                else None
            )

            if first_phase:

                first_text = (
                    phase_labels.get(
                        first_phase,
                        first_phase,
                    )
                )

                self.progress_next_label.configure(
                    text=f"İlk aşama: {first_text}"
                )

            else:

                self.progress_next_label.configure(
                    text="Sonraki: -"
                )

        # -------------------------------------------------
        # KULLANICI MÜDAHALESİ GEREKİYOR MU?
        # -------------------------------------------------

        enter_prompt_pos = (
            console_text.rfind(
                "Hazır olduğunda Enter'a bas"
            )
        )

        measurement_pos = (
            console_text.rfind(
                "Ölçüm:"
            )
        )

        phase_finished_pos = (
            console_text.rfind(
                "Aşama tamamlandı"
            )
        )

        action_text = None
        action_color = TEXT_SECONDARY

        if (
            browser_prompt_pos != -1
            and browser_prompt_pos
            > browser_opening_pos
        ):

            action_text = (
                "⚠ Tarayıcı komutu bekleniyor"
            )

            action_color = "#fde68a"

        elif (
            enter_prompt_pos != -1
            and enter_prompt_pos
            > max(
                measurement_pos,
                phase_finished_pos,
                browser_opening_pos,
            )
        ):

            action_text = (
                "⚠ Terminalde Enter'a bas"
            )

            action_color = "#fde68a"

        elif (
            active_test_type == "movie"
            and current_phase == "movie_playback"
            and sample_count
            < total_expected_samples
        ):

            action_text = (
                "● Uzun süreli film takibi sürüyor"
            )

            action_color = "#86efac"

        elif (
            current_phase
            and sample_count
            < total_expected_samples
        ):

            action_text = (
                "● Ölçüm yapılıyor"
            )

            action_color = "#86efac"

        else:

            action_text = (
                "● Test hazırlanıyor"
            )

            action_color = TEXT_SECONDARY

        self.progress_action_label.configure(
            text=action_text,
            fg=action_color,
        )

        # -------------------------------------------------
        # PROGRESS BAR
        # -------------------------------------------------

        self.root.update_idletasks()

        canvas_width = (
            self.progress_canvas.winfo_width()
        )

        fill_width = (
            canvas_width
            * percentage
        )

        self.progress_canvas.coords(
            self.progress_fill,
            0,
            0,
            fill_width,
            7,
        )

    def watch_running_test(
        self,
    ):

        self.test_watch_job = None

        if not self.active_run_name:
            return

        self.update_live_progress()

        status_file = (
            PROJECT_DIR
            / ".gui_status"
            / f"{self.active_run_name}.status"
        )

        exit_code = None

        if status_file.exists():

            try:
                exit_code = int(
                    status_file.read_text(
                        encoding="utf-8"
                    ).strip()
                )

            except (
                OSError,
                ValueError,
            ):
                exit_code = None

        # -------------------------------------------------
        # TEST HATA / IPTAL DURUMU
        # -------------------------------------------------

        if (
            exit_code is not None
            and exit_code != 0
        ):

            stopped_run = (
                self.active_run_name
            )

            self.active_run_name = None
            self.test_started_at = None

            self.stop_test_button.pack_forget()

            self.stop_test_button.configure(
                text="Testi Durdur",
                state="normal",
            )

            try:
                status_file.unlink()
            except OSError:
                pass

            self.refresh_runs()

            runs = self.get_runs()

            if stopped_run in runs:

                self.selected_run.set(
                    stopped_run
                )

                self.update_kpis()
                self.load_graph_preview()

            if exit_code == 130:

                self.status_badge.configure(
                    text="  TEST İPTAL EDİLDİ  ",
                    bg="#3b2f16",
                    fg="#fde68a",
                )

                self.progress_status_label.configure(
                    text="Test iptal edildi",
                    fg="#fde68a",
                )

                self.status_label.configure(
                    text=(
                        f"{stopped_run} "
                        "kullanıcı tarafından durduruldu."
                    )
                )

            else:

                self.status_badge.configure(
                    text="  TEST HATASI  ",
                    bg="#451a1a",
                    fg="#fca5a5",
                )

                self.progress_status_label.configure(
                    text="Test sırasında hata oluştu",
                    fg="#fca5a5",
                )

                self.status_label.configure(
                    text=(
                        f"{stopped_run} hata ile sonlandı. "
                        f"Çıkış kodu: {exit_code}"
                    )
                )

            return

        # -------------------------------------------------
        # NORMAL TAMAMLANMA KONTROLÜ
        # -------------------------------------------------

        report_dir = (
            REPORT_RUNS_DIR
            / self.active_run_name
        )

        html_report = (
            report_dir
            / "smart_tv_performance_report.html"
        )

        test_finished = False

        if html_report.exists():

            try:
                modified_time = (
                    html_report.stat().st_mtime
                )

                if (
                    self.test_started_at is not None
                    and modified_time
                    >= self.test_started_at
                ):
                    test_finished = True

            except OSError:
                pass

        if test_finished:

            finished_run = (
                self.active_run_name
            )

            self.active_run_name = None
            self.test_started_at = None

            self.stop_test_button.pack_forget()

            self.stop_test_button.configure(
                text="Testi Durdur",
                state="normal",
            )

            try:
                status_file.unlink()
            except OSError:
                pass

            self.selected_run.set(
                finished_run
            )

            self.refresh_runs()

            self.selected_run.set(
                finished_run
            )

            self.update_kpis()
            self.load_graph_preview()

            self.status_badge.configure(
                text="  TEST TAMAMLANDI  ",
                bg="#153524",
                fg="#86efac",
            )

            self.progress_status_label.configure(
                text="Test tamamlandı",
                fg="#86efac",
            )

            finished_config = (
                self.get_run_test_config(
                    finished_run
                )
            )

            finished_total_expected = (
                finished_config.get(
                    "total_expected_samples",
                    TOTAL_EXPECTED_SAMPLES,
                )
            )

            self.progress_count_label.configure(
                text=(
                    f"{finished_total_expected} / "
                    f"{finished_total_expected} ölçüm"
                )
            )

            self.root.update_idletasks()

            canvas_width = (
                self.progress_canvas.winfo_width()
            )

            self.progress_canvas.coords(
                self.progress_fill,
                0,
                0,
                canvas_width,
                7,
            )

            self.status_label.configure(
                text=(
                    f"{finished_run} "
                    "tamamlandı ve raporlandı."
                )
            )

            return

        self.test_watch_job = (
            self.root.after(
                2000,
                self.watch_running_test,
            )
        )

    # ========================================================
    # DOSYA YARDIMCILARI
    # ========================================================

    def selected_report_dir(self):

        run_name = (
            self.selected_run.get()
        )

        if not run_name:

            messagebox.showwarning(
                "Test seçilmedi",
                "Önce bir test seç.",
            )

            return None

        return (
            REPORT_RUNS_DIR
            / run_name
        )

    # ========================================================
    # GRAFİK
    # ========================================================

    def resolve_graph_filename(
        self,
        filename,
    ):

        run_name = (
            self.selected_run.get()
        )

        if not run_name:
            return filename

        test_config = (
            self.get_run_test_config(
                run_name
            )
        )

        is_movie = (
            test_config.get(
                "test_type"
            )
            == "movie"
        )

        if is_movie:

            movie_map = {
                "performance_ram_timeline.png":
                    "movie_ram_timeline.png",

                "performance_average_ram.png":
                    "movie_ram_timeline.png",

                "process_video_change.png":
                    "movie_process_top_changes.png",

                "memory_detail_changes.png":
                    "movie_ram_timeline.png",

                "memory_detail_comparison.png":
                    "movie_ram_timeline.png",

                "quality_components.png":
                    "movie_quality_components.png",
            }

            return movie_map.get(
                filename,
                filename,
            )

        standard_map = {
            "movie_ram_timeline.png":
                "performance_ram_timeline.png",

            "movie_process_top_changes.png":
                "process_video_change.png",

            "movie_quality_components.png":
                "quality_components.png",
        }

        return standard_map.get(
            filename,
            filename,
        )


    def select_graph_category(
        self,
        category,
    ):

        run_name = (
            self.selected_run.get()
        )

        if not run_name:

            messagebox.showwarning(
                "Test seçilmedi",
                "Önce bir test seç.",
            )

            return

        test_config = (
            self.get_run_test_config(
                run_name
            )
        )

        is_movie = (
            test_config.get(
                "test_type"
            )
            == "movie"
        )

        if is_movie:

            graph_map = {
                "ram":
                    "movie_ram_timeline.png",

                "process":
                    "movie_process_top_changes.png",

                "quality":
                    "movie_quality_components.png",
            }

        else:

            graph_map = {
                "ram":
                    "performance_ram_timeline.png",

                "process":
                    "process_video_change.png",

                "quality":
                    "quality_components.png",
            }

        filename = graph_map.get(
            category
        )

        if not filename:
            return

        self.select_graph(
            filename
        )


    def graph_title(
        self,
        filename,
    ):

        titles = {
            "performance_ram_timeline.png":
                "RAM Kullanım Zaman Grafiği",

            "performance_average_ram.png":
                "Senaryolara Göre Ortalama RAM",

            "process_video_change.png":
                "Proses Bellek Değişimi",

            "memory_detail_changes.png":
                "Detaylı Bellek Değişimleri",

            "memory_detail_comparison.png":
                "Bellek Karşılaştırması",

            "quality_components.png":
                "Test Kalite Analizi",

            "movie_ram_timeline.png":
                "Film RAM Zaman Çizgisi",

            "movie_process_top_changes.png":
                "Film Proses RSS Değişimleri",

            "movie_quality_components.png":
                "Film Veri Kalitesi",
        }

        return titles.get(
            filename,
            "Performans Grafiği",
        )


    def select_graph(
        self,
        filename,
    ):

        filename = (
            self.resolve_graph_filename(
                filename
            )
        )

        self.current_graph_file = filename

        self.preview_title.configure(
            text=self.graph_title(filename)
        )

        self.load_graph_preview()


    def load_graph_preview(self):

        run_name = (
            self.selected_run.get()
        )

        if not run_name:
            self.preview_label.configure(
                image="",
                text="Önce bir test seç."
            )
            return

        test_config = (
            self.get_run_test_config(
                run_name
            )
        )

        if (
            test_config.get(
                "test_type"
            )
            == "movie"
        ):

            movie_graph_map = {
                "performance_ram_timeline.png":
                    "movie_ram_timeline.png",

                "performance_average_ram.png":
                    "movie_ram_timeline.png",

                "process_video_change.png":
                    "movie_process_top_changes.png",

                "memory_detail_changes.png":
                    "movie_ram_timeline.png",

                "memory_detail_comparison.png":
                    "movie_ram_timeline.png",
            }

            self.current_graph_file = (
                movie_graph_map.get(
                    self.current_graph_file,
                    self.current_graph_file,
                )
            )

            allowed_movie_graphs = {
                "movie_ram_timeline.png",
                "movie_process_top_changes.png",
                "movie_quality_components.png",
                "quality_components.png",
            }

            if (
                self.current_graph_file
                not in allowed_movie_graphs
            ):

                self.current_graph_file = (
                    "movie_ram_timeline.png"
                )

        else:

            if self.current_graph_file in {
                "movie_ram_timeline.png",
                "movie_process_top_changes.png",
                "movie_quality_components.png",
            }:

                self.current_graph_file = (
                    "performance_ram_timeline.png"
                )

        self.preview_title.configure(
            text=self.graph_title(
                self.current_graph_file
            )
        )

        file_path = (
            REPORT_RUNS_DIR
            / run_name
            / self.current_graph_file
        )

        if not file_path.exists():

            self.preview_original_image = None
            self.preview_tk_image = None

            self.preview_label.configure(
                image="",
                text=(
                    "Bu test için grafik "
                    "bulunamadı."
                ),
            )

            return

        try:

            self.preview_original_image = (
                Image.open(
                    file_path
                ).copy()
            )

        except Exception as error:

            self.preview_original_image = None

            self.preview_label.configure(
                image="",
                text=f"Grafik açılamadı:\n{error}",
            )

            return

        self.render_graph_preview()


    def schedule_preview_resize(
        self,
        event=None,
    ):

        if self.preview_resize_job is not None:

            self.root.after_cancel(
                self.preview_resize_job
            )

        self.preview_resize_job = (
            self.root.after(
                80,
                self.render_graph_preview,
            )
        )


    def render_graph_preview(self):

        self.preview_resize_job = None

        if self.preview_original_image is None:
            return

        available_width = (
            self.preview_area.winfo_width()
            - 30
        )

        available_height = (
            self.preview_area.winfo_height()
            - 30
        )

        if (
            available_width <= 50
            or available_height <= 50
        ):
            return

        image_width, image_height = (
            self.preview_original_image.size
        )

        scale = min(
            available_width / image_width,
            available_height / image_height,
        )

        new_width = max(
            1,
            int(image_width * scale),
        )

        new_height = max(
            1,
            int(image_height * scale),
        )

        resized = (
            self.preview_original_image.resize(
                (
                    new_width,
                    new_height,
                ),
                Image.Resampling.BILINEAR,
            )
        )

        self.preview_tk_image = (
            ImageTk.PhotoImage(
                resized
            )
        )

        self.preview_label.configure(
            image=self.preview_tk_image,
            text="",
        )


    def open_current_graph_fullscreen(self):

        self.show_graph(
            self.current_graph_file
        )

    def show_graph(
        self,
        filename,
    ):

        report_dir = self.selected_report_dir()

        if report_dir is None:
            return

        file_path = report_dir / filename

        if not file_path.exists():
            messagebox.showerror(
                "Grafik bulunamadı",
                f"Bu test için grafik bulunamadı:\n\n{filename}",
            )
            return

        window = tk.Toplevel(self.root)

        window.title(
            f"{self.selected_run.get()} - Grafik"
        )

        window.geometry("1050x700")
        window.minsize(700, 500)
        window.configure(bg=BG)

        # Üst başlık
        header = tk.Frame(
            window,
            bg=SIDEBAR,
            height=65,
        )

        header.pack(fill="x")
        header.pack_propagate(False)

        title_map = {
            "performance_ram_timeline.png":
                "RAM Kullanım Zaman Grafiği",

            "performance_average_ram.png":
                "Senaryolara Göre Ortalama RAM",

            "process_video_change.png":
                "Proses Bellek Değişimi",

            "memory_detail_changes.png":
                "Detaylı Bellek Değişimleri",

            "memory_detail_comparison.png":
                "Bellek Karşılaştırması",

            "quality_components.png":
                "Test Kalite Analizi",

            "movie_ram_timeline.png":
                "Film RAM Zaman Çizgisi",

            "movie_process_top_changes.png":
                "Film Proses RSS Değişimleri",

            "movie_quality_components.png":
                "Film Veri Kalitesi",
        }

        graph_title = title_map.get(
            filename,
            "Performans Grafiği",
        )

        tk.Label(
            header,
            text=graph_title,
            bg=SIDEBAR,
            fg=TEXT,
            font=("DejaVu Sans", 14, "bold"),
        ).pack(
            side="left",
            padx=22,
            pady=18,
        )

        tk.Label(
            header,
            text=self.selected_run.get(),
            bg=SIDEBAR,
            fg=TEXT_SECONDARY,
            font=("DejaVu Sans", 9),
        ).pack(
            side="right",
            padx=22,
        )

        # Grafik alanı
        graph_area = tk.Frame(
            window,
            bg=BG,
        )

        graph_area.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=20,
        )

        image_label = tk.Label(
            graph_area,
            bg=BG,
            bd=0,
        )

        image_label.pack(
            fill="both",
            expand=True,
        )

        try:
            original_image = Image.open(
                file_path
            )

        except Exception as error:
            window.destroy()

            messagebox.showerror(
                "Grafik açılamadı",
                str(error),
            )
            return

        resize_job = None

        def render_image():
            nonlocal resize_job

            resize_job = None

            available_width = (
                graph_area.winfo_width() - 30
            )

            available_height = (
                graph_area.winfo_height() - 30
            )

            if (
                available_width <= 50
                or available_height <= 50
            ):
                return

            image_width, image_height = (
                original_image.size
            )

            scale = min(
                available_width / image_width,
                available_height / image_height,
            )

            new_width = max(
                1,
                int(image_width * scale),
            )

            new_height = max(
                1,
                int(image_height * scale),
            )

            resized_image = (
                original_image.resize(
                    (
                        new_width,
                        new_height,
                    ),
                    Image.Resampling.LANCZOS,
                )
            )

            tk_image = ImageTk.PhotoImage(
                resized_image
            )

            image_label.configure(
                image=tk_image
            )

            image_label.image = tk_image

        def resize_image(event=None):
            nonlocal resize_job

            if resize_job is not None:
                window.after_cancel(
                    resize_job
                )

            resize_job = window.after(
                80,
                render_image,
            )

        graph_area.bind(
            "<Configure>",
            resize_image,
        )

        window.after(
            100,
            render_image,
        )

    def open_html_report(self):

        report_dir = (
            self.selected_report_dir()
        )

        if report_dir is None:
            return

        report_file = (
            report_dir
            / "smart_tv_performance_report.html"
        )

        if not report_file.exists():

            messagebox.showerror(
                "Rapor bulunamadı",
                (
                    "Bu test için HTML "
                    "raporu bulunamadı."
                ),
            )

            return

        webbrowser.open(
            report_file.resolve().as_uri()
        )

    # ========================================================
    # RAPOR KLASÖRÜ
    # ========================================================

    def open_report_folder(self):

        report_dir = (
            self.selected_report_dir()
        )

        if report_dir is None:
            return

        if not report_dir.exists():

            messagebox.showerror(
                "Klasör bulunamadı",
                "Rapor klasörü bulunamadı.",
            )

            return

        if shutil.which("xdg-open"):

            subprocess.Popen(
                [
                    "xdg-open",
                    str(report_dir),
                ]
            )

    # ========================================================
    # OTOMATİK BULGULAR
    # ========================================================

    def update_auto_findings(
        self,
    ):

        if not hasattr(
            self,
            "auto_findings_var",
        ):
            return

        run_name = (
            self.selected_run.get()
        )

        if not run_name:

            self.auto_findings_var.set(
                (
                    "Test seçildiğinde otomatik "
                    "bulgular burada gösterilir."
                )
            )

            return

        report_dir = (
            REPORT_RUNS_DIR
            / run_name
        )

        test_config = (
            self.get_run_test_config(
                run_name
            )
        )

        is_movie = (
            test_config.get(
                "test_type"
            )
            == "movie"
        )

        if is_movie:

            finding_files = [
                report_dir
                / "movie_findings.txt"
            ]

        else:

            finding_files = [
                report_dir
                / "performance_findings.txt",

                report_dir
                / "process_findings.txt",

                report_dir
                / "memory_detail_findings.txt",
            ]

        items = []

        for finding_file in finding_files:

            if not finding_file.exists():
                continue

            try:

                content = (
                    finding_file.read_text(
                        encoding="utf-8",
                        errors="ignore",
                    )
                )

            except OSError:
                continue

            for line in content.splitlines():

                item = line.strip()

                if not item:
                    continue

                if item.startswith(
                    "- "
                ):
                    item = item[2:]

                if item:
                    items.append(
                        item
                    )

        if not items:

            self.auto_findings_var.set(
                (
                    "Bu test için henüz otomatik "
                    "analiz bulgusu oluşturulmamış."
                )
            )

            return

        selected = []

        if is_movie:

            # Film testinde ana sonucu temsil eden
            # dört farklı bulgu seçilir.
            priorities = [
                (
                    "belirgin bir artış "
                    "tespit edildi"
                ),
                (
                    "en belirgin proses "
                    "rss artışı"
                ),
                (
                    "ağırlıklı olarak"
                ),
                (
                    "sürekli yükselen "
                    "belirgin bir ram eğilimi"
                ),
            ]

            lowered_items = [
                item.lower()
                for item in items
            ]

            for keyword in priorities:

                for index, lowered in enumerate(
                    lowered_items
                ):

                    if (
                        keyword in lowered
                        and items[index]
                        not in selected
                    ):

                        selected.append(
                            items[index]
                        )

                        break

        # Aranan özel film bulguları bulunamazsa veya
        # standart test ise ilk anlamlı maddeleri kullan.
        for item in items:

            if len(selected) >= 4:
                break

            if item not in selected:
                selected.append(
                    item
                )

        selected = selected[:4]

        display_text = "\n".join(
            f"• {item}"
            for item in selected
        )

        self.auto_findings_var.set(
            display_text
        )


    # ========================================================
    # BULGULAR
    # ========================================================

    def show_findings(self):

        report_dir = (
            self.selected_report_dir()
        )

        if report_dir is None:
            return

        test_config = (
            self.get_run_test_config(
                self.selected_run.get()
            )
        )

        if (
            test_config.get(
                "test_type"
            )
            == "movie"
        ):

            files = [
                (
                    "Film Performans Analizi",
                    "movie_findings.txt",
                ),
                (
                    "Veri Kalitesi",
                    "quality_report.txt",
                ),
            ]

        else:

            files = [
                (
                    "Sistem Performansı",
                    "performance_findings.txt",
                ),
                (
                    "Proses Analizi",
                    "process_findings.txt",
                ),
                (
                    "Detaylı Bellek Analizi",
                    "memory_detail_findings.txt",
                ),
                (
                    "Veri Kalitesi",
                    "quality_report.txt",
                ),
            ]

        sections = []

        for title, filename in files:

            path = (
                report_dir
                / filename
            )

            if not path.exists():
                continue

            content = path.read_text(
                encoding="utf-8",
                errors="ignore",
            ).strip()

            sections.append(
                f"{title}\n\n"
                f"{content}"
            )

        if not sections:

            messagebox.showwarning(
                "Bulgu bulunamadı",
                "Analiz bulgusu bulunamadı.",
            )

            return

        window = tk.Toplevel(
            self.root
        )

        window.title(
            "Analiz Bulguları"
        )

        window.geometry(
            "850x650"
        )

        window.configure(
            bg=BG
        )

        tk.Label(
            window,
            text="Analiz Bulguları",
            bg=BG,
            fg=TEXT,
            font=(
                "DejaVu Sans",
                18,
                "bold",
            ),
        ).pack(
            anchor="w",
            padx=25,
            pady=(22, 5),
        )

        tk.Label(
            window,
            text=self.selected_run.get(),
            bg=BG,
            fg=TEXT_SECONDARY,
            font=(
                "DejaVu Sans",
                9,
            ),
        ).pack(
            anchor="w",
            padx=25,
            pady=(0, 15),
        )

        text = tk.Text(
            window,
            bg=CARD,
            fg=TEXT,
            insertbackground=TEXT,
            selectbackground=ACCENT,
            relief="flat",
            wrap="word",
            padx=20,
            pady=20,
            font=(
                "DejaVu Sans",
                10,
            ),
        )

        text.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=(0, 25),
        )

        text.insert(
            "1.0",
            "\n\n"
            + (
                "\n\n"
                + "─" * 65
                + "\n\n"
            ).join(
                sections
            ),
        )

        text.configure(
            state="disabled"
        )


def main():

    root = tk.Tk()

    SmartTVAnalyzerGUI(
        root
    )

    root.mainloop()


if __name__ == "__main__":
    main()
