from flask import Blueprint

bp = Blueprint("visits", __name__, template_folder="templates")

from app.visits import routes
