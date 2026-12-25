"""Servidor local: serve public/ e /api/dados.   python scripts/servir_local.py [porta]  -> http://localhost:8765"""
import importlib.util, os, sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("dados", os.path.join(RAIZ, "api", "dados.py"))
dados = importlib.util.module_from_spec(spec); spec.loader.exec_module(dados)
spec = importlib.util.spec_from_file_location("notas", os.path.join(RAIZ, "api", "notas.py"))
notas = importlib.util.module_from_spec(spec); spec.loader.exec_module(notas)


class Servidor(dados.handler, SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/dados"):
            return dados.handler.do_GET(self)
        if self.path.startswith("/api/notas"):
            return notas.handler.do_GET(self)
        SimpleHTTPRequestHandler.do_GET(self)


if __name__ == "__main__":
    os.chdir(os.path.join(RAIZ, "public"))
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://localhost:{porta}")
    ThreadingHTTPServer(("127.0.0.1", porta), Servidor).serve_forever()
