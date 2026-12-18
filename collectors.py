from __future__ import annotations

import ctypes
from ctypes import wintypes
import heapq
import os
import platform
import struct
import sys
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

import psutil

from config import AppConfig, _normalize_exe_key

# Acesso direto às primitivas C do psutil no Windows para fast-fail de permissão (OpenProcess)
if sys.platform == "win32":
    import psutil._pswindows as _psw  # type: ignore[import-private-name]
else:
    _psw = None  # type: ignore[assignment]

# Dependência opcional pynvml (além de leitura direta de nvml.dll via ctypes no Windows)
try:
    import pynvml  # type: ignore[import-untyped]

    _HAS_PYNVML = True
except ImportError:
    pynvml = None  # type: ignore[assignment]
    _HAS_PYNVML = False


class _NvmlUtilization(ctypes.Structure):
    _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]


class _NvmlMemory(ctypes.Structure):
    _fields_ = [
        ("total", ctypes.c_ulonglong),
        ("free", ctypes.c_ulonglong),
        ("used", ctypes.c_ulonglong),
    ]


class _PdhFmtCounterValue(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("doubleValue", ctypes.c_double)]


class _PdhFmtCounterValueItemW(ctypes.Structure):
    _fields_ = [("szName", wintypes.LPCWSTR), ("FmtValue", _PdhFmtCounterValue)]


@dataclass(slots=True)
class _CachedProc:
    proc: psutil.Process
    name: str
    exe_key: str
    use_oneshot: bool = False
    last_io_bytes: int = 0


@dataclass(slots=True)
class CpuSnapshot:
    total_pct: float
    per_core_pct: list[float]
    freq_current_mhz: float
    freq_max_mhz: float
    logical_cores: int
    physical_cores: int
    temp_c: float | None = None


@dataclass(slots=True)
class MemorySnapshot:
    ram_used_bytes: int
    ram_avail_bytes: int
    ram_total_bytes: int
    ram_pct: float
    swap_used_bytes: int
    swap_total_bytes: int
    swap_pct: float


@dataclass(slots=True)
class DiskPartitionSnapshot:
    mountpoint: str
    fstype: str
    used_bytes: int
    total_bytes: int
    pct: float
    active_pct: float | None = None
    read_bytes_per_sec: float = 0.0
    write_bytes_per_sec: float = 0.0
    avg_response_ms: float | None = None


@dataclass(slots=True)
class DiskSnapshot:
    partitions: list[DiskPartitionSnapshot]
    read_bytes_per_sec: float
    write_bytes_per_sec: float
    total_active_pct: float | None = None


@dataclass(slots=True)
class _DiskDrivePerf:
    active_pct: float | None = None
    read_bytes_per_sec: float = 0.0
    write_bytes_per_sec: float = 0.0
    avg_response_ms: float | None = None


def _normalize_drive_key(mountpoint: str) -> str:
    return mountpoint.strip().rstrip("\\/").upper()


@dataclass(slots=True)
class NetworkSnapshot:
    recv_bytes_per_sec: float
    sent_bytes_per_sec: float
    total_recv_bytes: int
    total_sent_bytes: int


@dataclass(slots=True)
class GpuDeviceSnapshot:
    index: int
    name: str
    load_pct: float
    mem_used_bytes: int
    mem_total_bytes: int
    mem_pct: float
    temp_c: int
    fan_pct: int
    power_watts: float
    eng_3d_pct: float = 0.0
    eng_copy_pct: float = 0.0
    eng_vdec_pct: float = 0.0
    eng_venc_pct: float = 0.0
    mem_ctrl_pct: float = 0.0


@dataclass(slots=True)
class GpuSnapshot:
    available: bool
    devices: list[GpuDeviceSnapshot]


@dataclass(slots=True)
class ProcessEntry:
    pid: int
    name: str
    cpu_pct: float
    rss_bytes: int
    mem_pct: float
    disk_bytes_per_sec: float = 0.0


@dataclass(slots=True)
class WatchlistEntry:
    target_name: str
    instances: int
    cpu_pct: float
    rss_bytes: int
    mem_pct: float
    active: bool
    disk_bytes_per_sec: float = 0.0


@dataclass(slots=True)
class SelfTelemetry:
    pid: int
    rss_mb: float
    cpu_pct: float


@dataclass(slots=True)
class SystemSnapshot:
    hostname: str
    uptime_sec: float
    tick_count: int
    cpu: CpuSnapshot
    memory: MemorySnapshot
    disks: DiskSnapshot
    network: NetworkSnapshot
    gpu: GpuSnapshot
    top_processes: list[ProcessEntry]
    watchlist: list[WatchlistEntry]
    total_processes: int
    self_telemetry: SelfTelemetry
    cpu_history: deque[float]
    mem_history: deque[float]
    net_recv_history: deque[float]
    net_sent_history: deque[float]
    disk_read_history: deque[float]
    disk_write_history: deque[float]
    gpu_history: deque[float]


def _can_open_process_fast(pid: int) -> bool:
    """
    DECISÃO CRÍTICA DE PERFORMANCE NO WINDOWS:
    No Windows sem privilégios de Administrador, ~150+ processos de sistema/serviços
    negam `OpenProcess` com `ERROR_ACCESS_DENIED`.
    Porém, `psutil.Process.cpu_percent()` e `memory_info()` NÃO levantam `AccessDenied`
    quando `OpenProcess` falha: o `psutil` captura `PermissionError` internamente e executa
    um fallback silencioso via `NtQuerySystemInformation(SystemProcessInformation)` que varre
    toda a tabela de processos/threads do kernel (~6ms POR processo = ~2.000ms por ciclo!).

    Testando `cext.proc_times(pid)` e `cext.proc_memory_info(pid)` diretamente na entrada do
    cache, identificamos em 0,002ms quais PIDs permitem leitura direta via handle leve (~4ms
    para todos os ~250 processos acessíveis) e isolamos os PIDs protegidos em `_denied_pids`.
    """
    if _psw is None:
        return True
    try:
        _psw.cext.proc_times(pid)
        _psw.cext.proc_memory_info(pid)
        return True
    except (PermissionError, OSError):
        return False


def _read_proc_io_bytes_fast(pid: int) -> int:
    """
    Lê a soma acumulada (read_bytes + write_bytes) diretamente via extensão C (`proc_io_counters`)
    sem alocar `namedtuple` e sem acionar o fallback lento `_proc_info()`.
    """
    if _psw is not None:
        try:
            io_tup = _psw.cext.proc_io_counters(pid)
            return int(io_tup[2]) + int(io_tup[3])
        except OSError:
            return 0
    return 0


