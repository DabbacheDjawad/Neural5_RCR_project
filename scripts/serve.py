"""Semaine 5 - Lance l'interface web de Jurideazor.

  python scripts/serve.py                  # http://127.0.0.1:5000
  python scripts/serve.py --stub           # démonstration : le modèle de langage n'est PAS appelé (aucun quota consommé)
  python scripts/serve.py --no-dense       # BM25 seul
  python scripts/serve.py --port 8000
"""
import argparse
import os

os.environ.setdefault("OMP_NUM_THREADS", "1")

from jurideazor.config import load_config
from jurideazor.web.app import Factory, create_app


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stub", action="store_true")
    ap.add_argument("--no-dense", action="store_true")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5000)
    args = ap.parse_args()
    app = create_app(Factory(load_config(), use_dense=not args.no_dense, stub=args.stub))
    print(f"Jurideazor : http://{args.host}:{args.port}" + ("   (MODE DÉMONSTRATION : modèle non appelé)" if args.stub else ""))
    app.run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
