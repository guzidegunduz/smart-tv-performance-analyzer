from __future__ import annotations

import argparse
from getpass import getpass
import csv
import json
import os
import re
import select
import subprocess
import sys
import termios
import time

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
TV_ANALYZER = PROJECT_DIR / "scripts" / "tv_analyzer.py"


SYSTEM_COLUMNS = [
    "timestamp",
    "phase",
    "mem_total_kb",
    "mem_free_kb",
    "mem_available_kb",
    "mem_used_kb",
    "buffers_kb",
    "cached_kb",
    "load_1m",
    "load_5m",
    "load_15m",
]

PROCESS_COLUMNS = [
    "timestamp",
    "phase",
    "pid",
    "process_name",
    "rss_kb",
]

MEMORY_DETAIL_COLUMNS = [
    "timestamp",
    "phase",
    "mem_free_kb",
    "mem_available_kb",
    "cached_kb",
    "unevictable_kb",
    "swap_free_kb",
    "anon_pages_kb",
    "mapped_kb",
    "shmem_kb",
    "slab_kb",
    "sreclaimable_kb",
    "sunreclaim_kb",
    "vmalloc_used_kb",
]

PERF_PATTERN = re.compile(
    r"PERFCSV,"
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}_\d{2}:\d{2}:\d{2}),"
    r"(?P<phase>[A-Za-z0-9_-]+),"
    r"(?P<mem_total_kb>\d+),"
    r"(?P<mem_free_kb>\d+),"
    r"(?P<mem_available_kb>\d+),"
    r"(?P<mem_used_kb>\d+),"
    r"(?P<buffers_kb>\d+),"
    r"(?P<cached_kb>\d+),"
    r"(?P<load_1m>-?\d+(?:\.\d+)?),"
    r"(?P<load_5m>-?\d+(?:\.\d+)?),"
    r"(?P<load_15m>-?\d+(?:\.\d+)?)"
)

PROCESS_PATTERN = re.compile(
    r"PROCCSV,"
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}_\d{2}:\d{2}:\d{2}),"
    r"(?P<phase>[A-Za-z0-9_-]+),"
    r"(?P<pid>\d+),"
    r"(?P<process_name>[A-Za-z0-9_.:+-]+),"
    r"(?P<rss_kb>\d+)"
)

MEMORY_DETAIL_PATTERN = re.compile(
    r"DETAILCSV,"
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}_\d{2}:\d{2}:\d{2}),"
    r"(?P<phase>[A-Za-z0-9_-]+),"
    r"(?P<mem_free_kb>\d+),"
    r"(?P<mem_available_kb>\d+),"
    r"(?P<cached_kb>\d+),"
    r"(?P<unevictable_kb>\d+),"
    r"(?P<swap_free_kb>\d+),"
    r"(?P<anon_pages_kb>\d+),"
    r"(?P<mapped_kb>\d+),"
    r"(?P<shmem_kb>\d+),"
    r"(?P<slab_kb>\d+),"
    r"(?P<sreclaimable_kb>\d+),"
    r"(?P<sunreclaim_kb>\d+),"
    r"(?P<vmalloc_used_kb>\d+)"
)

@dataclass(frozen=True)
class TestPhase:
    name: str
    sample_count: int
    instruction: str


TEST_PHASES = [
    TestPhase(
        name="idle",
        sample_count=12,
        instruction=(
            "TV'yi açık ve sabit bırak. "
            "Kumandaya dokunma."
        ),
    ),
    TestPhase(
        name="home_screen",
        sample_count=12,
        instruction=(
            "Ana ekrana geç. Ölçüm sırasında "
            "menüler ve uygulamalar arasında gezin."
        ),
    ),
    TestPhase(
        name="browser",
        sample_count=12,
        instruction=(
            "Browser'ı aç. Ölçüm sırasında "
            "browser içinde gezin."
        ),
    ),
    TestPhase(
        name="video_playback",
        sample_count=36,
        instruction=(
            "Videoyu başlat ve oynadığından emin ol. "
            "Ölçüm boyunca videoyu oynat."
        ),
    ),
    TestPhase(
        name="after_video",
        sample_count=12,
        instruction=(
            "Videoyu tamamen kapatıp ana ekrana dön. "
            "20-30 saniye bekledikten sonra Enter'a bas."
        ),
    ),
]


QUICK_TEST_PHASES = [
    TestPhase(
        name="test",
        sample_count=3,
        instruction=(
            "Bu yalnızca seri bağlantı otomasyonunu "
            "kontrol eden 3 ölçümlük kısa testtir."
        ),
    ),
]


MOVIE_BASELINE_PHASE = TestPhase(
    name="movie_baseline",
    sample_count=12,
    instruction=(
        "Film başlamadan önce TV'yi ana ekranda "
        "sabit bırak. Hazır olduğunda Enter'a bas."
    ),
)

MOVIE_AFTER_PHASE = TestPhase(
    name="after_movie",
    sample_count=12,
    instruction=(
        "Filmi tamamen kapatıp ana ekrana dön. "
        "20-30 saniye bekledikten sonra Enter'a bas."
    ),
)



# ============================================================
# OTOMATİK FİLM EVENT ALGILAMA
# ============================================================

# Film başladığında / durduğunda TV'nin seri loguna yazdığı olay metinleri.
# Cihaza göre değiştiği için ortam değişkeniyle ayarlanabilir.
MOVIE_PLAYING_KEYWORD = os.environ.get(
    "TV_MOVIE_PLAYING_KEYWORD",
    "video_playing",
)
MOVIE_STOPPED_KEYWORD = os.environ.get(
    "TV_MOVIE_STOPPED_KEYWORD",
    "video_stopped",
)

MOVIE_START_CONFIRM_SECONDS = 30
MOVIE_START_WAIT_TIMEOUT_SECONDS = 30 * 60
MOVIE_MAX_RUNTIME_SECONDS = 6 * 60 * 60

MOVIE_EVENT_STATE = {
    "active": False,
}


def read_and_log_serial(
    connection,
    raw_log_file,
    timeout=0.25,
):

    chunk = connection.read(
        timeout=timeout
    )

    if not chunk:
        return ""

    decoded = chunk.decode(
        "utf-8",
        errors="ignore",
    )

    raw_log_file.write(decoded)
    raw_log_file.flush()

    return decoded