class _WindowsCpuTempReader:
    """
    Leitor universal de temperatura de CPU em User-Space no Windows (Zero WMI / Zero Subprocess):
    Como o kernel do Windows bloqueia leitura direta dos registradores térmicos de hardware
    (MSR 0x19C na Intel / barramento SMU 0x00059800 nos AMD Ryzen) sem driver Ring-0,
    este leitor consulta em cascata de ~0,001ms:
      1. Arquivo .sensor customizado (`cpu_temp_file` no config.toml, ex: plugin do FanControl);
      2. Memória compartilhada do Core Temp (`CoreTempMappingObjectEx` / `CoreTempMappingObject`);
      3. Memória compartilhada do HWiNFO64 (`Global\\HWiNFO_SENS_SM2` -> Tctl/Tdie / CPU Package);
      4. Memória compartilhada do MSI Afterburner (`MAHMSharedMemory` -> `dwSrcId == 0x80` / CPU temperature);
      5. Memória compartilhada do AIDA64 (`AIDA64_SensorValues` -> TCPU);
      6. Zona térmica ACPI nativa do kernel via `pdh.dll` (`\\Thermal Zone Information(*)\\Temperature`).
    """

    def __init__(self) -> None:
        self._kernel32 = (
            ctypes.WinDLL("kernel32", use_last_error=True)
            if sys.platform == "win32"
            else None
        )
        if self._kernel32 is not None:
            self._kernel32.OpenFileMappingW.argtypes = [
                wintypes.DWORD,
                wintypes.BOOL,
                wintypes.LPCWSTR,
            ]
            self._kernel32.OpenFileMappingW.restype = wintypes.HANDLE
            self._kernel32.MapViewOfFile.argtypes = [
                wintypes.HANDLE,
                wintypes.DWORD,
                wintypes.DWORD,
                wintypes.DWORD,
                ctypes.c_size_t,
            ]
            self._kernel32.MapViewOfFile.restype = ctypes.c_void_p
            self._kernel32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
            self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

        self._pdh = None
        self._pdh_query = wintypes.HANDLE()
        self._pdh_counter = wintypes.HANDLE()
        self._pdh_supported = False
        self._pdh_status_msg = "Não inicializado"
        self._init_pdh()

    def _init_pdh(self) -> None:
        if sys.platform != "win32":
            self._pdh_status_msg = "Disponível apenas no Windows"
            return
        try:
            pdh = ctypes.WinDLL("pdh.dll")
            st_open = pdh.PdhOpenQueryW(None, None, ctypes.byref(self._pdh_query))
            if st_open != 0:
                self._pdh_status_msg = f"PdhOpenQueryW falhou ({st_open & 0xFFFFFFFF:#x})"
                return
            path = r"\Thermal Zone Information(*)\Temperature"
            st_add = pdh.PdhAddEnglishCounterW(
                self._pdh_query, path, None, ctypes.byref(self._pdh_counter)
            )
            if st_add != 0:
                self._pdh_status_msg = f"Contador ausente ({st_add & 0xFFFFFFFF:#x})"
                pdh.PdhCloseQuery(self._pdh_query)
                return
            st_col = pdh.PdhCollectQueryData(self._pdh_query)
            val = _PdhFmtCounterValue()
            st_get = (
                pdh.PdhGetFormattedCounterValue(
                    self._pdh_counter, 0x00000200, None, ctypes.byref(val)
                )
                if st_col == 0
                else st_col
            )
            if st_col == 0 and st_get == 0 and 250.0 < val.doubleValue < 400.0:
                self._pdh = pdh
                self._pdh_supported = True
                self._pdh_status_msg = f"OK ({val.doubleValue - 273.15:.1f} °C)"
            else:
                code = (st_get if st_col == 0 else st_col) & 0xFFFFFFFF
                hint = (
                    "PDH_NO_DATA — BIOS não expõe zona térmica ACPI"
                    if code == 0x800007D5
                    else f"Sem leitura válida ({code:#x})"
                )
                self._pdh_status_msg = hint
                pdh.PdhCloseQuery(self._pdh_query)
        except Exception as exc:
            self._pdh_supported = False
            self._pdh_status_msg = f"Erro PDH ({exc})"

    def read_celsius(self, custom_file: str = "") -> float | None:
        if custom_file:
            val, _ = self._inspect_custom_file(custom_file)
            if val is not None:
                return val

        if self._kernel32 is not None:
            for reader in (
                self._read_coretemp_shm,
                self._read_hwinfo_shm,
                self._read_mahm_shm,
                self._read_aida64_shm,
            ):
                val = reader()
                if val is not None:
                    return val

        val, _ = self._read_pdh_temp()
        return val

    def _read_pdh_temp(self) -> tuple[float | None, str]:
        if not self._pdh_supported or self._pdh is None:
            return None, self._pdh_status_msg
        try:
            self._pdh.PdhCollectQueryData(self._pdh_query)
            cval = _PdhFmtCounterValue()
            st = self._pdh.PdhGetFormattedCounterValue(
                self._pdh_counter, 0x00000200, None, ctypes.byref(cval)
            )
            if st == 0 and 250.0 < cval.doubleValue < 400.0:
                temp_c = round(cval.doubleValue - 273.15, 1)
                return temp_c, f"OK ({temp_c:.1f} °C)"
            return None, f"Leitura ACPI fora da faixa ({st & 0xFFFFFFFF:#x})"
        except Exception as exc:
            return None, f"Erro PDH ({exc})"

    def _probe_shm(
        self,
        names: tuple[str, ...],
        parser: Callable[[int], tuple[float | None, str]],
        map_size: int = 0,
    ) -> tuple[float | None, str]:
        if self._kernel32 is None:
            return None, "Disponível apenas no Windows"
        denied = False
        last_status = ""
        for shm_name in names:
            ctypes.set_last_error(0)
            h_map = self._kernel32.OpenFileMappingW(0x0004, False, shm_name)
            if not h_map:
                if ctypes.get_last_error() == 5:  # ERROR_ACCESS_DENIED
                    denied = True
                continue
            try:
                ptr = self._kernel32.MapViewOfFile(h_map, 0x0004, 0, 0, map_size)
                if ptr:
                    try:
                        val, status = parser(ptr)
                        if val is not None:
                            return val, status
                        last_status = status
                    finally:
                        self._kernel32.UnmapViewOfFile(ptr)
            except Exception as exc:
                last_status = f"Erro de leitura ({exc})"
            finally:
                self._kernel32.CloseHandle(h_map)

        if last_status:
            return None, last_status
        if denied:
            return (
                None,
                "Acesso negado — o monitor está rodando como Admin e o terminal não",
            )
        return None, "Fechado / Inativo"

    @staticmethod
    def _inspect_custom_file(path_str: str) -> tuple[float | None, str]:
        if not path_str:
            return None, "Não configurado (`cpu_temp_file` vazio no config.toml)"
        try:
            with open(path_str, "rb") as f:
                raw = f.read(64).decode("utf-8", errors="ignore").strip()
            if not raw:
                return None, f"Arquivo vazio ({path_str})"
            num = float(raw.split()[0].replace(",", "."))
            if 5.0 < num < 135.0:
                val = round(num, 1)
                return val, f"OK ({val:.1f} °C)"
            return None, f"Valor fora da faixa em {path_str}: {num}"
        except FileNotFoundError:
            return None, f"Arquivo não encontrado ({path_str})"
        except Exception as exc:
            return None, f"Erro ao ler arquivo ({exc})"

    @staticmethod
    def _parse_coretemp_ptr(ptr: int) -> tuple[float | None, str]:
        raw = ctypes.string_at(ptr, 2686)
        core_cnt = struct.unpack_from("<I", raw, 1536)[0]
        core_cnt = min(max(1, core_cnt), 256)
        temps = struct.unpack_from(f"<{core_cnt}f", raw, 1544)
        tjmax_raw = struct.unpack_from("<I", raw, 1024)[0]
        tjmax = float(tjmax_raw) if 50 <= tjmax_raw <= 130 else 95.0
        is_f = raw[2684] != 0
        is_delta = raw[2685] != 0

        valid: list[float] = []
        for raw_t in temps:
            if not (0.0 <= raw_t < 250.0):
                continue
            if is_delta:
                t_c = tjmax - (raw_t * (5.0 / 9.0) if is_f else raw_t)
            else:
                t_c = (raw_t - 32.0) * (5.0 / 9.0) if is_f else raw_t
            if 5.0 < t_c < 130.0:
                valid.append(t_c)

        if valid:
            val = round(max(valid), 1)
            return val, f"OK ({val:.1f} °C)"
        return None, "Memória aberta, mas temperatura de CPU não publicada"

    def _read_coretemp_shm(self) -> float | None:
        val, _ = self._probe_shm(
            (
                "CoreTempMappingObjectEx",
                "Global\\CoreTempMappingObjectEx",
                "CoreTempMappingObject",
                "Global\\CoreTempMappingObject",
            ),
            self._parse_coretemp_ptr,
            map_size=0,
        )
        return val

    @staticmethod
    def _parse_hwinfo_ptr(ptr: int) -> tuple[float | None, str]:
        hdr = ctypes.string_at(ptr, 44)
        sig, _ver, _rev, _poll, _s_off, _s_sz, _s_num, r_off, r_sz, r_num = (
            struct.unpack_from("<4sIIqIIIIII", hdr, 0)
        )
        # No HWiNFO, DWORD 'HWiS' em x86 little-endian fica gravado como b"SiWH"
        if sig not in (b"SiWH", b"HWiS"):
            return None, f"Assinatura inválida ({sig!r})"
        if r_sz < 292 or r_num <= 0 or r_num > 4096:
            return None, f"Layout vazio ou incompatível (r_sz={r_sz}, r_num={r_num})"

        total_bytes = r_off + (r_sz * r_num)
        raw = ctypes.string_at(ptr, total_bytes)
        fallback_cpu_temp: float | None = None

        for i in range(r_num):
            base = r_off + (i * r_sz)
            t_reading = struct.unpack_from("<I", raw, base)[0]
            if t_reading != 1:  # 1 == SENSOR_TYPE_TEMP
                continue
            label_orig = (
                raw[base + 12 : base + 140]
                .split(b"\x00", 1)[0]
                .decode("utf-8", errors="ignore")
                .lower()
            )
            label_user = (
                raw[base + 140 : base + 268]
                .split(b"\x00", 1)[0]
                .decode("utf-8", errors="ignore")
                .lower()
            )
            combined = f"{label_orig} {label_user}"
            if "gpu" in combined:
                continue
            val = struct.unpack_from("<d", raw, base + 284)[0]
            if not (5.0 < val < 130.0):
                continue
            if any(
                k in combined
                for k in ("tctl", "tdie", "cpu package", "cpu (tctl", "cpu die")
            ):
                temp_c = round(float(val), 1)
                return temp_c, f"OK ({temp_c:.1f} °C)"
            if "cpu" in combined and fallback_cpu_temp is None:
                fallback_cpu_temp = round(float(val), 1)

        if fallback_cpu_temp is not None:
            return fallback_cpu_temp, f"OK ({fallback_cpu_temp:.1f} °C)"
        return None, "Memória aberta, mas nenhum sensor térmico de CPU encontrado"

    def _read_hwinfo_shm(self) -> float | None:
        val, _ = self._probe_shm(
            ("Global\\HWiNFO_SENS_SM2", "HWiNFO_SENS_SM2"),
            self._parse_hwinfo_ptr,
            map_size=0,
        )
        return val

    @staticmethod
    def _parse_mahm_ptr(ptr: int) -> tuple[float | None, str]:
        hdr = ctypes.string_at(ptr, 24)
        sig, _ver, hdr_sz, num_entries, entry_sz, _tm = struct.unpack_from(
            "<4sIIIII", hdr, 0
        )
        # No SDK oficial (MAHMSharedMemory.h), DWORD 'MAHM' em little-endian fica b"MHAM"
        if sig not in (b"MHAM", b"MAHM"):
            if sig == b"\xad\xde\x00\x00":
                return None, "Memória marcada para desalocação (0xDEAD)"
            return None, f"Assinatura inválida ({sig!r})"
        if hdr_sz < 24 or entry_sz < 1316 or num_entries <= 0 or num_entries > 512:
            return None, f"Entradas indisponíveis (n={num_entries}, entry_sz={entry_sz})"

        raw = ctypes.string_at(ptr, hdr_sz + (num_entries * entry_sz))
        fallback_temp: float | None = None

        for i in range(num_entries):
            base = hdr_sz + (i * entry_sz)
            name = (
                raw[base : base + 260]
                .split(b"\x00", 1)[0]
                .decode("latin1", errors="ignore")
                .strip()
                .lower()
            )
            unit = (
                raw[base + 260 : base + 520]
                .split(b"\x00", 1)[0]
                .decode("latin1", errors="ignore")
                .strip()
                .lower()
            )
            local_name = (
                raw[base + 520 : base + 780]
                .split(b"\x00", 1)[0]
                .decode("latin1", errors="ignore")
                .strip()
                .lower()
            )
            val = struct.unpack_from("<f", raw, base + 1300)[0]
            if not (5.0 < val < 130.0):
                continue

            # Na struct MAHM_SHARED_MEMORY_ENTRY (1324 bytes): dwGpu=1316, dwSrcId=1320
            src_id = (
                struct.unpack_from("<I", raw, base + 1320)[0]
                if entry_sz >= 1324
                else 0xFFFFFFFF
            )
            if src_id == 0x80:  # MONITORING_SOURCE_ID_CPU_TEMPERATURE
                temp_c = round(float(val), 1)
                return temp_c, f"OK ({temp_c:.1f} °C)"

            combined = f"{name} {local_name}"
            if "gpu" not in combined and ("c" in unit or "°" in unit or not unit):
                if any(
                    k in combined
                    for k in (
                        "cpu temperature",
                        "cpu1 temperature",
                        "cpu package",
                        "temperatura cpu",
                        "temperatura da cpu",
                    )
                ) and fallback_temp is None:
                    fallback_temp = round(float(val), 1)

        if fallback_temp is not None:
            return fallback_temp, f"OK ({fallback_temp:.1f} °C)"
        return (
            None,
            "Memória aberta, mas 'Temperatura da CPU' não está ativa em Monitoramento",
        )

    def _read_mahm_shm(self) -> float | None:
        val, _ = self._probe_shm(
            ("MAHMSharedMemory", "Global\\MAHMSharedMemory"),
            self._parse_mahm_ptr,
            map_size=0,
        )
        return val

    @staticmethod
    def _parse_aida64_ptr(ptr: int) -> tuple[float | None, str]:
        raw_bytes = ctypes.c_char_p(ptr).value or b""
        raw = raw_bytes[:32768].decode("latin1", errors="ignore")
        for tag_id in (
            "<id>TCPU</id>",
            "<id>TCC</id>",
            "<id>TCPUPKG</id>",
            "<id>TCPU1</id>",
        ):
            pos = raw.find(tag_id)
            if pos != -1:
                v_start = raw.find("<value>", pos)
                v_end = raw.find("</value>", v_start)
                if v_start != -1 and v_end != -1:
                    val = float(raw[v_start + 7 : v_end].replace(",", "."))
                    if 5.0 < val < 130.0:
                        temp_c = round(val, 1)
                        return temp_c, f"OK ({temp_c:.1f} °C)"
        return None, "Memória aberta, mas tags TCPU/TCC não encontradas"

    def _read_aida64_shm(self) -> float | None:
        val, _ = self._probe_shm(
            ("AIDA64_SensorValues", "Global\\AIDA64_SensorValues"),
            self._parse_aida64_ptr,
            map_size=0,
        )
        return val

    def diagnose_sources(self, custom_file: str = "") -> list[tuple[str, bool, str]]:
        """Retorna o status detalhado das 6 fontes de temperatura da CPU (para `--diag-temp`)."""
        results: list[tuple[str, bool, str]] = []
        v_file, s_file = self._inspect_custom_file(custom_file)
        results.append(("1. Arquivo .sensor (config.toml)", v_file is not None, s_file))

        shm_probes = (
            (
                "2. Core Temp (Shared Memory)",
                (
                    "CoreTempMappingObjectEx",
                    "Global\\CoreTempMappingObjectEx",
                    "CoreTempMappingObject",
                    "Global\\CoreTempMappingObject",
                ),
                self._parse_coretemp_ptr,
                0,
            ),
            (
                "3. HWiNFO64 (Global\\HWiNFO_SENS_SM2)",
                ("Global\\HWiNFO_SENS_SM2", "HWiNFO_SENS_SM2"),
                self._parse_hwinfo_ptr,
                0,
            ),
            (
                "4. MSI Afterburner (MAHMSharedMemory)",
                ("MAHMSharedMemory", "Global\\MAHMSharedMemory"),
                self._parse_mahm_ptr,
                0,
            ),
            (
                "5. AIDA64 (AIDA64_SensorValues)",
                ("AIDA64_SensorValues", "Global\\AIDA64_SensorValues"),
                self._parse_aida64_ptr,
                0,
            ),
        )
        for label, names, parser, map_sz in shm_probes:
            val, status = self._probe_shm(names, parser, map_sz)
            results.append((label, val is not None, status))

        v_pdh, s_pdh = self._read_pdh_temp()
        results.append(("6. ACPI Thermal Zone (pdh.dll)", v_pdh is not None, s_pdh))
        return results

    def close(self) -> None:
        if self._pdh_supported and self._pdh is not None:
            try:
                self._pdh.PdhCloseQuery(self._pdh_query)
            except Exception:
                pass
            self._pdh_supported = False


