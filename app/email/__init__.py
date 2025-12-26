"""
Email module for Ronyate Investment Platform.

Provides email sending capabilities with HTML templates.
"""

from app.email.service import EmailService, email_service

__all__ = ["EmailService", "email_service"]