def wait_for_movie_start(
    connection,
    raw_log_file,
    stop_file,
):

    print(
        "\nFilm başlangıcı otomatik "
        "olarak bekleniyor..."
    )

    print(
        "Keyword: "
        f"{MOVIE_PLAYING_KEYWORD}"
    )

    deadline = (
        time.monotonic()
        + MOVIE_START_WAIT_TIMEOUT_SECONDS
    )

    candidate_start = None
    candidate_at = None
    buffer = ""

    while True:

        if stop_requested(stop_file):

            clear_stop_request(
                stop_file
            )

            raise TestCancelled()

        if time.monotonic() >= deadline:

            raise RuntimeError(
                "Film başlangıcı zaman aşımına "
                "uğradı."
            )

        decoded = read_and_log_serial(
            connection,
            raw_log_file,
            timeout=0.25,
        )

        if decoded:

            buffer = (
                buffer
                + decoded.lower()
            )[-8000:]

        if candidate_start is None:

            position = buffer.find(
                MOVIE_PLAYING_KEYWORD
            )

            if position == -1:
                continue

            candidate_start = (
                time.monotonic()
            )

            candidate_at = (
                datetime.now().isoformat(
                    timespec="seconds"
                )
            )

            buffer = buffer[
                position
                + len(
                    MOVIE_PLAYING_KEYWORD
                ):
            ]

            print(
                "\nPLAYING adayı algılandı."
            )

            print(
                f"{MOVIE_START_CONFIRM_SECONDS} "
                "saniye doğrulanıyor..."
            )

            continue

        elapsed = (
            time.monotonic()
            - candidate_start
        )

        if MOVIE_STOPPED_KEYWORD in buffer:

            if (
                elapsed
                < MOVIE_START_CONFIRM_SECONDS
            ):

                print(
                    "\nKısa PLAYING → STOPPED "
                    "geçişi elendi."
                )

                candidate_start = None
                candidate_at = None
                buffer = ""

                continue

            return {
                "start_monotonic": (
                    candidate_start
                ),
                "start_at": candidate_at,
                "already_stopped": True,
                "stop_monotonic": (
                    time.monotonic()
                ),
                "stop_at": (
                    datetime.now().isoformat(
                        timespec="seconds"
                    )
                ),
            }

        if (
            elapsed
            >= MOVIE_START_CONFIRM_SECONDS
        ):

            print(
                "\nFILM_EVENT: PLAYING "
                "doğrulandı."
            )

            return {
                "start_monotonic": (
                    candidate_start
                ),
                "start_at": candidate_at,
                "already_stopped": False,
                "stop_monotonic": None,
                "stop_at": None,
            }


def scan_movie_stop(
    raw_log_path,
    offset,
    tail,
):

    raw_log_path = Path(
        raw_log_path
    )

    try:

        with raw_log_path.open(
            "rb"
        ) as file:

            file.seek(offset)

            data = file.read()

            new_offset = (
                file.tell()
            )

    except OSError:

        return (
            False,
            offset,
            tail,
        )

    decoded = data.decode(
        "utf-8",
        errors="ignore",
    )

    combined = (
        tail
        + decoded
    ).lower()

    found = (
        MOVIE_STOPPED_KEYWORD
        in combined
    )

    new_tail = combined[-256:]

    return (
        found,
        new_offset,
        new_tail,
    )


BAUD_RATES = {
    9600: termios.B9600,
    19200: termios.B19200,
    38400: termios.B38400,
    57600: termios.B57600,
    115200: termios.B115200,
}


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Smart TV performans senaryolarını seri port "
            "üzerinden yarı otomatik çalıştırır."
        )
    )

    parser.add_argument(
        "--port",
        default="/dev/serial/by-id/usb-FTDI_Dual_RS232-if01-port0",
        help="TV seri portu.",
    )

    parser.add_argument(
        "--baud",
        type=int,
        default=115200,
        help="Seri bağlantı baud hızı.",
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Ölçümler arasındaki saniye.",
    )

    parser.add_argument(
        "--run-name",
        help="Test koşusunun adı.",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="TV'ye bağlanmadan test planını gösterir.",
    )

    parser.add_argument(
        "--quick-check",
        action="store_true",
        help="Yalnızca 3 ölçümlük bağlantı testi yapar.",
    )

    parser.add_argument(
        "--movie-test",
        action="store_true",
        help="Uzun süreli film performans testini çalıştırır.",
    )


    parser.add_argument(
        "--movie-snapshot-interval-minutes",
        type=int,
        default=5,
        help="Film sırasında snapshot aralığı (dakika).",
    )

    parser.add_argument(
        "--skip-analysis",
        action="store_true",
        help="Test sonunda analiz çalıştırmaz.",
    )

    parser.add_argument(
        "--browser-command",
        help="TV'de browser'ı açan komut.",
    )

    parser.add_argument(
        "--browser-wait",
        type=int,
        default=8,
        help="Browser komutu gönderildikten sonra beklenecek saniye.",
    )

    return parser.parse_args()


