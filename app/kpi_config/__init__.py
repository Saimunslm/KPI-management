from flask import Blueprint

bp = Blueprint("kpi_config", __name__, template_folder="templates")

from app.kpi_config import routes  # noqa: E402, F401
