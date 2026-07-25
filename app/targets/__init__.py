from flask import Blueprint

bp = Blueprint("targets", __name__, template_folder="templates")

from app.targets import routes  # noqa: E402, F401