def _is_msi_afterburner_proc_running() -> bool:
    try:
        for p in psutil.process_iter(["name"]):
            if (p.info.get("name") or "").lower() == "msiafterburner.exe":
                return True
    except Exception:
        pass
    return False


def ensure_msi_afterburner_running(
    uac_timeout_sec: float = 12.0,
    shm_timeout_sec: float = 6.0,
) -> tuple[bool, str]:
    """
    Garante que o MSI Afterburner esteja em execução para publicar `MAHMSharedMemory`.
    Caso esteja fechado, inicia `MSIAfterburner.exe /m` (minimizado na bandeja e mantido
    aberto; `/s` fecharia imediatamente quando `StartWithWindows=0`) via Win32
    `ShellExecuteW` (`shell32.dll` nativo via ctypes, zero `subprocess`).
    """
    if sys.platform != "win32":
        return False, "Disponível apenas no Windows"

    probe = _WindowsCpuTempReader()
    try:
        temp = probe._read_mahm_shm()
        if temp is not None:
            return True, f"MSI Afterburner ativo ({temp:.0f}°C)"

        already_running = _is_msi_afterburner_proc_running()
        if not already_running:
            candidates: list[str] = []
            for env_key, fallback in (
                ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                ("ProgramFiles", r"C:\Program Files"),
            ):
                base = os.environ.get(env_key, fallback)
                if base:
                    candidates.append(
                        os.path.join(base, "MSI Afterburner", "MSIAfterburner.exe")
                    )
            exe_path = next((p for p in candidates if os.path.isfile(p)), "")
            if not exe_path:
                return False, "MSIAfterburner.exe não encontrado em Program Files"

            try:
                shell32 = ctypes.WinDLL("shell32", use_last_error=True)
                shell32.ShellExecuteW.argtypes = [
                    wintypes.HWND,
                    wintypes.LPCWSTR,
                    wintypes.LPCWSTR,
                    wintypes.LPCWSTR,
                    wintypes.LPCWSTR,
                    ctypes.c_int,
                ]
                shell32.ShellExecuteW.restype = wintypes.HINSTANCE
                work_dir = os.path.dirname(exe_path)
                # /m inicia minimizado na bandeja e mantém o app aberto (/s encerra se StartWithWindows=0)
                res = shell32.ShellExecuteW(None, "open", exe_path, "/m", work_dir, 7)
                if not res or int(res) <= 32:
                    return (
                        False,
                        f"Não foi possível iniciar o MSI Afterburner (código {res})",
                    )
            except Exception as exc:
                return False, f"Erro ao iniciar MSI Afterburner ({exc})"

            # Etapa 1: aguarda confirmação do UAC e surgimento do processo MSIAfterburner.exe
            uac_deadline = time.perf_counter() + max(1.0, uac_timeout_sec)
            while time.perf_counter() < uac_deadline:
                if _is_msi_afterburner_proc_running() or probe._read_mahm_shm() is not None:
                    break
                time.sleep(0.2)

        # Etapa 2: processo ativo -> aguarda inicialização do driver e 1º ciclo de polling (HwPollPeriod=1000ms)
        shm_deadline = time.perf_counter() + max(1.0, shm_timeout_sec)
        last_detail = ""
        while time.perf_counter() < shm_deadline:
            temp = probe._read_mahm_shm()
            if temp is not None:
                return True, f"MSI Afterburner ativo ({temp:.0f}°C)"
            _, detail = probe._probe_shm(
                ("MAHMSharedMemory", "Global\\MAHMSharedMemory"),
                probe._parse_mahm_ptr,
                map_size=0,
            )
            last_detail = detail
            if "Acesso negado" in detail:
                return (
                    False,
                    "MSI Afterburner aberto (rode o terminal como Admin para ler a temp)",
                )
            if "não está ativa em Monitoramento" in detail:
                return (
                    False,
                    "MSI Afterburner aberto (ative 'Temperatura da CPU' em Monitoramento)",
                )
            time.sleep(0.25)

        if last_detail and last_detail != "Fechado / Inativo":
            return False, f"MSI Afterburner: {last_detail}"
        return True, "MSI Afterburner iniciado em segundo plano"
    finally:
        probe.close()


