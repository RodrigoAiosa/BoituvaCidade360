import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import etl


class Novidades(unittest.TestCase):
    base = {"2026": {"ate": "24/12/2026", "portal_atualizado_em": "a", "total": {"receita": [["x", 1.0]]}}}

    def test_so_datas_nao_e_novidade(self):
        outro = {"2026": dict(self.base["2026"], ate="25/12/2026", portal_atualizado_em="b")}
        self.assertEqual(etl.numeros(self.base), etl.numeros(outro))

    def test_valor_diferente_e_novidade(self):
        outro = {"2026": dict(self.base["2026"], total={"receita": [["x", 2.0]]})}
        self.assertNotEqual(etl.numeros(self.base), etl.numeros(outro))


if __name__ == "__main__":
    unittest.main()
