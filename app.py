"""Start the PyJarvis web dashboard: run  python app.py  and open http://127.0.0.1:5000"""
from jarvis.log import setup_logging

setup_logging()

from jarvis.database import init_db  # noqa: E402
from jarvis.web import create_app  # noqa: E402

init_db()
app = create_app()

if __name__ == "__main__":
    # 127.0.0.1 means only this computer can open the site
    app.run(host="127.0.0.1", port=5000, debug=False)