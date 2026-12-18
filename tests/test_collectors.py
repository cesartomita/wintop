from __future__ import annotations

import ctypes
import struct
import tempfile
import unittest
from pathlib import Path

from collectors import (
    ProcessEntry,
    SystemCollector,
    _WindowsCpuTempReader,
    _WindowsDiskPerfReader,
    _normalize_drive_key,
)
from config import AppConfig


class TestCollectors(unittest.TestCase):
    def test_inspect_custom_sensor_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            valid = Path(tmp) / "cpu.sensor"
            valid.write_text("61,5 °C\n", encoding="utf-8")
            val, status = _WindowsCpuTempReader._inspect_custom_file(str(valid))
            self.assertEqual(val, 61.5)
            self.assertIn("61.5", status)

            out_of_range = Path(tmp) / "bad.sensor"
            out_of_range.write_text("300.0\n", encoding="utf-8")
            val_bad, _ = _WindowsCpuTempReader._inspect_custom_file(str(out_of_range))
            self.assertIsNone(val_bad)

            empty = Path(tmp) / "empty.sensor"
            empty.write_text("", encoding="utf-8")
            val_empty, _ = _WindowsCpuTempReader._inspect_custom_file(str(empty))
            self.assertIsNone(val_empty)

            missing = Path(tmp) / "missing.sensor"
            val_miss, _ = _WindowsCpuTempReader._inspect_custom_file(str(missing))
            self.assertIsNone(val_miss)

    def test_parse_coretemp_shm_buffer(self) -> None:
        def _make_buf(temp_val: float, tjmax: int, is_f: int, is_delta: int) -> ctypes.Array[ctypes.c_char]:
            raw = bytearray(2686)
            struct.pack_into("<I", raw, 1024, tjmax)
            struct.pack_into("<I", raw, 1536, 1)
            struct.pack_into("<f", raw, 1544, temp_val)
            raw[2684] = is_f
            raw[2685] = is_delta
            return ctypes.create_string_buffer(bytes(raw), len(raw))

        buf_c = _make_buf(65.0, 100, 0, 0)
        val_c, _ = _WindowsCpuTempReader._parse_coretemp_ptr(ctypes.addressof(buf_c))
        self.assertEqual(val_c, 65.0)

        buf_f = _make_buf(149.0, 100, 1, 0)
        val_f, _ = _WindowsCpuTempReader._parse_coretemp_ptr(ctypes.addressof(buf_f))
        self.assertEqual(val_f, 65.0)

        buf_delta = _make_buf(32.0, 100, 0, 1)
        val_d, _ = _WindowsCpuTempReader._parse_coretemp_ptr(ctypes.addressof(buf_delta))
        self.assertEqual(val_d, 68.0)

    def test_parse_hwinfo_shm_buffer(self) -> None:
        r_off = 44
        r_sz = 292
        r_num = 2
        raw = bytearray(r_off + r_sz * r_num)
        struct.pack_into(
            "<4sIIqIIIIII", raw, 0, b"SiWH", 1, 0, 1000, 0, 0, 0, r_off, r_sz, r_num
        )

        # Entrada 0: GPU temperature (deve ser ignorada)
        b0 = r_off
        struct.pack_into("<I", raw, b0, 1)
        raw[b0 + 12 : b0 + 27] = b"GPU Temperature"
        struct.pack_into("<d", raw, b0 + 284, 71.0)

        # Entrada 1: CPU (Tctl/Tdie)
        b1 = r_off + r_sz
        struct.pack_into("<I", raw, b1, 1)
        raw[b1 + 12 : b1 + 27] = b"CPU (Tctl/Tdie)"
        struct.pack_into("<d", raw, b1 + 284, 58.2)

        buf = ctypes.create_string_buffer(bytes(raw), len(raw))
        val, _ = _WindowsCpuTempReader._parse_hwinfo_ptr(ctypes.addressof(buf))
        self.assertEqual(val, 58.2)

        bad = bytearray(raw)
        bad[:4] = b"BAD!"
        buf_bad = ctypes.create_string_buffer(bytes(bad), len(bad))
        val_bad, _ = _WindowsCpuTempReader._parse_hwinfo_ptr(ctypes.addressof(buf_bad))
        self.assertIsNone(val_bad)

    def test_parse_mahm_shm_buffer(self) -> None:
        hdr_sz = 24
        entry_sz = 1324
        raw = bytearray(hdr_sz + entry_sz)
        struct.pack_into("<4sIIIII", raw, 0, b"MHAM", 2, hdr_sz, 1, entry_sz, 0)
        struct.pack_into("<f", raw, hdr_sz + 1300, 54.5)
        struct.pack_into("<I", raw, hdr_sz + 1320, 0x80)

        buf = ctypes.create_string_buffer(bytes(raw), len(raw))
        val, _ = _WindowsCpuTempReader._parse_mahm_ptr(ctypes.addressof(buf))
        self.assertEqual(val, 54.5)

        # Fallback por nome localizado em PT-BR quando src_id != 0x80
        fb = bytearray(raw)
        struct.pack_into("<I", fb, hdr_sz + 1320, 0xFF)
        fb[hdr_sz + 260 : hdr_sz + 262] = b"C\x00"
        fb[hdr_sz + 520 : hdr_sz + 538] = b"Temperatura da CPU"
        buf_fb = ctypes.create_string_buffer(bytes(fb), len(fb))
        val_fb, _ = _WindowsCpuTempReader._parse_mahm_ptr(ctypes.addressof(buf_fb))
        self.assertEqual(val_fb, 54.5)

        # Assinatura 0xDEAD de desalocação
        dead = bytearray(raw)
        dead[:4] = b"\xad\xde\x00\x00"
        buf_dead = ctypes.create_string_buffer(bytes(dead), len(dead))
        val_dead, status_dead = _WindowsCpuTempReader._parse_mahm_ptr(
            ctypes.addressof(buf_dead)
        )
        self.assertIsNone(val_dead)
        self.assertIn("0xDEAD", status_dead)

    def test_parse_aida64_shm_buffer(self) -> None:
        xml = b"<AIDA64><temp><id>TCPU</id><value>47.8</value></temp></AIDA64>\x00"
        buf = ctypes.create_string_buffer(xml, len(xml))
        val, _ = _WindowsCpuTempReader._parse_aida64_ptr(ctypes.addressof(buf))
        self.assertEqual(val, 47.8)

    def test_resort_top_entries(self) -> None:
        cfg = AppConfig(top_processes_count=2, sort_by="cpu")
        col = SystemCollector(cfg)
        try:
            e1 = ProcessEntry(10, "a.exe", cpu_pct=5.0, rss_bytes=500, mem_pct=1.0, disk_bytes_per_sec=100.0)
            e2 = ProcessEntry(20, "b.exe", cpu_pct=40.0, rss_bytes=100, mem_pct=0.2, disk_bytes_per_sec=50.0)
            e3 = ProcessEntry(30, "c.exe", cpu_pct=15.0, rss_bytes=900, mem_pct=2.0, disk_bytes_per_sec=9999.0)
            col._last_proc_entries = [e1, e2, e3]

            col._resort_top_entries()
            self.assertEqual([p.pid for p in col._cached_top_procs], [20, 30])

            cfg.sort_by = "memory"
            col._resort_top_entries()
            self.assertEqual([p.pid for p in col._cached_top_procs], [30, 10])

            cfg.sort_by = "disk"
            col._resort_top_entries()
            self.assertEqual([p.pid for p in col._cached_top_procs], [30, 10])
        finally:
            col.close()

    def test_system_collector_single_cycle_smoke(self) -> None:
        cfg = AppConfig()
        col = SystemCollector(cfg)
        try:
            snap = col.collect()
            self.assertGreaterEqual(snap.cpu.total_pct, 0.0)
            self.assertLessEqual(snap.cpu.total_pct, 100.0)
            self.assertGreater(snap.memory.ram_total_bytes, 0)
            self.assertGreater(snap.self_telemetry.rss_mb, 0.0)
            self.assertEqual(len(snap.watchlist), len(cfg.watchlist))
        finally:
            col.close()

    def test_disk_perf_helpers_and_conversion(self) -> None:
        self.assertEqual(_normalize_drive_key("C:\\"), "C:")
        self.assertEqual(_normalize_drive_key("  d:/ "), "D:")
        self.assertEqual(_normalize_drive_key("_Total"), "_TOTAL")

        self.assertEqual(_WindowsDiskPerfReader._idle_to_active_pct(98.5), 1.5)
        self.assertEqual(_WindowsDiskPerfReader._idle_to_active_pct(0.0), 100.0)
        self.assertEqual(_WindowsDiskPerfReader._idle_to_active_pct(-5.0), 100.0)
        self.assertEqual(_WindowsDiskPerfReader._idle_to_active_pct(105.0), 0.0)

        self.assertEqual(_WindowsDiskPerfReader._sec_to_ms(0.0124), 12.4)
        self.assertEqual(_WindowsDiskPerfReader._sec_to_ms(-0.1), 0.0)

    def test_disk_perf_reader_fallback_when_closed(self) -> None:
        reader = _WindowsDiskPerfReader()
        reader.close()
        drives, total_active = reader.read_all()
        self.assertEqual(drives, {})
        self.assertIsNone(total_active)


if __name__ == "__main__":
    unittest.main()