class SerialConnection:
    def __init__(
        self,
        port: str,
        baud: int,
    ) -> None:
        if baud not in BAUD_RATES:
            raise RuntimeError(
                f"Desteklenmeyen baud hızı: {baud}"
            )

        try:
            self.fd = os.open(
                port,
                os.O_RDWR
                | os.O_NOCTTY
                | os.O_NONBLOCK,
            )
        except OSError as error:
            raise RuntimeError(
                f"Seri port açılamadı: {port}\n"
                "Picocom açıksa tamamen kapat.\n"
                f"Ayrıntı: {error}"
            ) from error

        try:
            self._configure(BAUD_RATES[baud])
            os.set_blocking(self.fd, True)

        except Exception:
            os.close(self.fd)
            raise

    def _configure(
        self,
        baud_constant: int,
    ) -> None:
        attrs = termios.tcgetattr(self.fd)

        # Input flags
        attrs[0] = 0

        # Output flags
        attrs[1] = 0

        # Control flags: 8N1, local, receiver enabled
        control_flags = (
            termios.CLOCAL
            | termios.CREAD
            | termios.CS8
        )

        if hasattr(termios, "CRTSCTS"):
            control_flags &= ~termios.CRTSCTS

        control_flags &= ~termios.PARENB
        control_flags &= ~termios.CSTOPB

        attrs[2] = control_flags

        # Local flags: raw mode
        attrs[3] = 0

        # Input/output baud
        attrs[4] = baud_constant
        attrs[5] = baud_constant

        # VMIN / VTIME
        attrs[6][termios.VMIN] = 0
        attrs[6][termios.VTIME] = 0

        termios.tcsetattr(
            self.fd,
            termios.TCSANOW,
            attrs,
        )

        termios.tcflush(
            self.fd,
            termios.TCIOFLUSH,
        )

    def flush_input(self) -> None:

        # Film eventi takip edilirken input
        # buffer'ını temizlemek PLAYING/STOPPED
        # mesajını kaybettirebilir.
        if MOVIE_EVENT_STATE.get(
            "active",
            False,
        ):
            return

        termios.tcflush(
            self.fd,
            termios.TCIFLUSH,
        )

    def write(self, data: bytes) -> None:
        position = 0

        while position < len(data):
            written = os.write(
                self.fd,
                data[position:position + 64],
            )

            position += written

            # Uzun komutu TV'ye biraz kontrollü gönder.
            time.sleep(0.005)

        termios.tcdrain(self.fd)

    def send_command(
        self,
        command: str,
    ) -> None:
        # Önce mevcut satırdan ayır.
        self.write(b"\r")
        time.sleep(0.2)

        self.write(
            command.encode("utf-8") + b"\r"
        )

    def read(
        self,
        timeout: float = 0.25,
    ) -> bytes:
        readable, _, _ = select.select(
            [self.fd],
            [],
            [],
            timeout,
        )

        if not readable:
            return b""

        try:
            return os.read(
                self.fd,
                4096,
            )
        except BlockingIOError:
            return b""

    def close(self) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def build_tv_command(
    phase: str,
    sample_count: int,
    interval: int,
) -> str:
    return (
        f"PHASE={phase}; "
        f"N={sample_count}; "
        "i=0; "
        'while [ "$i" -lt "$N" ]; do '
        "TS=$(date '+%Y-%m-%d_%H:%M:%S'); "
        "MEM=$(awk '"
        "/^MemTotal:/ {t=$2} "
        "/^MemFree:/ {f=$2} "
        "/^MemAvailable:/ {a=$2} "
        "/^Buffers:/ {b=$2} "
        "/^Cached:/ {c=$2} "
        "END {"
        "u=t-a; "
        'printf "%d,%d,%d,%d,%d,%d",'
        "t,f,a,u,b,c"
        "}' /proc/meminfo); "
        "LOAD=$(awk '"
        '{printf "%s,%s,%s",$1,$2,$3}'
        "' /proc/loadavg); "
        'echo "PERFCSV,$TS,$PHASE,$MEM,$LOAD"; '
        "i=$((i+1)); "
        'if [ "$i" -lt "$N" ]; then '
        f"sleep {interval}; "
        "fi; "
        "done"
 )

def build_process_command(
    phase: str,
) -> str:
    return (
        f"PHASE={phase}; "
        "TS=$(date '+%Y-%m-%d_%H:%M:%S'); "
        "for STATUS in /proc/[0-9]*/status; do "
        '[ -r "$STATUS" ] || continue; '
        'PID=${STATUS#/proc/}; '
        'PID=${PID%/status}; '
        'NAME=""; '
        'RSS=""; '
        'while read KEY VALUE REST; do '
        'case "$KEY" in '
        'Name:) NAME="$VALUE" ;; '
        'VmRSS:) RSS="$VALUE" ;; '
        'esac; '
        'done < "$STATUS" 2>/dev/null; '
        '[ -n "$RSS" ] && '
        'echo "PROCCSV,$TS,$PHASE,$PID,$NAME,$RSS"; '
        "done"
    )


def build_memory_detail_command(
    phase: str,
) -> str:
    return (
        f"PHASE={phase}; "
        "TS=$(date '+%Y-%m-%d_%H:%M:%S'); "
        'MEM_FREE=""; '
        'MEM_AVAILABLE=""; '
        'CACHED=""; '
        'UNEVICTABLE=""; '
        'SWAP_FREE=""; '
        'ANON_PAGES=""; '
        'MAPPED=""; '
        'SHMEM=""; '
        'SLAB=""; '
        'SRECLAIMABLE=""; '
        'SUNRECLAIM=""; '
        'VMALLOC_USED=""; '
        "while read KEY VALUE REST; do "
        'case "$KEY" in '
        'MemFree:) MEM_FREE="$VALUE" ;; '
        'MemAvailable:) MEM_AVAILABLE="$VALUE" ;; '
        'Cached:) CACHED="$VALUE" ;; '
        'Unevictable:) UNEVICTABLE="$VALUE" ;; '
        'SwapFree:) SWAP_FREE="$VALUE" ;; '
        'AnonPages:) ANON_PAGES="$VALUE" ;; '
        'Mapped:) MAPPED="$VALUE" ;; '
        'Shmem:) SHMEM="$VALUE" ;; '
        'Slab:) SLAB="$VALUE" ;; '
        'SReclaimable:) SRECLAIMABLE="$VALUE" ;; '
        'SUnreclaim:) SUNRECLAIM="$VALUE" ;; '
        'VmallocUsed:) VMALLOC_USED="$VALUE" ;; '
        "esac; "
        "done < /proc/meminfo; "
        'echo "DETAILCSV,$TS,$PHASE,'
        '$MEM_FREE,$MEM_AVAILABLE,$CACHED,'
        '$UNEVICTABLE,$SWAP_FREE,$ANON_PAGES,'
        '$MAPPED,$SHMEM,$SLAB,$SRECLAIMABLE,'
        '$SUNRECLAIM,$VMALLOC_USED"'
    )


def print_plan(
    phases: list[TestPhase],
    interval: int,
) -> None:
    print("\n=== TEST PLANI ===\n")

    total_seconds = 0

    for index, phase in enumerate(
        phases,
        start=1,
    ):
        duration = (
            phase.sample_count * interval
        )

        total_seconds += duration

        print(
            f"{index}. {phase.name:<16} "
            f"{phase.sample_count:>2} ölçüm "
            f"(~{duration} saniye)"
        )

    print(
        f"\nToplam ölçüm süresi: "
        f"~{total_seconds // 60} dk "
        f"{total_seconds % 60} sn"
    )



class TestCancelled(Exception):

    def __init__(
        self,
        partial_records=None,
    ):
        super().__init__(
            "Test kullanıcı tarafından durduruldu."
        )

        self.partial_records = (
            partial_records or []
        )


def stop_requested(
    stop_file: Path,
) -> bool:

    return stop_file.exists()


def clear_stop_request(
    stop_file: Path,
) -> None:

    try:
        stop_file.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass


