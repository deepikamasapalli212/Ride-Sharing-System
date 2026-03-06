from flask import Flask

from api import register_routes


def create_app() -> Flask:
    app = Flask(__name__)
    register_routes(app)
    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
