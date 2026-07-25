from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)

    from app.auth import bp as auth_bp

    app.register_blueprint(auth_bp)

    from app.admin import bp as admin_bp

    app.register_blueprint(admin_bp, url_prefix="/admin")

    from app.kpi_config import bp as kpi_config_bp

    app.register_blueprint(kpi_config_bp, url_prefix="/kpi-config")

    from app.targets import bp as targets_bp

    app.register_blueprint(targets_bp, url_prefix="/targets")

    from app.achievements import bp as achievements_bp

    app.register_blueprint(achievements_bp, url_prefix="/achievements")

    from app.reminders.routes import bp as notifications_bp

    app.register_blueprint(notifications_bp)

    from app.dashboard import bp as dashboard_bp

    app.register_blueprint(dashboard_bp, url_prefix="/dashboard")

    from app.visits import bp as visits_bp

    app.register_blueprint(visits_bp, url_prefix="/visits")

    # Run cycle checks on first request of each day
    @app.before_request
    def before_request():
        if current_user.is_authenticated:
            from app.reminders import run_daily_checks
            run_daily_checks()

    with app.app_context():
        db.create_all()

    return app
