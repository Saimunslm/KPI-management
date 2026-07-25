from flask import Blueprint

bp = Blueprint("achievements", __name__, template_folder="templates")

from app.achievements import routes  # noqa: E402, F401