def interrupt_tv_command(
    connection: SerialConnection,
) -> None:

    try:
        # TV shell'inde çalışan mevcut komuta Ctrl+C gönder.
        connection.write(
            b"\x03"
        )

        time.sleep(
            0.3
        )

        connection.flush_input()

    except Exception:
        # Durdurma sırasında seri port zaten kapanmışsa
        # ana iptal işlemini engelleme.
        pass


def wait_with_stop(
    seconds: float,
    stop_file: Path,
) -> None:

    deadline = (
        time.monotonic()
        + seconds
    )

    while time.monotonic() < deadline:

        if stop_requested(
            stop_file
        ):
            raise TestCancelled()

        remaining = (
            deadline
            - time.monotonic()
        )

        time.sleep(
            min(
                0.25,
                max(
                    0.0,
                    remaining,
                ),
            )
        )


def wait_for_enter_or_stop(
    stop_file: Path,
) -> None:

    print(
        "\nHazır olduğunda Enter'a bas...",
        end="",
        flush=True,
    )

    while True:

        if stop_requested(
            stop_file
        ):
            raise TestCancelled()

        readable, _, _ = select.select(
            [sys.stdin],
            [],
            [],
            0.25,
        )

        if readable:

            sys.stdin.readline()

            print()

            return


def collect_phase(
    connection: SerialConnection,
    phase: TestPhase,
    interval: int,
    raw_log_file,
    stop_file: Path,
    setup_command: str | None = None,
    setup_wait: int = 0,
) -> list[dict[str, str]]:

    print("\n" + "=" * 65)
    print(f"AŞAMA: {phase.name}")
    print("=" * 65)

    print(phase.instruction)

    wait_for_enter_or_stop(
        stop_file
    )

    if setup_command:
        print(f"\n{phase.name} hazırlanıyor...")

        connection.send_command(
            setup_command
        )

        print(
            f"Komut gönderildi. "
            f"{setup_wait} saniye bekleniyor..."
        )

        wait_with_stop(
            setup_wait,
            stop_file,
        )

    command = build_tv_command(
        phase=phase.name,
        sample_count=phase.sample_count,
        interval=interval,
    )
    connection.flush_input()
    connection.send_command(command)

    records: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    text_buffer = ""

    deadline = (
        time.monotonic()
        + phase.sample_count * interval
        + 90
    )

    while len(records) < phase.sample_count:

        if stop_requested(
            stop_file
        ):

            print(
                "\nDurdurma isteği alındı. "
                "TV ölçüm komutu sonlandırılıyor..."
            )

            interrupt_tv_command(
                connection
            )

            clear_stop_request(
                stop_file
            )

            raise TestCancelled(
                partial_records=records.copy()
            )

        if time.monotonic() > deadline:
            raise RuntimeError(
                f"{phase.name} zaman aşımına uğradı. "
                f"Alınan ölçüm: "
                f"{len(records)}/{phase.sample_count}"
            )

        chunk = connection.read()

        if not chunk:
            continue

        decoded = chunk.decode(
            "utf-8",
            errors="ignore",
        )

        raw_log_file.write(decoded)
        raw_log_file.flush()

        text_buffer += decoded

        while True:

            match = PERF_PATTERN.search(
                text_buffer
            )

            if match is None:
                if len(text_buffer) > 10000:
                    text_buffer = (
                        text_buffer[-5000:]
                    )

                break

            record = match.groupdict()

            text_buffer = (
                text_buffer[match.end():]
            )

            if record["phase"] != phase.name:
                continue

            key = (
                record["timestamp"],
                record["phase"],
            )

            if key in seen:
                continue

            seen.add(key)
            records.append(record)

            print(
                f"\rÖlçüm: "
                f"{len(records)}/"
                f"{phase.sample_count}",
                end="",
                flush=True,
            )

    print("\nAşama tamamlandı.")

    # TV shell'inin ölçüm komutundan tamamen çıkmasını bekle.
    time.sleep(1)
    connection.flush_input()

    return records

def collect_single_system_snapshot(
    connection: SerialConnection,
    phase_name: str,
    raw_log_file,
    stop_file: Path,
) -> list[dict[str, str]]:

    command = build_tv_command(
        phase=phase_name,
        sample_count=1,
        interval=1,
    )

    connection.flush_input()
    connection.send_command(command)

    buffer = ""
    deadline = time.monotonic() + 20

    while time.monotonic() < deadline:

        if stop_requested(stop_file):

            interrupt_tv_command(
                connection
            )

            clear_stop_request(
                stop_file
            )

            raise TestCancelled()

        chunk = connection.read(
            timeout=0.2
        )

        if not chunk:
            continue

        decoded = chunk.decode(
            "utf-8",
            errors="ignore",
        )

        raw_log_file.write(decoded)
        raw_log_file.flush()

        buffer += decoded

        match = PERF_PATTERN.search(
            buffer
        )

        if match is None:
            continue

        record = match.groupdict()

        if record["phase"] != phase_name:
            continue

        time.sleep(1)
        connection.flush_input()

        return [record]

    raise RuntimeError(
        f"{phase_name} sistem snapshotı alınamadı."
    )


def collect_process_snapshot(
    connection: SerialConnection,
    phase_name: str,
    raw_log_file,
) -> list[dict[str, str]]:

    command = build_process_command(
        phase_name
    )

    connection.flush_input()
    connection.send_command(command)

    records = []
    seen = set()
    buffer = ""

    deadline = time.monotonic() + 4

    while time.monotonic() < deadline:

        chunk = connection.read(
            timeout=0.2
        )

        if not chunk:
            continue

        decoded = chunk.decode(
            "utf-8",
            errors="ignore",
        )

        raw_log_file.write(decoded)
        raw_log_file.flush()

        buffer += decoded

    for match in PROCESS_PATTERN.finditer(
        buffer
    ):
        record = match.groupdict()

        if record["phase"] != phase_name:
            continue

        key = (
            record["timestamp"],
            record["pid"],
        )

        if key in seen:
            continue

        seen.add(key)
        records.append(record)

    print(
        f"Proses snapshot: "
        f"{len(records)} proses"
    )

    return records

