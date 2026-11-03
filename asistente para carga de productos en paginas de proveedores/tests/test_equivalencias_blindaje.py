from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


APP_LOCAL_DIR = Path(__file__).resolve().parents[1] / "app_local"
if str(APP_LOCAL_DIR) not in sys.path:
    sys.path.insert(0, str(APP_LOCAL_DIR))

from matcher_store import (  # noqa: E402
    EquivalencesCorruptError,
    EquivalencesShrinkError,
    equivalences_db_path,
    equivalences_journal_path,
    load_equivalences_db,
    save_equivalences_db,
    upsert_equivalence_record,
)


def payload(n: int) -> dict:
    return {
        "proveedor": "PEPINO",
        "codigo_buena_vida": f"C{n}",
        "producto_buena_vida": f"Producto {n}",
        "producto_proveedor": f"Producto proveedor {n}",
        "estado": "confirmado",
    }


WORKER = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from matcher_store import upsert_equivalence_record
root, start = Path(sys.argv[2]), int(sys.argv[3])
for n in range(start, start + 50):
    upsert_equivalence_record(root, {
        "proveedor": "PEPINO", "codigo_buena_vida": f"C{n}", "producto_buena_vida": f"Producto {n}",
        "producto_proveedor": f"Producto proveedor {n}", "estado": "confirmado",
    })
"""


class EquivalencesBlindajeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        (self.root / "datos").mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_truncated_file_refuses_read_and_write(self) -> None:
        upsert_equivalence_record(self.root, payload(1))
        path = equivalences_db_path(self.root)
        text = path.read_text(encoding="utf-8")
        path.write_text(text[: len(text) // 2], encoding="utf-8")
        broken = path.read_text(encoding="utf-8")

        with self.assertRaises(EquivalencesCorruptError):
            load_equivalences_db(self.root)
        with self.assertRaises(EquivalencesCorruptError):
            upsert_equivalence_record(self.root, payload(2))
        self.assertEqual(path.read_text(encoding="utf-8"), broken)

    def test_not_a_dict_is_corrupt(self) -> None:
        equivalences_db_path(self.root).write_text("[]", encoding="utf-8")
        with self.assertRaises(EquivalencesCorruptError):
            load_equivalences_db(self.root)

    def test_missing_file_is_empty(self) -> None:
        self.assertEqual(load_equivalences_db(self.root)["equivalencias"], [])

    def test_write_that_drops_records_is_refused(self) -> None:
        for n in range(3):
            upsert_equivalence_record(self.root, payload(n))
        db = load_equivalences_db(self.root)
        db["equivalencias"] = db["equivalencias"][:1]
        with self.assertRaises(EquivalencesShrinkError):
            save_equivalences_db(self.root, db)
        self.assertEqual(len(load_equivalences_db(self.root)["equivalencias"]), 3)

        save_equivalences_db(self.root, db, allow_shrink=True)
        self.assertEqual(len(load_equivalences_db(self.root)["equivalencias"]), 1)

    def test_backup_at_most_every_ten_minutes(self) -> None:
        backup_dir = self.root / "datos" / "backups" / "equivalencias_proveedores"
        for n in range(5):
            upsert_equivalence_record(self.root, payload(n))
        backups = list(backup_dir.glob("equivalencias_2*.json"))
        self.assertEqual(len(backups), 1)  # el primer guardado no tenia archivo previo; los otros, dentro de 10 min

        latest = backup_dir / "equivalencias_latest.json"
        old = latest.stat().st_mtime - 3600
        os.utime(latest, (old, old))
        upsert_equivalence_record(self.root, payload(9))
        self.assertEqual(len(list(backup_dir.glob("equivalencias_2*.json"))), 2)

    def test_shrink_check_sees_changes_made_by_another_process(self) -> None:
        for n in range(3):
            upsert_equivalence_record(self.root, payload(n))
        db = load_equivalences_db(self.root)  # deja la cantidad (3) en el cache de este proceso
        other = json.loads(equivalences_db_path(self.root).read_text(encoding="utf-8"))
        other["equivalencias"].append(dict(other["equivalencias"][0], codigo_buena_vida="X1", producto_buena_vida="Otro"))
        equivalences_db_path(self.root).write_text(json.dumps(other, indent=2) + "\n", encoding="utf-8")
        with self.assertRaises(EquivalencesShrinkError):
            save_equivalences_db(self.root, db)  # 3 contra 4 en disco

    def test_two_processes_do_not_lose_writes(self) -> None:
        procs = [
            subprocess.Popen([sys.executable, "-c", WORKER, str(APP_LOCAL_DIR), str(self.root), str(start)])
            for start in (0, 1000)
        ]
        for proc in procs:
            self.assertEqual(proc.wait(timeout=600), 0)

        records = load_equivalences_db(self.root)["equivalencias"]
        self.assertEqual(len(records), 100)
        journal = equivalences_journal_path(self.root).read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(journal), 100)
        self.assertTrue(all(json.loads(line)["action"] == "upsert_equivalence_record" for line in journal))


if __name__ == "__main__":
    unittest.main()