class _WindowsGpuEngineReader:
    """
    Lê os sub-motores WDDM 2.0+ da GPU (`3D`, `Copy`, `VideoDecode`, `VideoEncode`)
    via contador nativo `\\GPU Engine(*)\\Utilization Percentage` do `pdh.dll`
    (mesma fonte do Gerenciador de Tarefas do Windows), reutilizando um buffer ctypes
    único para evitar alocações em cada ciclo.
    """

    def __init__(self) -> None:
        self._pdh = None
        self._query = wintypes.HANDLE()
        self._counter = wintypes.HANDLE()
        self._supported = False
        self._buf = (ctypes.c_byte * 65536)()
        self._buf_cap = 65536
        self._cached: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
        self._init_pdh()

    def _init_pdh(self) -> None:
        if sys.platform != "win32":
            return
        try:
            pdh = ctypes.WinDLL("pdh.dll")
            if pdh.PdhOpenQueryW(None, None, ctypes.byref(self._query)) != 0:
                return
            path = r"\GPU Engine(*)\Utilization Percentage"
            if (
                pdh.PdhAddEnglishCounterW(
                    self._query, path, None, ctypes.byref(self._counter)
                )
                != 0
            ):
                pdh.PdhCloseQuery(self._query)
                return
            pdh.PdhCollectQueryData(self._query)
            self._pdh = pdh
            self._supported = True
        except Exception:
            self._supported = False

    def read_engines(self, force_refresh: bool = True) -> tuple[float, float, float, float]:
        """Retorna (eng_3d, eng_copy, eng_vdec, eng_venc) em %."""
        if not self._supported or self._pdh is None:
            return (0.0, 0.0, 0.0, 0.0)
        if not force_refresh:
            return self._cached

        try:
            self._pdh.PdhCollectQueryData(self._query)
            buf_size = wintypes.DWORD(self._buf_cap)
            item_count = wintypes.DWORD(0)
            st = self._pdh.PdhGetFormattedCounterArrayW(
                self._counter,
                0x00000200,
                ctypes.byref(buf_size),
                ctypes.byref(item_count),
                self._buf,
            )
            # 0x800007D2 == PDH_MORE_DATA (redimensiona buffer apenas se necessário)
            if (st & 0xFFFFFFFF) == 0x800007D2 and buf_size.value > self._buf_cap:
                self._buf_cap = int(buf_size.value * 1.25)
                self._buf = (ctypes.c_byte * self._buf_cap)()
                buf_size = wintypes.DWORD(self._buf_cap)
                st = self._pdh.PdhGetFormattedCounterArrayW(
                    self._counter,
                    0x00000200,
                    ctypes.byref(buf_size),
                    ctypes.byref(item_count),
                    self._buf,
                )

            if st != 0 or item_count.value <= 0:
                return self._cached

            items = ctypes.cast(self._buf, ctypes.POINTER(_PdhFmtCounterValueItemW))
            e_3d = 0.0
            e_copy = 0.0
            e_vdec = 0.0
            e_venc = 0.0

            for i in range(item_count.value):
                val = items[i].FmtValue.doubleValue
                if val <= 0.01:
                    continue
                name = items[i].szName or ""
                pos = name.rfind("_engtype_")
                if pos == -1:
                    continue
                etype = name[pos + 9 :]
                if etype in ("3D", "Cuda", "Compute_0", "Compute_1", "Graphics_1", "VR"):
                    e_3d += val
                elif etype == "Copy":
                    e_copy += val
                elif "VideoDecode" in etype:
                    e_vdec += val
                elif "VideoEncode" in etype:
                    e_venc += val

            self._cached = (
                min(100.0, e_3d),
                min(100.0, e_copy),
                min(100.0, e_vdec),
                min(100.0, e_venc),
            )
        except Exception:
            pass

        return self._cached

    def close(self) -> None:
        if self._supported and self._pdh is not None:
            try:
                self._pdh.PdhCloseQuery(self._query)
            except Exception:
                pass
            self._supported = False