def collect_memory_detail_snapshot(
    connection: SerialConnection,
    phase_name: str,
    raw_log_file,
) -> list[dict[str, str]]:
    """
    Ayrıntılı /proc/meminfo snapshotı alır.

    Seri hatta geçici komut/çıktı bozulması olması
    durumunda ölçüm bir kez daha denenir.
    """

    max_attempts = 2

    for attempt in range(
        1,
        max_attempts + 1,
    ):

        # Her denemede komutu yeniden oluştur.
        command = build_memory_detail_command(
            phase_name
        )

        connection.flush_input()

        connection.send_command(
            command
        )

        buffer = ""

        deadline = (
            time.monotonic()
            + 3
        )

        while time.monotonic() < deadline:

            chunk = connection.read(
                timeout=0.2
            )

            if not chunk:
                continue

            decoded = chunk.decode(
                "utf-8",
                errors="ignore",
            )

            raw_log_file.write(
                decoded
            )

            raw_log_file.flush()

            buffer += decoded

            match = (
                MEMORY_DETAIL_PATTERN.search(
                    buffer
                )
            )

            if match is None:
                continue

            record = match.groupdict()

            if (
                record["phase"]
                == phase_name
            ):

                if attempt == 1:

                    print(
                        "Detaylı bellek "
                        "snapshotı alındı."
                    )

                else:

                    print(
                        "Detaylı bellek snapshotı "
                        "tekrar denemede alındı."
                    )

                return [record]

        if attempt < max_attempts:

            print(
                "Uyarı: Detaylı bellek "
                "snapshotı ilk denemede "
                "alınamadı, tekrar deneniyor..."
            )

            time.sleep(0.3)

    print(
        "Uyarı: Detaylı bellek snapshotı "
        "2 denemede de alınamadı."
    )

    return []


def collect_phase_bundle(
    connection: SerialConnection,
    phase: TestPhase,
    interval: int,
    raw_log_file,
    stop_file: Path,
):

    phase_records = collect_phase(
        connection=connection,
        phase=phase,
        interval=interval,
        raw_log_file=raw_log_file,
        stop_file=stop_file,
    )

    if stop_requested(
        stop_file
    ):

        clear_stop_request(
            stop_file
        )

        raise TestCancelled(
            partial_records=phase_records
        )

    process_records = (
        collect_process_snapshot(
            connection=connection,
            phase_name=phase.name,
            raw_log_file=raw_log_file,
        )
    )

    memory_records = (
        collect_memory_detail_snapshot(
            connection=connection,
            phase_name=phase.name,
            raw_log_file=raw_log_file,
        )
    )

    return (
        phase_records,
        process_records,
        memory_records,
    )


def save_csv(
    records: list[dict[str, str]],
    output_file: Path,
) -> None:
    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with output_file.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=SYSTEM_COLUMNS,
        )

        writer.writeheader()
        writer.writerows(records)

def save_process_csv(
    records: list[dict[str, str]],
    output_file: Path,
) -> None:

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with output_file.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=PROCESS_COLUMNS,
        )

        writer.writeheader()
        writer.writerows(records)

def save_memory_detail_csv(
    records: list[dict[str, str]],
    output_file: Path,
) -> None:

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with output_file.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=MEMORY_DETAIL_COLUMNS,
        )

        writer.writeheader()
        writer.writerows(records)

def run_movie_analysis(
    system_input: Path,
    process_input: Path,
    detail_input: Path,
    metadata_input: Path,
    report_dir: Path,
    run_name: str,
) -> None:

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\n=== FİLM TESTİ ANALİZİ BAŞLATILIYOR ==="
    )

    command = [
        sys.executable,
        str(
            PROJECT_DIR
            / "scripts"
            / "movie_analyze.py"
        ),
        "--system-input",
        str(system_input),
        "--process-input",
        str(process_input),
        "--detail-input",
        str(detail_input),
        "--metadata-input",
        str(metadata_input),
        "--output-dir",
        str(report_dir),
        "--run-name",
        run_name,
    ]

    result = subprocess.run(
        command,
        cwd=PROJECT_DIR,
        check=False,
    )

    if result.returncode != 0:

        raise RuntimeError(
            "Film testi analizi başarısız oldu."
        )


def run_analysis(
    system_input: Path,
    process_input: Path,
    detail_input: Path,
    report_dir: Path,
    run_name: str,
) -> None:

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    commands = [
        [
            sys.executable,
            str(TV_ANALYZER),
            "system",
            "--input",
            str(system_input),
            "--output-dir",
            str(report_dir),
            "--prefix",
            "performance",
            "--title",
            f"Smart TV Performance Test - {run_name}",
        ],

        [
            sys.executable,
            str(TV_ANALYZER),
            "process",
            "--input",
            str(process_input),
            "--output-dir",
            str(report_dir),
            "--prefix",
            "process",
        ],

        [
            sys.executable,
            str(TV_ANALYZER),
            "detail",
            "--input",
            str(detail_input),
            "--output-dir",
            str(report_dir),
            "--prefix",
            "memory_detail",
        ],

        [
            sys.executable,
            str(TV_ANALYZER),
            "quality",
            "--input",
            str(system_input),
            "--output-dir",
            str(report_dir),
            "--prefix",
            "quality",
        ],
    ]

    print(
        "\n=== OTOMATİK ANALİZ BAŞLATILIYOR ==="
    )

    for command in commands:

        result = subprocess.run(
            command,
            cwd=PROJECT_DIR,
            check=False,
        )

        if result.returncode != 0:
            print(
                "\nUyarı: Analizlerden biri "
                "başarısız oldu."
            )

    print(
        "\n=== HTML RAPOR OLUŞTURULUYOR ==="
    )

    report_command = [
        sys.executable,
        str(TV_ANALYZER),
        "report",
        "--report-dir",
        str(report_dir),
        "--output-name",
        "smart_tv_performance_report.html",
    ]

    result = subprocess.run(
        report_command,
        cwd=PROJECT_DIR,
        check=False,
    )

    if result.returncode != 0:
        print(
            "Uyarı: HTML rapor oluşturulamadı."
        )

