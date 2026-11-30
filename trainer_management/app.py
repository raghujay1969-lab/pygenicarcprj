"""Main Flask application entry point for the Trainer Management Platform."""

import os

from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect

from config import Config
from models import db
from models.seed import seed_database
from routes import get_current_user
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.trainee import trainee_bp
from routes.trainer import trainer_bp

csrf = CSRFProtect()


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Ensure required writable directories exist
    os.makedirs(app.config["INSTANCE_DIR"], exist_ok=True)
    os.makedirs(app.config["PROFILE_UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["MATERIAL_UPLOAD_FOLDER"], exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    csrf.init_app(app)

    # Inject current_user into all Jinja2 templates
    @app.context_processor
    def inject_user():
        return {"current_user": get_current_user()}

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(trainer_bp)
    app.register_blueprint(trainee_bp)

    # Error handlers
    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    # Create tables and seed demo data on startup
    with app.app_context():
        db.create_all()
        seed_database()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