class _WindowsDiskPerfReader:
    """
    Lê Tempo de Atividade (%), Latência Média (ms) e Throughput de Leitura/Gravação por unidade
    via contadores nativos `\\LogicalDisk(*)` do `pdh.dll` (zero WMI / zero subprocess),
    reutilizando um buffer ctypes único.
    """

    def __init__(self) -> None:
        self._pdh = None
        self._query = wintypes.HANDLE()
        self._ctr_idle = wintypes.HANDLE()
        self._ctr_lat = wintypes.HANDLE()
        self._ctr_read = wintypes.HANDLE()
        self._ctr_write = wintypes.HANDLE()
        self._supported = False
        self._buf = (ctypes.c_byte * 16384)()
        self._buf_cap = 16384
        self._cached_drives: dict[str, _DiskDrivePerf] = {}
        self._cached_total_active: float | None = None
        self._init_pdh()

    def _init_pdh(self) -> None:
        if sys.platform != "win32":
            return
        try:
            pdh = ctypes.WinDLL("pdh.dll")
            if pdh.PdhOpenQueryW(None, None, ctypes.byref(self._query)) != 0:
                return
            specs = (
                (r"\LogicalDisk(*)\% Idle Time", self._ctr_idle),
                (r"\LogicalDisk(*)\Avg. Disk sec/Transfer", self._ctr_lat),
                (r"\LogicalDisk(*)\Disk Read Bytes/sec", self._ctr_read),
                (r"\LogicalDisk(*)\Disk Write Bytes/sec", self._ctr_write),
            )
            for path, handle in specs:
                if pdh.PdhAddEnglishCounterW(self._query, path, None, ctypes.byref(handle)) != 0:
                    pdh.PdhCloseQuery(self._query)
                    return
            pdh.PdhCollectQueryData(self._query)
            self._pdh = pdh
            self._supported = True
        except Exception:
            self._supported = False

    @staticmethod
    def _idle_to_active_pct(idle_pct: float) -> float:
        return round(min(100.0, max(0.0, 100.0 - float(idle_pct))), 1)

    @staticmethod
    def _sec_to_ms(sec_val: float) -> float:
        return round(max(0.0, float(sec_val) * 1000.0), 1)

    def _read_counter_map(self, counter_handle: wintypes.HANDLE) -> dict[str, float]:
        if self._pdh is None:
            return {}
        buf_size = wintypes.DWORD(self._buf_cap)
        item_count = wintypes.DWORD(0)
        st = self._pdh.PdhGetFormattedCounterArrayW(
            counter_handle,
            0x00000200,
            ctypes.byref(buf_size),
            ctypes.byref(item_count),
            self._buf,
        )
        if (st & 0xFFFFFFFF) == 0x800007D2 and buf_size.value > self._buf_cap:
            self._buf_cap = int(buf_size.value * 1.25)
            self._buf = (ctypes.c_byte * self._buf_cap)()
            buf_size = wintypes.DWORD(self._buf_cap)
            st = self._pdh.PdhGetFormattedCounterArrayW(
                counter_handle,
                0x00000200,
                ctypes.byref(buf_size),
                ctypes.byref(item_count),
                self._buf,
            )
        if st != 0 or item_count.value <= 0:
            return {}
        items = ctypes.cast(self._buf, ctypes.POINTER(_PdhFmtCounterValueItemW))
        out: dict[str, float] = {}
        for i in range(item_count.value):
            if items[i].FmtValue.CStatus != 0:
                continue
            key = _normalize_drive_key(items[i].szName or "")
            if key:
                out[key] = float(items[i].FmtValue.doubleValue)
        return out

    def read_all(self) -> tuple[dict[str, _DiskDrivePerf], float | None]:
        if not self._supported or self._pdh is None:
            return {}, None
        try:
            if self._pdh.PdhCollectQueryData(self._query) != 0:
                return self._cached_drives, self._cached_total_active
            idle_map = self._read_counter_map(self._ctr_idle)
            lat_map = self._read_counter_map(self._ctr_lat)
            read_map = self._read_counter_map(self._ctr_read)
            write_map = self._read_counter_map(self._ctr_write)

            total_active = (
                self._idle_to_active_pct(idle_map["_TOTAL"])
                if "_TOTAL" in idle_map
                else None
            )
            keys = (
                set(idle_map.keys())
                | set(lat_map.keys())
                | set(read_map.keys())
                | set(write_map.keys())
            )
            keys.discard("_TOTAL")
            drives: dict[str, _DiskDrivePerf] = {}
            for key in keys:
                idle_v = idle_map.get(key)
                lat_v = lat_map.get(key)
                drives[key] = _DiskDrivePerf(
                    active_pct=(
                        self._idle_to_active_pct(idle_v) if idle_v is not None else None
                    ),
                    read_bytes_per_sec=max(0.0, read_map.get(key, 0.0)),
                    write_bytes_per_sec=max(0.0, write_map.get(key, 0.0)),
                    avg_response_ms=(
                        self._sec_to_ms(lat_v) if lat_v is not None else None
                    ),
                )
            self._cached_drives = drives
            self._cached_total_active = total_active
            return drives, total_active
        except Exception:
            return self._cached_drives, self._cached_total_active

    def close(self) -> None:
        if self._supported and self._pdh is not None:
            try:
                self._pdh.PdhCloseQuery(self._query)
            except Exception:
                pass
            self._supported = False