def main() -> None:
    arguments = parse_arguments()

    if arguments.interval < 1:
        raise RuntimeError(
            "Ölçüm aralığı en az 1 saniye olmalıdır."
        )

    movie_snapshot_count = 0
    movie_snapshot_interval_seconds = 0

    if arguments.movie_test:

        if arguments.quick_check:

            raise RuntimeError(
                "--movie-test ve --quick-check "
                "aynı anda kullanılamaz."
            )

        if (
            arguments.movie_snapshot_interval_minutes
            < 1
        ):

            raise RuntimeError(
                "Film snapshot aralığı en az "
                "1 dakika olmalıdır."
            )

        movie_snapshot_interval_seconds = (
            arguments.movie_snapshot_interval_minutes
            * 60
        )

        phases = [
            MOVIE_BASELINE_PHASE,
            MOVIE_AFTER_PHASE,
        ]

        print(
            "\n"
            + "=" * 65
        )

        print(
            "UZUN SÜRELİ FİLM TESTİ PLANI"
        )

        print(
            "=" * 65
        )

        print(
            "Başlangıç ölçümü : "
            "12 ölçüm"
        )

        print(
            "Film süresi       : "
            "Otomatik algılanacak"
        )

        print(
            "Başlangıç eventi  : "
            f"{MOVIE_PLAYING_KEYWORD}"
        )

        print(
            "Bitiş eventi      : "
            f"{MOVIE_STOPPED_KEYWORD}"
        )

        print(
            "Snapshot aralığı  : "
            f"{arguments.movie_snapshot_interval_minutes} dk"
        )

        print(
            "Film snapshot     : "
            "Film bitene kadar otomatik"
        )

        print(
            "Film sonrası      : "
            "12 ölçüm"
        )

    else:

        phases = (
            QUICK_TEST_PHASES
            if arguments.quick_check
            else TEST_PHASES
        )

        print_plan(
            phases=phases,
            interval=arguments.interval,
        )

    if arguments.dry_run:
        print(
            "\nDry-run tamamlandı. "
            "TV'ye bağlanılmadı."
        )
        return

    run_name = (
        arguments.run_name
        or datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )
    )

    if arguments.quick_check:
        run_name = f"{run_name}_quick"

    run_dir = (
        PROJECT_DIR
        / "data"
        / "runs"
        / run_name
    )

    report_dir = (
        PROJECT_DIR
        / "reports"
        / "runs"
        / run_name
    )

    raw_log_path = (
        run_dir / "raw_serial.log"
    )

    csv_path = (
        run_dir / "system_scenarios.csv"
    )

    process_csv_path = (
        run_dir / "process_snapshots.csv"
    )

    memory_detail_csv_path = (
        run_dir / "memory_detail.csv"
    )

    run_dir.mkdir(
        parents=True,
        exist_ok=True,
    )


    metadata_path = (
        run_dir / "run_metadata.json"
    )

    if arguments.movie_test:

        expected_phase_samples = {
            "movie_baseline": 12,
            "movie_playback": 0,
            "after_movie": 12,
        }

        metadata = {
            "test_type": "movie",
            "created_at": (
                datetime.now().isoformat(
                    timespec="seconds"
                )
            ),
            "movie_detection": "automatic",
            "movie_start_keyword": (
                MOVIE_PLAYING_KEYWORD
            ),
            "movie_end_keyword": (
                MOVIE_STOPPED_KEYWORD
            ),
            "movie_start_confirmation_seconds": (
                MOVIE_START_CONFIRM_SECONDS
            ),
            "movie_start_detected_at": None,
            "movie_end_detected_at": None,
            "actual_movie_duration_seconds": None,
            "movie_duration_minutes": None,
            "movie_snapshot_count": 0,
            "snapshot_interval_minutes": (
                arguments.movie_snapshot_interval_minutes
            ),
            "measurement_interval_seconds": (
                arguments.interval
            ),
            "expected_phase_samples": (
                expected_phase_samples
            ),
            "total_expected_samples": 24,
        }

    elif arguments.quick_check:

        metadata = {
            "test_type": "quick",
            "created_at": (
                datetime.now().isoformat(
                    timespec="seconds"
                )
            ),
            "expected_phase_samples": {
                phase.name: phase.sample_count
                for phase in QUICK_TEST_PHASES
            },
            "total_expected_samples": sum(
                phase.sample_count
                for phase in QUICK_TEST_PHASES
            ),
        }

    else:

        metadata = {
            "test_type": "standard",
            "created_at": (
                datetime.now().isoformat(
                    timespec="seconds"
                )
            ),
            "expected_phase_samples": {
                phase.name: phase.sample_count
                for phase in TEST_PHASES
            },
            "total_expected_samples": sum(
                phase.sample_count
                for phase in TEST_PHASES
            ),
        }

    metadata_path.write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    gui_status_dir = (
        PROJECT_DIR
        / ".gui_status"
    )

    gui_status_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    stop_file = (
        gui_status_dir
        / f"{run_name}.stop"
    )

    # Aynı isimli eski bir testten kalan stop isteğini temizle.
    clear_stop_request(
        stop_file
    )

    print(
        "\nÖNEMLİ: Picocom kapalı olmalı."
    )

    connection = SerialConnection(
        port=arguments.port,
        baud=arguments.baud,
    )

    all_records: list[dict[str, str]] = []
    all_process_records: list[dict[str, str]] = []
    all_memory_detail_records: list[dict[str, str]] = []

    try:
        with raw_log_path.open(
            "w",
            encoding="utf-8",
        ) as raw_log_file:

            if arguments.movie_test:

                # ==========================================
                # 1. FILM ÖNCESİ BASELINE
                # ==========================================

                (
                    phase_records,
                    process_records,
                    memory_detail_records,
                ) = collect_phase_bundle(
                    connection=connection,
                    phase=MOVIE_BASELINE_PHASE,
                    interval=arguments.interval,
                    raw_log_file=raw_log_file,
                    stop_file=stop_file,
                )

                all_records.extend(
                    phase_records
                )

                all_process_records.extend(
                    process_records
                )

                all_memory_detail_records.extend(
                    memory_detail_records
                )

                save_csv(
                    records=all_records,
                    output_file=csv_path,
                )

                save_process_csv(
                    records=all_process_records,
                    output_file=process_csv_path,
                )

                save_memory_detail_csv(
                    records=all_memory_detail_records,
                    output_file=memory_detail_csv_path,
                )

                # ==========================================
                # BROWSER'I GÜVENLİ ŞEKİLDE AÇ
                # ==========================================

                print(
                    "\n"
                    + "=" * 65
                )

                print(
                    "BROWSER HAZIRLIĞI"
                )

                print(
                    "=" * 65
                )

                print(
                    "\nBrowser açma komutu yalnızca "
                    "bu test için alınacak."
                )

                print(
                    "Komut ekranda gösterilmeyecek ve "
                    "dosyaya kaydedilmeyecek."
                )

                browser_command = getpass(
                    "TV'de browser'ı açan komutu gir: "
                ).strip()

                if not browser_command:

                    raise RuntimeError(
                        "Browser açma komutu girilmedi."
                    )

                if stop_requested(
                    stop_file
                ):

                    clear_stop_request(
                        stop_file
                    )

                    raise TestCancelled()

                connection.flush_input()

                connection.send_command(
                    browser_command
                )

                # Komutu bellekte daha fazla
                # tutmamıza gerek yok.
                browser_command = None

                print(
                    "\nBrowser açılıyor, "
                    f"{arguments.browser_wait} "
                    "saniye bekleniyor..."
                )

                wait_with_stop(
                    arguments.browser_wait,
                    stop_file,
                )

                # Browser komutunun echo/log
                # kalıntılarını temizle.
                connection.flush_input()

                print(
                    "Browser hazır."
                )

                # ==========================================
                # 2. UZUN FILM OYNATMA - OTOMATİK
                # ==========================================

                print(
                    "\n"
                    + "=" * 65
                )

                print(
                    "AŞAMA: movie_playback"
                )

                print(
                    "=" * 65
                )

                print(
                    "Filmi başlat."
                )

                print(
                    "Enter'a basmana gerek yok."
                )

                movie_start_info = (
                    wait_for_movie_start(
                        connection=connection,
                        raw_log_file=raw_log_file,
                        stop_file=stop_file,
                    )
                )

                movie_start = (
                    movie_start_info[
                        "start_monotonic"
                    ]
                )

                metadata[
                    "movie_start_detected_at"
                ] = movie_start_info[
                    "start_at"
                ]

                MOVIE_EVENT_STATE[
                    "active"
                ] = True

                raw_log_file.flush()

                movie_log_offset = (
                    raw_log_path.stat().st_size
                )

                movie_log_tail = ""

                movie_stopped = (
                    movie_start_info[
                        "already_stopped"
                    ]
                )

                movie_stop_monotonic = (
                    movie_start_info[
                        "stop_monotonic"
                    ]
                )

                movie_stop_at = (
                    movie_start_info[
                        "stop_at"
                    ]
                )

                movie_snapshot_count = 0

                next_snapshot_time = (
                    movie_start
                    + movie_snapshot_interval_seconds
                )

                runtime_deadline = (
                    movie_start
                    + MOVIE_MAX_RUNTIME_SECONDS
                )

                print(
                    "\nFilm oynatma takibi başladı."
                )

                print(
                    "Snapshot aralığı: "
                    f"{arguments.movie_snapshot_interval_minutes} dk"
                )

                while not movie_stopped:

                    if stop_requested(
                        stop_file
                    ):

                        clear_stop_request(
                            stop_file
                        )

                        MOVIE_EVENT_STATE[
                            "active"
                        ] = False

                        raise TestCancelled()

                    if (
                        time.monotonic()
                        >= runtime_deadline
                    ):

                        MOVIE_EVENT_STATE[
                            "active"
                        ] = False

                        raise RuntimeError(
                            "Film bitiş eventi "
                            "algılanamadı."
                        )

                    now = time.monotonic()

                    if now < next_snapshot_time:

                        decoded = (
                            read_and_log_serial(
                                connection,
                                raw_log_file,
                                timeout=0.25,
                            )
                        )

                        if (
                            MOVIE_STOPPED_KEYWORD
                            in decoded.lower()
                        ):

                            movie_stopped = True

                            movie_stop_monotonic = (
                                time.monotonic()
                            )

                            movie_stop_at = (
                                datetime.now().isoformat(
                                    timespec="seconds"
                                )
                            )

                            break

                        continue

                    snapshot_records = (
                        collect_single_system_snapshot(
                            connection=connection,
                            phase_name="movie_playback",
                            raw_log_file=raw_log_file,
                            stop_file=stop_file,
                        )
                    )

                    raw_log_file.flush()

                    (
                        movie_stopped,
                        movie_log_offset,
                        movie_log_tail,
                    ) = scan_movie_stop(
                        raw_log_path,
                        movie_log_offset,
                        movie_log_tail,
                    )

                    if movie_stopped:

                        movie_stop_monotonic = (
                            time.monotonic()
                        )

                        movie_stop_at = (
                            datetime.now().isoformat(
                                timespec="seconds"
                            )
                        )

                        break

                    process_records = (
                        collect_process_snapshot(
                            connection=connection,
                            phase_name="movie_playback",
                            raw_log_file=raw_log_file,
                        )
                    )

                    raw_log_file.flush()

                    (
                        movie_stopped,
                        movie_log_offset,
                        movie_log_tail,
                    ) = scan_movie_stop(
                        raw_log_path,
                        movie_log_offset,
                        movie_log_tail,
                    )

                    if movie_stopped:

                        movie_stop_monotonic = (
                            time.monotonic()
                        )

                        movie_stop_at = (
                            datetime.now().isoformat(
                                timespec="seconds"
                            )
                        )

                        break

                    memory_detail_records = (
                        collect_memory_detail_snapshot(
                            connection=connection,
                            phase_name="movie_playback",
                            raw_log_file=raw_log_file,
                        )
                    )

                    raw_log_file.flush()

                    (
                        movie_stopped,
                        movie_log_offset,
                        movie_log_tail,
                    ) = scan_movie_stop(
                        raw_log_path,
                        movie_log_offset,
                        movie_log_tail,
                    )

                    if movie_stopped:

                        movie_stop_monotonic = (
                            time.monotonic()
                        )

                        movie_stop_at = (
                            datetime.now().isoformat(
                                timespec="seconds"
                            )
                        )

                        break

                    all_records.extend(
                        snapshot_records
                    )

                    all_process_records.extend(
                        process_records
                    )

                    all_memory_detail_records.extend(
                        memory_detail_records
                    )

                    movie_snapshot_count += 1

                    save_csv(
                        records=all_records,
                        output_file=csv_path,
                    )

                    save_process_csv(
                        records=all_process_records,
                        output_file=process_csv_path,
                    )

                    save_memory_detail_csv(
                        records=all_memory_detail_records,
                        output_file=memory_detail_csv_path,
                    )

                    print(
                        "FILM_PROGRESS: "
                        f"{movie_snapshot_count} snapshot"
                    )

                    next_snapshot_time = (
                        movie_start
                        + (
                            movie_snapshot_count
                            + 1
                        )
                        * movie_snapshot_interval_seconds
                    )

                MOVIE_EVENT_STATE[
                    "active"
                ] = False

                if movie_stop_monotonic is None:

                    movie_stop_monotonic = (
                        time.monotonic()
                    )

                if movie_stop_at is None:

                    movie_stop_at = (
                        datetime.now().isoformat(
                            timespec="seconds"
                        )
                    )

                duration_seconds = max(
                    0.0,
                    movie_stop_monotonic
                    - movie_start,
                )

                duration_minutes = (
                    duration_seconds
                    / 60.0
                )

                metadata[
                    "movie_end_detected_at"
                ] = movie_stop_at

                metadata[
                    "actual_movie_duration_seconds"
                ] = round(
                    duration_seconds,
                    1,
                )

                metadata[
                    "movie_duration_minutes"
                ] = round(
                    duration_minutes,
                    2,
                )

                metadata[
                    "movie_snapshot_count"
                ] = movie_snapshot_count

                metadata[
                    "expected_phase_samples"
                ] = {
                    "movie_baseline": 12,
                    "movie_playback": (
                        movie_snapshot_count
                    ),
                    "after_movie": 12,
                }

                metadata[
                    "total_expected_samples"
                ] = (
                    24
                    + movie_snapshot_count
                )

                metadata_path.write_text(
                    json.dumps(
                        metadata,
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )

                print(
                    "\nFILM_EVENT: STOPPED "
                    "algılandı."
                )

                print(
                    "Gerçek film süresi: "
                    f"{duration_minutes:.2f} dk"
                )

                print(
                    "Playback snapshot: "
                    f"{movie_snapshot_count}"
                )

                # ==========================================
                # 3. FILM SONRASI
                # ==========================================

                (
                    phase_records,
                    process_records,
                    memory_detail_records,
                ) = collect_phase_bundle(
                    connection=connection,
                    phase=MOVIE_AFTER_PHASE,
                    interval=arguments.interval,
                    raw_log_file=raw_log_file,
                    stop_file=stop_file,
                )

                all_records.extend(
                    phase_records
                )

                all_process_records.extend(
                    process_records
                )

                all_memory_detail_records.extend(
                    memory_detail_records
                )

                save_csv(
                    records=all_records,
                    output_file=csv_path,
                )

                save_process_csv(
                    records=all_process_records,
                    output_file=process_csv_path,
                )

                save_memory_detail_csv(
                    records=all_memory_detail_records,
                    output_file=memory_detail_csv_path,
                )

            else:

                # ==========================================
                # MEVCUT STANDART TEST
                # ==========================================

                for phase in phases:

                    if stop_requested(
                        stop_file
                    ):

                        clear_stop_request(
                            stop_file
                        )

                        raise TestCancelled()

                    if phase.name == "browser":

                        print(
                            "\nBrowser açma komutu yalnızca "
                            "bu test için alınacak ve "
                            "dosyaya kaydedilmeyecek."
                        )

                        browser_command = getpass(
                            "TV'de browser'ı açan komutu gir: "
                        ).strip()

                        if not browser_command:

                            raise RuntimeError(
                                "Browser açma komutu girilmedi."
                            )

                        connection.flush_input()

                        connection.send_command(
                            browser_command
                        )

                        print(
                            "Browser açılıyor, "
                            "8 saniye bekleniyor..."
                        )

                        wait_with_stop(
                            8,
                            stop_file,
                        )

                        connection.flush_input()

                    (
                        phase_records,
                        process_records,
                        memory_detail_records,
                    ) = collect_phase_bundle(
                        connection=connection,
                        phase=phase,
                        interval=arguments.interval,
                        raw_log_file=raw_log_file,
                        stop_file=stop_file,
                    )

                    all_records.extend(
                        phase_records
                    )

                    all_process_records.extend(
                        process_records
                    )

                    all_memory_detail_records.extend(
                        memory_detail_records
                    )

                    save_csv(
                        records=all_records,
                        output_file=csv_path,
                    )

                    save_process_csv(
                        records=all_process_records,
                        output_file=process_csv_path,
                    )

                    save_memory_detail_csv(
                        records=all_memory_detail_records,
                        output_file=memory_detail_csv_path,
                    )

    except TestCancelled as cancelled:

        if cancelled.partial_records:

            all_records.extend(
                cancelled.partial_records
            )

        print(
            "\n\nTest GUI üzerinden durduruldu. "
            "Toplanan veriler kaydediliyor..."
        )

        clear_stop_request(
            stop_file
        )

        save_csv(
            records=all_records,
            output_file=csv_path,
        )

        save_process_csv(
            records=all_process_records,
            output_file=process_csv_path,
        )

        save_memory_detail_csv(
            records=all_memory_detail_records,
            output_file=memory_detail_csv_path,
        )

        raise SystemExit(130)

    except KeyboardInterrupt:

        print(
            "\n\nTest Ctrl+C ile durduruldu. "
            "TV komutu sonlandırılıyor ve "
            "toplanan veriler kaydediliyor..."
        )

        interrupt_tv_command(
            connection
        )

        clear_stop_request(
            stop_file
        )

        save_csv(
            records=all_records,
            output_file=csv_path,
        )

        save_process_csv(
            records=all_process_records,
            output_file=process_csv_path,
        )

        save_memory_detail_csv(
            records=all_memory_detail_records,
            output_file=memory_detail_csv_path,
        )

        raise SystemExit(130)

    finally:

        clear_stop_request(
            stop_file
        )

        connection.close()

    save_csv(
        records=all_records,
        output_file=csv_path,
    )

    print("\n" + "=" * 65)
    print("TEST TAMAMLANDI")
    print("=" * 65)

    print(
        f"Ham log       : {raw_log_path}"
    )

    print(
        f"Temiz CSV     : {csv_path}"
    )

    print(
        f"Toplam ölçüm  : {len(all_records)}"
    )

    if arguments.quick_check:
        print(
            "\nBağlantı testi başarılıysa "
            "artık gerçek otomatik teste geçebilirsin."
        )
        return

    if not arguments.skip_analysis:

        if arguments.movie_test:

            run_movie_analysis(
                system_input=csv_path,
                process_input=process_csv_path,
                detail_input=memory_detail_csv_path,
                metadata_input=metadata_path,
                report_dir=report_dir,
                run_name=run_name,
            )

        else:

            run_analysis(
                system_input=csv_path,
                process_input=process_csv_path,
                detail_input=memory_detail_csv_path,
                report_dir=report_dir,
                run_name=run_name,
            )

        print(
            f"Rapor klasörü : {report_dir}"
        )


if __name__ == "__main__":
    try:
        main()

    except RuntimeError as error:
        print(f"\nHATA: {error}")
        raise SystemExit(1) from error