class SystemCollector:
    """Coletor de métricas de baixíssimo custo para Windows (Zero WMI / Zero Subprocess)."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._hostname = platform.node() or "Windows-PC"
        self._boot_time = psutil.boot_time()
        self._logical_cpus = max(1, psutil.cpu_count(logical=True) or 1)
        self._physical_cpus = max(
            1, psutil.cpu_count(logical=False) or self._logical_cpus
        )

        # Históricos em ring-buffer de tamanho fixo (alocação O(1))
        hlen = config.history_size
        self.cpu_history: deque[float] = deque(maxlen=hlen)
        self.mem_history: deque[float] = deque(maxlen=hlen)
        self.net_recv_history: deque[float] = deque(maxlen=hlen)
        self.net_sent_history: deque[float] = deque(maxlen=hlen)
        self.disk_read_history: deque[float] = deque(maxlen=hlen)
        self.disk_write_history: deque[float] = deque(maxlen=hlen)
        self.gpu_history: deque[float] = deque(maxlen=hlen)

        # Cache persistente de processos e PIDs inacessíveis via OpenProcess
        self._proc_cache: dict[int, _CachedProc] = {}
        self._denied_pids: set[int] = set()

        # Inicializa baseline do contador global de CPU do psutil
        psutil.cpu_percent(interval=None, percpu=True)

        # Baselines para cálculo de derivadas (bytes/s) de rede e disco
        self._last_io_time = time.perf_counter()
        net_io = psutil.net_io_counters(pernic=False)
        self._last_net_recv = net_io.bytes_recv if net_io else 0
        self._last_net_sent = net_io.bytes_sent if net_io else 0

        try:
            disk_io = psutil.disk_io_counters(perdisk=False)
        except Exception:
            disk_io = None
        self._last_disk_read = disk_io.read_bytes if disk_io else 0
        self._last_disk_write = disk_io.write_bytes if disk_io else 0

        # Snapshots cacheados para métricas de cadência mais lenta (processos e partições)
        self._tick = 0
        self._last_proc_io_time = time.perf_counter()
        self._cached_partitions: list[DiskPartitionSnapshot] = []
        self._last_proc_entries: list[ProcessEntry] = []
        self._cached_top_procs: list[ProcessEntry] = []
        self._cached_watchlist: list[WatchlistEntry] = []
        self._cached_total_procs: int = 0
        self._last_total_ram: int = psutil.virtual_memory().total

        # Frequência da CPU
        try:
            freq = psutil.cpu_freq()
            self._base_freq_mhz = freq.current if freq else 0.0
            self._max_freq_mhz = freq.max if freq else 0.0
        except Exception:
            self._base_freq_mhz = 0.0
            self._max_freq_mhz = 0.0

        # Leitor de temperatura de CPU (CoreTemp Shared Memory / ACPI PDH)
        self._cpu_temp_reader = _WindowsCpuTempReader()

        # Leitor WDDM de motores da GPU (3D, Copy, VideoDecode, VideoEncode via pdh.dll)
        self._gpu_engine_reader = _WindowsGpuEngineReader()

        # Leitor PDH de atividade, latência e throughput por unidade lógica
        self._disk_perf_reader = _WindowsDiskPerfReader()

        # Inicialização única da NVML (via nvml.dll nativa em ctypes ou pynvml)
        self._gpu_available = False
        self._nvml_dll: ctypes.WinDLL | None = None
        self._gpu_handles: list[tuple[int, object, str]] = []
        self._init_nvml()

        # Faz prime inicial do cache de processos ANTES de iniciar o contador de CPU próprio
        self._prime_process_cache()

        # Telemetria do próprio processo wintop (iniciada após o prime para medir apenas o loop)
        self._self_pid = os.getpid()
        self._self_proc = psutil.Process(self._self_pid)
        self._self_proc.cpu_percent(None)

    def _init_nvml(self) -> None:
        """
        Inicializa leitura de GPU NVIDIA diretamente via `nvml.dll` do driver Windows (ctypes)
        ou via `pynvml`, sem exigir instalação obrigatória de pacotes extras.
        """
        if sys.platform == "win32":
            try:
                dll = ctypes.WinDLL("nvml.dll")
                if dll.nvmlInit_v2() == 0:
                    cnt = ctypes.c_uint(0)
                    if dll.nvmlDeviceGetCount_v2(ctypes.byref(cnt)) == 0 and cnt.value > 0:
                        for idx in range(cnt.value):
                            handle = ctypes.c_void_p()
                            if (
                                dll.nvmlDeviceGetHandleByIndex_v2(
                                    idx, ctypes.byref(handle)
                                )
                                == 0
                            ):
                                name_buf = ctypes.create_string_buffer(96)
                                dll.nvmlDeviceGetName(handle, name_buf, 96)
                                name = name_buf.value.decode("utf-8", errors="replace")
                                self._gpu_handles.append((idx, handle, name))
                        if self._gpu_handles:
                            self._nvml_dll = dll
                            self._gpu_available = True
                            return
            except Exception:
                self._nvml_dll = None
                self._gpu_handles.clear()

        if not _HAS_PYNVML or pynvml is None:
            return
        try:
            pynvml.nvmlInit()
            count = int(pynvml.nvmlDeviceGetCount())
            if count > 0:
                for idx in range(count):
                    handle = pynvml.nvmlDeviceGetHandleByIndex(idx)
                    raw_name = pynvml.nvmlDeviceGetName(handle)
                    name = (
                        raw_name.decode("utf-8", errors="replace")
                        if isinstance(raw_name, bytes)
                        else str(raw_name)
                    )
                    self._gpu_handles.append((idx, handle, name))
                self._gpu_available = True
        except Exception:
            self._gpu_available = False
            self._gpu_handles.clear()

    def close(self) -> None:
        self._cpu_temp_reader.close()
        self._gpu_engine_reader.close()
        self._disk_perf_reader.close()
        if self._gpu_available:
            if self._nvml_dll is not None:
                try:
                    self._nvml_dll.nvmlShutdown()
                except Exception:
                    pass
                self._nvml_dll = None
            elif _HAS_PYNVML and pynvml is not None:
                try:
                    pynvml.nvmlShutdown()
                except Exception:
                    pass
            self._gpu_available = False

    def update_config(self, new_config: AppConfig) -> None:
        old_hlen = self._config.history_size
        old_watch = self._config.watchlist_lookup
        self._config = new_config
        if new_config.history_size != old_hlen:
            nh = new_config.history_size
            self.cpu_history = deque(self.cpu_history, maxlen=nh)
            self.mem_history = deque(self.mem_history, maxlen=nh)
            self.net_recv_history = deque(self.net_recv_history, maxlen=nh)
            self.net_sent_history = deque(self.net_sent_history, maxlen=nh)
            self.disk_read_history = deque(self.disk_read_history, maxlen=nh)
            self.disk_write_history = deque(self.disk_write_history, maxlen=nh)
            self.gpu_history = deque(self.gpu_history, maxlen=nh)
        if new_config.watchlist_lookup != old_watch:
            self._discover_protected_watchlist_services()
        self._tick = 0

    def _prime_process_cache(self) -> None:
        """Popula o cache inicial de PIDs em ~20ms evitando o fallback lento de _proc_info()."""
        for pid in psutil.pids():
            if pid <= 4:
                continue
            if not _can_open_process_fast(pid):
                self._denied_pids.add(pid)
                continue
            try:
                proc = psutil.Process(pid)
                name = proc.name()
                proc.cpu_percent(None)
                io_bytes = _read_proc_io_bytes_fast(pid)
                self._proc_cache[pid] = _CachedProc(
                    proc=proc,
                    name=name,
                    exe_key=_normalize_exe_key(name),
                    use_oneshot=False,
                    last_io_bytes=io_bytes,
                )
            except (psutil.NoSuchProcess, psutil.ZombieProcess):
                pass
            except (psutil.AccessDenied, PermissionError, OSError):
                self._denied_pids.add(pid)

        # Mapeia serviços Windows protegidos que façam parte da Watchlist (ex: sqlservr.exe, dockerd.exe)
        self._discover_protected_watchlist_services()
        self._trim_working_set()

    @staticmethod
    def _trim_working_set() -> None:
        """
        DECISÃO CRÍTICA DE MEMÓRIA NO WINDOWS:
        A inicialização do interpretador Python, tabelas Unicode do Rich e `nvmlInit_v2()` da NVIDIA
        mapeiam ~25 MB de páginas de inicialização (símbolos/DLLs) que nunca mais são acessadas no loop.
        Chamar `psapi.EmptyWorkingSet(HANDLE(-1))` uma única vez após o warm-up devolve essas páginas
        frias para a Standby List do kernel, reduzindo o Working Set (RSS) ativo para ~16-20 MB.
        """
        if sys.platform != "win32":
            return
        if _psw is not None and hasattr(_psw.cext, "heap_trim"):
            try:
                _psw.cext.heap_trim()
            except Exception:
                pass
        try:
            psapi = ctypes.WinDLL("psapi")
            psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
            psapi.EmptyWorkingSet.restype = wintypes.BOOL
            psapi.EmptyWorkingSet(wintypes.HANDLE(-1))
        except Exception:
            pass

    def _discover_protected_watchlist_services(self) -> None:
        """
        Permite monitorar serviços de banco/containers (ex: sqlservr.exe, dockerd.exe) na Watchlist
        mesmo rodando o terminal sem Administrador: localiza apenas os PIDs da Watchlist via SCM
        (`win_service_iter`) e ativa `use_oneshot=True` exclusivamente para esses poucos PIDs.
        """
        if sys.platform != "win32" or not self._config.watchlist_lookup:
            return
        watch_keys = self._config.watchlist_lookup
        try:
            for svc in psutil.win_service_iter():
                try:
                    spid = svc.pid()
                    if not spid or spid <= 4 or spid in self._proc_cache:
                        continue
                    binpath = (svc.binpath() or "").lower()
                    for wk, display_name in watch_keys.items():
                        if f"{wk}.exe" in binpath:
                            proc = psutil.Process(spid)
                            with proc.oneshot():
                                proc.cpu_percent(None)
                                try:
                                    io = proc.io_counters()
                                    io_bytes = int(io.read_bytes + io.write_bytes)
                                except Exception:
                                    io_bytes = 0
                            self._proc_cache[spid] = _CachedProc(
                                proc=proc,
                                name=display_name,
                                exe_key=wk,
                                use_oneshot=True,
                                last_io_bytes=io_bytes,
                            )
                            self._denied_pids.discard(spid)
                            break
                except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                    continue
        except Exception:
            pass

    def collect(self) -> SystemSnapshot:
        now = time.perf_counter()
        dt = max(1e-3, now - self._last_io_time)
        self._last_io_time = now

        p_cfg = self._config.panels
        refresh_procs = (self._tick % self._config.process_every_n_ticks) == 0

        cpu_snap = self._collect_cpu()
        mem_snap = self._collect_memory()
        disk_snap = self._collect_disks(dt, refresh_partitions=refresh_procs)
        net_snap = self._collect_network(dt)
        gpu_snap = (
            self._collect_gpu(refresh_wddm=refresh_procs)
            if p_cfg.gpu
            else GpuSnapshot(False, [])
        )

        if (p_cfg.top_processes or p_cfg.watchlist) and (
            refresh_procs or not self._cached_top_procs
        ):
            self._collect_processes(mem_snap.ram_total_bytes)
        elif refresh_procs and not p_cfg.top_processes and not p_cfg.watchlist:
            self._cached_total_procs = len(psutil.pids())

        self_tel = self._collect_self_telemetry()
        self._tick += 1

        return SystemSnapshot(
            hostname=self._hostname,
            uptime_sec=max(0.0, time.time() - self._boot_time),
            tick_count=self._tick,
            cpu=cpu_snap,
            memory=mem_snap,
            disks=disk_snap,
            network=net_snap,
            gpu=gpu_snap,
            top_processes=self._cached_top_procs,
            watchlist=self._cached_watchlist,
            total_processes=self._cached_total_procs,
            self_telemetry=self_tel,
            cpu_history=self.cpu_history,
            mem_history=self.mem_history,
            net_recv_history=self.net_recv_history,
            net_sent_history=self.net_sent_history,
            disk_read_history=self.disk_read_history,
            disk_write_history=self.disk_write_history,
            gpu_history=self.gpu_history,
        )

    def _collect_cpu(self) -> CpuSnapshot:
        per_core = psutil.cpu_percent(interval=None, percpu=True)
        total_pct = sum(per_core) / len(per_core) if per_core else 0.0
        self.cpu_history.append(total_pct)
        cpu_temp = self._cpu_temp_reader.read_celsius(self._config.cpu_temp_file)

        return CpuSnapshot(
            total_pct=total_pct,
            per_core_pct=per_core,
            freq_current_mhz=self._base_freq_mhz,
            freq_max_mhz=self._max_freq_mhz,
            logical_cores=self._logical_cpus,
            physical_cores=self._physical_cpus,
            temp_c=cpu_temp,
        )

    def _collect_memory(self) -> MemorySnapshot:
        vm = psutil.virtual_memory()
        sm = psutil.swap_memory()
        self._last_total_ram = vm.total
        self.mem_history.append(vm.percent)

        return MemorySnapshot(
            ram_used_bytes=vm.used,
            ram_avail_bytes=vm.available,
            ram_total_bytes=vm.total,
            ram_pct=vm.percent,
            swap_used_bytes=sm.used,
            swap_total_bytes=sm.total,
            swap_pct=sm.percent,
        )

    def _collect_disks(self, dt: float, refresh_partitions: bool) -> DiskSnapshot:
        read_bps = 0.0
        write_bps = 0.0
        try:
            io = psutil.disk_io_counters(perdisk=False)
            if io is not None:
                read_bps = max(0.0, (io.read_bytes - self._last_disk_read) / dt)
                write_bps = max(0.0, (io.write_bytes - self._last_disk_write) / dt)
                self._last_disk_read = io.read_bytes
                self._last_disk_write = io.write_bytes
        except Exception:
            pass

        self.disk_read_history.append(read_bps)
        self.disk_write_history.append(write_bps)

        per_drive: dict[str, _DiskDrivePerf] = {}
        total_active: float | None = None
        if self._config.panels.disks:
            per_drive, total_active = self._disk_perf_reader.read_all()

        if (
            refresh_partitions or not self._cached_partitions
        ) and self._config.panels.disks:
            parts: list[DiskPartitionSnapshot] = []
            try:
                for part in psutil.disk_partitions(all=False):
                    if not part.fstype or "cdrom" in part.opts.lower():
                        continue
                    try:
                        usage = psutil.disk_usage(part.mountpoint)
                    except OSError:
                        continue
                    if usage.total <= 0:
                        continue
                    parts.append(
                        DiskPartitionSnapshot(
                            mountpoint=part.mountpoint,
                            fstype=part.fstype,
                            used_bytes=usage.used,
                            total_bytes=usage.total,
                            pct=usage.percent,
                        )
                    )
            except Exception:
                pass
            self._cached_partitions = parts

        if per_drive and self._cached_partitions:
            for pt in self._cached_partitions:
                perf = per_drive.get(_normalize_drive_key(pt.mountpoint))
                if perf is not None:
                    pt.active_pct = perf.active_pct
                    pt.read_bytes_per_sec = perf.read_bytes_per_sec
                    pt.write_bytes_per_sec = perf.write_bytes_per_sec
                    pt.avg_response_ms = perf.avg_response_ms

        return DiskSnapshot(
            partitions=self._cached_partitions,
            read_bytes_per_sec=read_bps,
            write_bytes_per_sec=write_bps,
            total_active_pct=total_active,
        )

    def _collect_network(self, dt: float) -> NetworkSnapshot:
        recv_bps = 0.0
        sent_bps = 0.0
        total_recv = self._last_net_recv
        total_sent = self._last_net_sent
        try:
            net = psutil.net_io_counters(pernic=False)
            if net is not None:
                recv_bps = max(0.0, (net.bytes_recv - self._last_net_recv) / dt)
                sent_bps = max(0.0, (net.bytes_sent - self._last_net_sent) / dt)
                self._last_net_recv = net.bytes_recv
                self._last_net_sent = net.bytes_sent
                total_recv = net.bytes_recv
                total_sent = net.bytes_sent
        except Exception:
            pass

        self.net_recv_history.append(recv_bps)
        self.net_sent_history.append(sent_bps)

        return NetworkSnapshot(
            recv_bytes_per_sec=recv_bps,
            sent_bytes_per_sec=sent_bps,
            total_recv_bytes=total_recv,
            total_sent_bytes=total_sent,
        )

    def _collect_gpu(self, refresh_wddm: bool = True) -> GpuSnapshot:
        if not self._gpu_available:
            return GpuSnapshot(available=False, devices=[])

        devices: list[GpuDeviceSnapshot] = []
        max_load = 0.0
        wddm_3d, wddm_copy, wddm_vdec, wddm_venc = self._gpu_engine_reader.read_engines(
            force_refresh=refresh_wddm
        )

        # Caminho 1: nvml.dll nativa via ctypes (zero pacotes externos)
        if self._nvml_dll is not None:
            dll = self._nvml_dll
            for idx, handle, name in self._gpu_handles:
                try:
                    util = _NvmlUtilization()
                    dll.nvmlDeviceGetUtilizationRates(handle, ctypes.byref(util))

                    mem = _NvmlMemory()
                    dll.nvmlDeviceGetMemoryInfo(handle, ctypes.byref(mem))

                    temp = ctypes.c_uint(0)
                    dll.nvmlDeviceGetTemperature(handle, 0, ctypes.byref(temp))

                    fan = ctypes.c_uint(0)
                    if dll.nvmlDeviceGetFanSpeed(handle, ctypes.byref(fan)) != 0:
                        fan.value = 0

                    power = ctypes.c_uint(0)
                    if dll.nvmlDeviceGetPowerUsage(handle, ctypes.byref(power)) == 0:
                        power_w = float(power.value) / 1000.0
                    else:
                        power_w = 0.0

                    dec_util = ctypes.c_uint(0)
                    dec_per = ctypes.c_uint(0)
                    if (
                        dll.nvmlDeviceGetDecoderUtilization(
                            handle, ctypes.byref(dec_util), ctypes.byref(dec_per)
                        )
                        != 0
                    ):
                        dec_util.value = 0

                    enc_util = ctypes.c_uint(0)
                    enc_per = ctypes.c_uint(0)
                    if (
                        dll.nvmlDeviceGetEncoderUtilization(
                            handle, ctypes.byref(enc_util), ctypes.byref(enc_per)
                        )
                        != 0
                    ):
                        enc_util.value = 0

                    nvml_gpu_pct = float(util.gpu)
                    mem_ctrl_pct = float(util.memory)
                    eng_3d = max(nvml_gpu_pct, wddm_3d) if idx == 0 else nvml_gpu_pct
                    eng_copy = wddm_copy if idx == 0 else 0.0
                    eng_vdec = max(float(dec_util.value), wddm_vdec if idx == 0 else 0.0)
                    eng_venc = max(float(enc_util.value), wddm_venc if idx == 0 else 0.0)
                    load_pct = max(eng_3d, eng_copy, eng_vdec, eng_venc)

                    mem_used = int(mem.used)
                    mem_total = max(1, int(mem.total))
                    mem_pct = (mem_used / mem_total) * 100.0
                    if load_pct > max_load:
                        max_load = load_pct

                    devices.append(
                        GpuDeviceSnapshot(
                            index=idx,
                            name=name,
                            load_pct=load_pct,
                            mem_used_bytes=mem_used,
                            mem_total_bytes=mem_total,
                            mem_pct=mem_pct,
                            temp_c=int(temp.value),
                            fan_pct=int(fan.value),
                            power_watts=power_w,
                            eng_3d_pct=eng_3d,
                            eng_copy_pct=eng_copy,
                            eng_vdec_pct=eng_vdec,
                            eng_venc_pct=eng_venc,
                            mem_ctrl_pct=mem_ctrl_pct,
                        )
                    )
                except Exception:
                    continue

        # Caminho 2: pynvml (caso usado em outro ambiente)
        elif _HAS_PYNVML and pynvml is not None:
            for idx, handle, name in self._gpu_handles:
                try:
                    util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                    mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
                    try:
                        temp_c = int(
                            pynvml.nvmlDeviceGetTemperature(
                                handle, pynvml.NVML_TEMPERATURE_GPU
                            )
                        )
                    except Exception:
                        temp_c = 0
                    try:
                        fan_pct = int(pynvml.nvmlDeviceGetFanSpeed(handle))
                    except Exception:
                        fan_pct = 0
                    try:
                        power_w = float(pynvml.nvmlDeviceGetPowerUsage(handle)) / 1000.0
                    except Exception:
                        power_w = 0.0
                    try:
                        dec_u, _ = pynvml.nvmlDeviceGetDecoderUtilization(handle)
                    except Exception:
                        dec_u = 0
                    try:
                        enc_u, _ = pynvml.nvmlDeviceGetEncoderUtilization(handle)
                    except Exception:
                        enc_u = 0

                    nvml_gpu_pct = float(util.gpu)
                    mem_ctrl_pct = float(util.memory)
                    eng_3d = max(nvml_gpu_pct, wddm_3d) if idx == 0 else nvml_gpu_pct
                    eng_copy = wddm_copy if idx == 0 else 0.0
                    eng_vdec = max(float(dec_u), wddm_vdec if idx == 0 else 0.0)
                    eng_venc = max(float(enc_u), wddm_venc if idx == 0 else 0.0)
                    load_pct = max(eng_3d, eng_copy, eng_vdec, eng_venc)

                    mem_used = int(mem.used)
                    mem_total = max(1, int(mem.total))
                    mem_pct = (mem_used / mem_total) * 100.0
                    if load_pct > max_load:
                        max_load = load_pct

                    devices.append(
                        GpuDeviceSnapshot(
                            index=idx,
                            name=name,
                            load_pct=load_pct,
                            mem_used_bytes=mem_used,
                            mem_total_bytes=mem_total,
                            mem_pct=mem_pct,
                            temp_c=temp_c,
                            fan_pct=fan_pct,
                            power_watts=power_w,
                            eng_3d_pct=eng_3d,
                            eng_copy_pct=eng_copy,
                            eng_vdec_pct=eng_vdec,
                            eng_venc_pct=eng_venc,
                            mem_ctrl_pct=mem_ctrl_pct,
                        )
                    )
                except Exception:
                    continue

        if devices:
            self.gpu_history.append(max_load)
            return GpuSnapshot(available=True, devices=devices)
        return GpuSnapshot(available=False, devices=[])

    def _collect_processes(self, total_ram_bytes: int) -> None:
        now = time.perf_counter()
        proc_dt = max(1e-3, now - self._last_proc_io_time)
        self._last_proc_io_time = now

        current_pids = set(psutil.pids())
        self._cached_total_procs = len(current_pids)

        for dead_pid in self._proc_cache.keys() - current_pids:
            del self._proc_cache[dead_pid]
        self._denied_pids.intersection_update(current_pids)

        inv_cpus = 1.0 / self._logical_cpus
        inv_ram = 100.0 / max(1, total_ram_bytes)

        watchlist_lookup = self._config.watchlist_lookup
        watch_acc: dict[str, list[float]] = {
            k: [0.0, 0.0, 0.0, 0.0] for k in watchlist_lookup
        }

        entries: list[ProcessEntry] = []

        for pid in current_pids:
            if pid <= 4 or pid in self._denied_pids:
                continue

            cached = self._proc_cache.get(pid)
            if cached is None:
                if not _can_open_process_fast(pid):
                    self._denied_pids.add(pid)
                    continue
                try:
                    proc = psutil.Process(pid)
                    name = proc.name()
                    raw_cpu = proc.cpu_percent(None)
                    rss = proc.memory_info().rss
                    io_bytes = _read_proc_io_bytes_fast(pid)
                    exe_key = _normalize_exe_key(name)
                    cached = _CachedProc(
                        proc=proc,
                        name=name,
                        exe_key=exe_key,
                        use_oneshot=False,
                        last_io_bytes=io_bytes,
                    )
                    self._proc_cache[pid] = cached
                    disk_bps = 0.0
                except (psutil.NoSuchProcess, psutil.ZombieProcess):
                    continue
                except (psutil.AccessDenied, PermissionError, OSError):
                    self._denied_pids.add(pid)
                    continue
            else:
                proc = cached.proc
                try:
                    if cached.use_oneshot:
                        with proc.oneshot():
                            raw_cpu = proc.cpu_percent(None)
                            rss = proc.memory_info().rss
                            try:
                                io = proc.io_counters()
                                io_bytes = int(io.read_bytes + io.write_bytes)
                            except Exception:
                                io_bytes = cached.last_io_bytes
                    else:
                        raw_cpu = proc.cpu_percent(None)
                        rss = proc.memory_info().rss
                        io_bytes = _read_proc_io_bytes_fast(pid)
                except (psutil.NoSuchProcess, psutil.ZombieProcess):
                    self._proc_cache.pop(pid, None)
                    continue
                except (psutil.AccessDenied, PermissionError, OSError):
                    self._proc_cache.pop(pid, None)
                    self._denied_pids.add(pid)
                    continue

                disk_bps = max(0.0, (io_bytes - cached.last_io_bytes) / proc_dt)
                cached.last_io_bytes = io_bytes

            cpu_norm = min(100.0, max(0.0, raw_cpu * inv_cpus))
            mem_pct = rss * inv_ram

            entries.append(
                ProcessEntry(
                    pid=pid,
                    name=cached.name,
                    cpu_pct=cpu_norm,
                    rss_bytes=rss,
                    mem_pct=mem_pct,
                    disk_bytes_per_sec=disk_bps,
                )
            )

            acc = watch_acc.get(cached.exe_key)
            if acc is not None:
                acc[0] += 1.0
                acc[1] += cpu_norm
                acc[2] += float(rss)
                acc[3] += disk_bps

        self._last_proc_entries = entries
        self._resort_top_entries()

        watch_list: list[WatchlistEntry] = []
        for exe_key, display_name in watchlist_lookup.items():
            inst, cpu_sum, rss_sum, disk_sum = watch_acc[exe_key]
            count = int(inst)
            rss_int = int(rss_sum)
            watch_list.append(
                WatchlistEntry(
                    target_name=display_name,
                    instances=count,
                    cpu_pct=min(100.0, cpu_sum),
                    rss_bytes=rss_int,
                    mem_pct=rss_int * inv_ram,
                    active=count > 0,
                    disk_bytes_per_sec=disk_sum,
                )
            )
        self._cached_watchlist = watch_list

    def _resort_top_entries(self) -> None:
        top_k = self._config.top_processes_count
        entries = self._last_proc_entries
        if self._config.sort_by == "memory":
            self._cached_top_procs = heapq.nlargest(
                top_k, entries, key=lambda e: (e.rss_bytes, e.cpu_pct, e.disk_bytes_per_sec)
            )
        elif self._config.sort_by == "disk":
            self._cached_top_procs = heapq.nlargest(
                top_k, entries, key=lambda e: (e.disk_bytes_per_sec, e.cpu_pct, e.rss_bytes)
            )
        else:
            self._cached_top_procs = heapq.nlargest(
                top_k, entries, key=lambda e: (e.cpu_pct, e.disk_bytes_per_sec, e.rss_bytes)
            )

    def resort_snapshot_processes(self, snapshot: SystemSnapshot) -> None:
        """Reordena instantaneamente o Top Processos em memória sem disparar syscalls extras."""
        self._resort_top_entries()
        snapshot.top_processes = self._cached_top_procs

    def _collect_self_telemetry(self) -> SelfTelemetry:
        try:
            raw_cpu = self._self_proc.cpu_percent(None)
            rss_mb = self._self_proc.memory_info().rss / (1024.0 * 1024.0)
            cpu_pct = min(100.0, max(0.0, raw_cpu / self._logical_cpus))
        except Exception:
            rss_mb = 0.0
            cpu_pct = 0.0

        return SelfTelemetry(
            pid=self._self_pid,
            rss_mb=rss_mb,
            cpu_pct=cpu_pct,
        )
